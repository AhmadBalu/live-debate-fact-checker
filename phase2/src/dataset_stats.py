"""Dataset statistics for the Phase 2 report. Every number is computed from the
downloaded AVeriTeC files; nothing here is typed in by hand."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from statistics import mean, median

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def q(arr, p):
    return float(np.percentile(arr, p)) if arr else 0.0


def stats(split: str) -> dict:
    raw = json.loads((DATA / f"{split}.json").read_text(encoding="utf-8"))
    prep = [json.loads(l) for l in (DATA / f"prepared_{split}.jsonl").read_text(encoding="utf-8").splitlines()]

    labels = Counter(r["label"] for r in raw)
    words = [len(r["claim"].split()) for r in raw]
    nq = [len(r.get("questions") or []) for r in raw]
    n_ans = [sum(len(qq.get("answers") or []) for qq in (r.get("questions") or [])) for r in raw]
    urls = []
    for r in raw:
        s = set()
        for qq in r.get("questions") or []:
            for a in qq.get("answers") or []:
                if a.get("source_url"):
                    s.add(a["source_url"])
        urls.append(len(s))

    ev_chars = [len(r["evidence_oracle"]) for r in prep]
    empty_ev = sum(1 for r in prep if not r["evidence_oracle"])

    ct = Counter()
    for r in raw:
        for t in r.get("claim_types") or []:
            ct[t] += 1
    cs = Counter((r.get("location_ISO_code") or "unknown") for r in raw)
    sp = sum(1 for r in raw if r.get("speaker"))

    return {
        "split": split,
        "n": len(raw),
        "labels": dict(labels),
        "label_pct": {k: round(100 * v / len(raw), 1) for k, v in labels.items()},
        "words_mean": round(mean(words), 1),
        "words_median": median(words),
        "words_p95": q(words, 95),
        "words_max": max(words),
        "questions_mean": round(mean(nq), 2),
        "answers_mean": round(mean(n_ans), 2),
        "sources_mean": round(mean(urls), 2),
        "sources_zero": sum(1 for u in urls if u == 0),
        "evidence_chars_mean": round(mean(ev_chars), 0),
        "evidence_chars_median": median(ev_chars),
        "evidence_chars_max": max(ev_chars),
        "empty_evidence": empty_ev,
        "with_speaker": sp,
        "speaker_pct": round(100 * sp / len(raw), 1),
        "claim_types": dict(ct.most_common()),
        "countries": dict(cs.most_common(8)),
    }


if __name__ == "__main__":
    out = {s: stats(s) for s in ("dev", "train")}
    (ROOT / "out" / "dataset_stats.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    for s, d in out.items():
        print(f"\n===== {s} ({d['n']} claims) =====")
        for k, v in d.items():
            if k in ("split", "n", "claim_types", "countries", "labels", "label_pct"):
                continue
            print(f"  {k:24} {v}")
        print("  labels:", d["label_pct"])
        print("  claim types:", d["claim_types"])
        print("  countries:", d["countries"])
