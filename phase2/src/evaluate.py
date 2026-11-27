"""Evaluation: metrics, bootstrap confidence intervals, paired significance tests,
LaTeX tables, and error analysis.

All numbers produced here come from the prediction files written by src/run.py.  Nothing
in this module contains a hard-coded result.
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
LABELS = ["Supported", "Refuted", "Not Enough Evidence", "Conflicting Evidence/Cherrypicking"]
SHORT = {
    "Supported": "SUP",
    "Refuted": "REF",
    "Not Enough Evidence": "NEE",
    "Conflicting Evidence/Cherrypicking": "CON",
}


# ---------------------------------------------------------------- loading
def load_condition(name: str) -> list[dict]:
    p = OUT / f"{name}.jsonl"
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]


def usable(rows: list[dict]) -> list[dict]:
    """Rows with a parsed verdict. Unparsed rows are dropped (and counted)."""
    return [r for r in rows if r.get("pred") in LABELS]


# ---------------------------------------------------------------- metrics
def confusion(rows: list[dict]) -> np.ndarray:
    idx = {l: i for i, l in enumerate(LABELS)}
    m = np.zeros((len(LABELS), len(LABELS)), dtype=int)
    for r in rows:
        m[idx[r["gold"]], idx[r["pred"]]] += 1
    return m


def prf(rows: list[dict]) -> dict:
    m = confusion(rows)
    out = {}
    for i, lab in enumerate(LABELS):
        tp = m[i, i]
        fp = m[:, i].sum() - tp
        fn = m[i, :].sum() - tp
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[lab] = {
            "support": int(m[i, :].sum()),
            "precision": prec,
            "recall": rec,
            "f1": f1,
        }
    return out


def accuracy(rows: list[dict]) -> float:
    return sum(1 for r in rows if r["pred"] == r["gold"]) / len(rows) if rows else 0.0


def macro_f1(rows: list[dict]) -> float:
    p = prf(rows)
    return sum(v["f1"] for v in p.values()) / len(LABELS)


# ---------------------------------------------------------------- statistics
def bootstrap(rows: list[dict], metric_fn, n_boot: int = 2000, seed: int = 13) -> tuple:
    """Percentile bootstrap over claims (the unit of analysis)."""
    rng = random.Random(seed)
    n = len(rows)
    if n == 0:
        return (0.0, 0.0, 0.0)
    vals = []
    for _ in range(n_boot):
        sample = [rows[rng.randrange(n)] for _ in range(n)]
        vals.append(metric_fn(sample))
    vals.sort()
    lo = vals[int(0.025 * n_boot)]
    hi = vals[int(0.975 * n_boot)]
    return (metric_fn(rows), lo, hi)


def mcnemar(rows_a: list[dict], rows_b: list[dict]) -> dict:
    """Paired test on the same claims: does A differ from B?"""
    a = {r["id"]: r for r in rows_a}
    b = {r["id"]: r for r in rows_b}
    common = sorted(set(a) & set(b))
    only_a = sum(1 for i in common if a[i]["pred"] == a[i]["gold"] and b[i]["pred"] != b[i]["gold"])
    only_b = sum(1 for i in common if b[i]["pred"] == b[i]["gold"] and a[i]["pred"] != a[i]["gold"])
    # exact binomial two-sided p without scipy dependency
    n = only_a + only_b
    if n == 0:
        return {"n": len(common), "only_a": 0, "only_b": 0, "p": 1.0}
    k = min(only_a, only_b)
    from math import comb

    tail = sum(comb(n, i) for i in range(k + 1)) / (2 ** n)
    p = min(1.0, 2 * tail)
    return {"n": len(common), "only_a": only_a, "only_b": only_b, "p": p}


# ---------------------------------------------------------------- reporting
def fmt_ci(t: tuple, nd: int = 3) -> str:
    return f"{t[0]:.{nd}f} [{t[1]:.{nd}f}, {t[2]:.{nd}f}]"


def summarise(name: str, rows: list[dict]) -> dict:
    u = usable(rows)
    dropped = len(rows) - len(u)
    acc = bootstrap(u, accuracy)
    mf1 = bootstrap(u, macro_f1)
    lat = [r.get("latency_s", 0.0) for r in u if r.get("latency_s")]
    cost = sum(r.get("cost_usd", 0.0) for r in rows)
    return {
        "condition": name,
        "n_predictions": len(rows),
        "n_scored": len(u),
        "n_unparsed": dropped,
        "accuracy": acc[0],
        "accuracy_ci": [acc[1], acc[2]],
        "macro_f1": mf1[0],
        "macro_f1_ci": [mf1[1], mf1[2]],
        "mean_latency_s": float(np.mean(lat)) if lat else 0.0,
        "median_latency_s": float(np.median(lat)) if lat else 0.0,
        "total_cost_usd": round(cost, 6),
        "calls_per_claim": 3 if name in ("oracle_debate", "arabic_oracle") else 1,
        "per_class": prf(u),
        "confusion": confusion(u).tolist(),
    }


def latex_main_table(summaries: list[dict]) -> str:
    rows = []
    order = ["closed_book", "noisy_single", "oracle_single", "oracle_debate"]
    pretty = {
        "closed_book": "C1 closed-book (claim only)",
        "noisy_single": "C4 noisy evidence (retrieval failure)",
        "oracle_single": "C2 oracle evidence, single agent",
        "oracle_debate": "C3 oracle evidence, Pro/Con/Judge",
    }
    for name in order:
        s = next((x for x in summaries if x["condition"] == name), None)
        if not s:
            continue
        rows.append(
            f"{pretty[name]} & {s['n_scored']} & "
            f"{s['accuracy']:.3f} [{s['accuracy_ci'][0]:.3f}, {s['accuracy_ci'][1]:.3f}] & "
            f"{s['macro_f1']:.3f} [{s['macro_f1_ci'][0]:.3f}, {s['macro_f1_ci'][1]:.3f}] & "
            f"{s['calls_per_claim']} & {s['mean_latency_s']:.2f} \\\\"
        )
    head = (
        "\\begin{tabular}{@{}lrcrrr@{}}\n\\toprule\n"
        "Condition & N & Accuracy [95\\% CI] & Macro-F1 [95\\% CI] & Calls & Mean lat. (s) \\\\\n"
        "\\midrule\n"
    )
    return head + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}"


def latex_perclass_table(summaries: list[dict]) -> str:
    order = ["closed_book", "oracle_single", "oracle_debate", "noisy_single"]
    pretty = {
        "closed_book": "C1 closed-book",
        "oracle_single": "C2 oracle single",
        "oracle_debate": "C3 oracle debate",
        "noisy_single": "C4 noisy",
    }
    lines = []
    for name in order:
        s = next((x for x in summaries if x["condition"] == name), None)
        if not s:
            continue
        cells = []
        for lab in LABELS:
            pc = s["per_class"][lab]
            cells.append(f"{pc['f1']:.3f}")
        lines.append(f"{pretty[name]} & " + " & ".join(cells) + " \\\\")
    head = (
        "\\begin{tabular}{@{}lrrrr@{}}\n\\toprule\n"
        "Condition & F1 SUP & F1 REF & F1 NEE & F1 CON \\\\\n\\midrule\n"
    )
    return head + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}"


def confusion_latex(s: dict) -> str:
    m = s["confusion"]
    lines = []
    for i, lab in enumerate(LABELS):
        cells = " & ".join(str(v) for v in m[i])
        lines.append(f"{SHORT[lab]} & {cells} \\\\")
    head = (
        "\\begin{tabular}{@{}lrrrr@{}}\n\\toprule\n"
        "gold \\textbackslash{} pred & SUP & REF & NEE & CON \\\\\n\\midrule\n"
    )
    return head + "\n".join(lines) + "\n\\bottomrule\n\\end{tabular}"


def error_examples(rows: list[dict], k: int = 5) -> list[dict]:
    """Deterministic examples where a confident condition disagrees with gold."""
    bad = [r for r in usable(rows) if r["pred"] != r["gold"]]
    bad.sort(key=lambda r: r["id"])
    return bad[:k]


def main() -> None:
    names = ["closed_book", "oracle_single", "oracle_debate", "noisy_single", "arabic_oracle"]
    summaries = []
    all_rows = {}
    for n in names:
        rows = load_condition(n)
        if not rows:
            print(f"[skip] {n}: no predictions")
            continue
        all_rows[n] = rows
        s = summarise(n, rows)
        summaries.append(s)
        print(
            f"{n:15} N={s['n_scored']:4} unparsed={s['n_unparsed']:3} "
            f"acc={s['accuracy']:.3f} [{s['accuracy_ci'][0]:.3f},{s['accuracy_ci'][1]:.3f}] "
            f"macroF1={s['macro_f1']:.3f} [{s['macro_f1_ci'][0]:.3f},{s['macro_f1_ci'][1]:.3f}] "
            f"lat={s['mean_latency_s']:.2f}s cost=${s['total_cost_usd']:.4f}"
        )

    # ---- fair subset-restricted comparison ---------------------------------
    # C3/C5 run on stratified subsets. Comparing their accuracy against a full-set
    # number would confound subset composition with the manipulation, so each subset
    # condition is also compared against the single-agent condition *restricted to the
    # same claim ids*.
    restricted = {}
    for sub_name in ("oracle_debate", "arabic_oracle"):
        if sub_name not in all_rows:
            continue
        ids = {r["id"] for r in usable(all_rows[sub_name])}
        for base in ("oracle_single",):
            if base not in all_rows:
                continue
            sub = [r for r in usable(all_rows[base]) if r["id"] in ids]
            if not sub:
                continue
            a = [r for r in usable(all_rows[sub_name])]
            acc = bootstrap(sub, accuracy)
            mf1 = bootstrap(sub, macro_f1)
            restricted[f"{base}_restricted_to_{sub_name}"] = {
                "condition": f"{base} (same {len(sub)} claims)",
                "n_scored": len(sub),
                "accuracy": acc[0],
                "accuracy_ci": [acc[1], acc[2]],
                "macro_f1": mf1[0],
                "macro_f1_ci": [mf1[1], mf1[2]],
                "calls_per_claim": 1,
                "mean_latency_s": float(np.mean([r.get("latency_s", 0.0) for r in sub])),
                "total_cost_usd": round(sum(r.get("cost_usd", 0.0) for r in sub), 6),
                "per_class": prf(sub),
                "confusion": confusion(sub).tolist(),
            }
            print(f"[restricted] {base} on the {len(sub)} claims of {sub_name}: "
                  f"acc={acc[0]:.3f} [{acc[1]:.3f},{acc[2]:.3f}] macroF1={mf1[0]:.3f}")

    # paired comparisons
    tests = {}
    pairs = [
        ("oracle_single", "closed_book"),
        ("oracle_single", "noisy_single"),
        ("oracle_debate", "oracle_single"),
        ("arabic_oracle", "oracle_single"),
    ]
    print("\n=== paired McNemar tests ===")
    for a, b in pairs:
        if a in all_rows and b in all_rows:
            r = mcnemar(all_rows[a], all_rows[b])
            tests[f"{a}_vs_{b}"] = r
            print(f"  {a} vs {b}: n={r['n']} only_A={r['only_a']} only_B={r['only_b']} p={r['p']:.4g}")

    OUT.mkdir(exist_ok=True)
    (OUT / "metrics.json").write_text(
        json.dumps({"summaries": summaries, "restricted": restricted,
                    "paired_tests": tests}, indent=2),
        encoding="utf-8",
    )
    (OUT / "table_main.tex").write_text(latex_main_table(summaries), encoding="utf-8")
    (OUT / "table_perclass.tex").write_text(latex_perclass_table(summaries), encoding="utf-8")
    for s in summaries:
        (OUT / f"confusion_{s['condition']}.tex").write_text(confusion_latex(s), encoding="utf-8")
    print("\nwrote out/metrics.json and tables")


if __name__ == "__main__":
    main()
