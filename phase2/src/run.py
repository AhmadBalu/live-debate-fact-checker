"""Experiment runner.

    python src/run.py single    # C1 closed-book, C2 oracle-single, C4 noisy-single
    python src/run.py debate    # C3 oracle-debate (Pro/Con, then Judge)
    python src/run.py arabic    # C5 Arabic probe on a stratified subset
    python src/run.py all

Outputs one JSONL per condition in out/, each row carrying the gold label, the parsed
verdict, the raw model reply, latency and cost, so the evaluator never needs the API.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import conditions as C
import llm

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)
WORKERS = 14


def load(split: str = "dev") -> list[dict]:
    p = ROOT / "data" / f"prepared_{split}.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]



def stratified(recs: list[dict], n: int | None, seed: int = 20261020) -> list[dict]:
    """Fixed stratified subset preserving the label proportions of the dev split."""
    if not n or n >= len(recs):
        return recs
    by: dict[str, list[dict]] = {}
    for r in recs:
        by.setdefault(r["label"], []).append(r)
    rng = random.Random(seed)
    total = len(recs)
    picked: list[dict] = []
    for lab, rows in by.items():
        rows = rows[:]
        rng.shuffle(rows)
        take = max(1, round(n * len(rows) / total))
        picked.extend(rows[:take])
    picked.sort(key=lambda r: r["id"])
    return picked[:n]


def _write(name: str, rows: list[dict]) -> None:
    p = OUT / f"{name}.jsonl"
    with p.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    ok = sum(1 for r in rows if r["pred"])
    print(f"  wrote {p.name}: {len(rows)} rows, {ok} parsed verdicts, "
          f"{len(rows)-ok} unparsed")


def run_single(recs: list[dict]) -> None:
    jobs, meta = [], {}
    for r in recs:
        for cond, prompt, ev_key in (
            ("closed_book", C.closed_book(r["claim"])[0], "none"),
            ("oracle_single", C.oracle_single(r["claim"], r["evidence_oracle"])[0], "oracle"),
            ("noisy_single", C.noisy_single(r["claim"], r["evidence_noisy"])[0], "noisy"),
        ):
            jid = f"{cond}::{r['id']}"
            jobs.append((jid, prompt, cond))
            meta[jid] = (cond, r, ev_key)

    print(f"single: {len(jobs)} calls")
    res = llm.run_many(jobs, workers=WORKERS)
    print("  totals:", llm.totals(res))

    buckets: dict[str, list[dict]] = {}
    for jid, (cond, r, ev_key) in meta.items():
        got = res.get(jid, {})
        pred, snippet = C.parse_verdict(got.get("text") or got.get("reasoning", ""))
        buckets.setdefault(cond, []).append(
            {
                "id": r["id"],
                "condition": cond,
                "claim": r["claim"],
                "gold": r["label"],
                "gold_alias": r["label_alias"],
                "evidence_kind": ev_key,
                "pred": pred,
                "raw": got.get("text", "")[:600],
                "snippet": snippet,
                "latency_s": got.get("latency_s", 0.0),
                "cost_usd": got.get("cost_usd", 0.0),
                "cached": got.get("cached", False),
                "error": got.get("error", ""),
            }
        )
    for cond, rows in buckets.items():
        _write(cond, rows)


def run_debate(recs: list[dict]) -> None:
    # phase 1: Pro and Con
    jobs1, meta1 = [], {}
    for r in recs:
        pro, con = C.oracle_debate(r["claim"], r["evidence_oracle"])
        jid_p = f"pro::{r['id']}"
        jid_c = f"con::{r['id']}"
        jobs1.append((jid_p, pro, "pro"))
        jobs1.append((jid_c, con, "con"))
        meta1[r["id"]] = r

    print(f"debate phase 1: {len(jobs1)} calls")
    res1 = llm.run_many(jobs1, workers=WORKERS)
    print("  totals:", llm.totals(res1))

    # phase 2: judge, seeing both arguments
    jobs2, meta2 = [], {}
    for r in recs:
        pro_txt = res1.get(f"pro::{r['id']}", {}).get("text", "")
        con_txt = res1.get(f"con::{r['id']}", {}).get("text", "")
        jp = C.judge_prompt(r["claim"], r["evidence_oracle"], pro_txt, con_txt)
        jid = f"judge::{r['id']}"
        jobs2.append((jid, jp, "judge"))
        meta2[jid] = (r, pro_txt, con_txt)

    print(f"debate phase 2: {len(jobs2)} calls")
    res2 = llm.run_many(jobs2, workers=WORKERS)
    print("  totals:", llm.totals(res2))

    rows = []
    for jid, (r, pro_txt, con_txt) in meta2.items():
        got = res2.get(jid, {})
        pred, snippet = C.parse_verdict(got.get("text") or got.get("reasoning", ""))
        lat = (
            got.get("latency_s", 0.0)
            + res1.get(f"pro::{r['id']}", {}).get("latency_s", 0.0)
            + res1.get(f"con::{r['id']}", {}).get("latency_s", 0.0)
        )
        cost = (
            got.get("cost_usd", 0.0)
            + res1.get(f"pro::{r['id']}", {}).get("cost_usd", 0.0)
            + res1.get(f"con::{r['id']}", {}).get("cost_usd", 0.0)
        )
        rows.append(
            {
                "id": r["id"],
                "condition": "oracle_debate",
                "claim": r["claim"],
                "gold": r["label"],
                "gold_alias": r["label_alias"],
                "evidence_kind": "oracle",
                "pred": pred,
                "raw": got.get("text", "")[:600],
                "snippet": snippet,
                "pro": pro_txt[:600],
                "con": con_txt[:600],
                "latency_s": lat,
                "cost_usd": cost,
                "n_calls": 3,
                "cached": got.get("cached", False),
            }
        )
    _write("oracle_debate", rows)


def run_arabic(recs: list[dict]) -> None:
    """Translate claim + evidence, then verify in Arabic. `recs` is already the subset."""
    subset = [r for r in recs if r["evidence_oracle"]]

    jobs, meta = [], {}
    for r in subset:
        # translate claim and evidence separately (evidence is long -> truncate)
        ev = r["evidence_oracle"][:900]
        jobs.append((f"tc::{r['id']}", C.TRANSLATE_PROMPT.format(text=r["claim"]), "translate"))
        jobs.append((f"te::{r['id']}", C.TRANSLATE_PROMPT.format(text=ev), "translate"))
        meta[r["id"]] = r

    print(f"arabic phase 1 (translation): {len(jobs)} calls")
    res1 = llm.run_many(jobs, workers=WORKERS)
    print("  totals:", llm.totals(res1))

    jobs2 = []
    for r in subset:
        c_ar = res1.get(f"tc::{r['id']}", {}).get("text", "").strip()
        e_ar = res1.get(f"te::{r['id']}", {}).get("text", "").strip()
        if not c_ar or not e_ar:
            continue
        jobs2.append((f"ar::{r['id']}", C.ar_oracle(c_ar, e_ar), "arabic"))

    print(f"arabic phase 2 (verification): {len(jobs2)} calls")
    res2 = llm.run_many(jobs2, workers=WORKERS)
    print("  totals:", llm.totals(res2))

    rows = []
    for jid, prompt, _tag in jobs2:
        rid = jid.split("::", 1)[1]
        r = meta[rid]
        got = res2.get(jid, {})
        pred, snippet = C.parse_verdict(got.get("text") or got.get("reasoning", ""))
        rows.append(
            {
                "id": r["id"],
                "condition": "arabic_oracle",
                "claim": r["claim"],
                "claim_ar": res1.get(f"tc::{rid}", {}).get("text", "").strip()[:400],
                "gold": r["label"],
                "gold_alias": r["label_alias"],
                "evidence_kind": "oracle_translated",
                "pred": pred,
                "raw": got.get("text", "")[:600],
                "snippet": snippet,
                "latency_s": got.get("latency_s", 0.0)
                + res1.get(f"tc::{rid}", {}).get("latency_s", 0.0)
                + res1.get(f"te::{rid}", {}).get("latency_s", 0.0),
                "cost_usd": got.get("cost_usd", 0.0)
                + res1.get(f"tc::{rid}", {}).get("cost_usd", 0.0)
                + res1.get(f"te::{rid}", {}).get("cost_usd", 0.0),
                "n_calls": 3,
            }
        )
    _write("arabic_oracle", rows)
    print(f"  arabic subset size: {len(subset)}")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else None
    recs = load("dev")
    print(f"loaded {len(recs)} dev records (subset n={n})")
    if what in ("single", "all"):
        run_single(recs)
    if what in ("debate", "all"):
        run_debate(stratified(recs, n or 200))
    if what in ("arabic", "all"):
        run_arabic(stratified(recs, n or 120))
