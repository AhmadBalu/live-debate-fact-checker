"""Preprocessing for AVeriTeC -> evaluation records.

Design notes
------------
The AVeriTeC dev split annotates each claim with question/answer pairs whose answers
carry a source URL.  Those annotations are *gold evidence*: using them is an
**oracle-retrieval** condition, not a realistic retrieval condition.  The pipeline
therefore builds three evidence views per claim so that the experiment can separate
"can the model reason over correct evidence" from "what happens when retrieval is
wrong":

  oracle  : the claim's own annotated Q&A evidence   (upper bound on the verifier)
  noisy   : the annotated evidence of a *different* claim in the same label class
             (simulates a retrieval failure that returns plausible-but-wrong evidence)
  none    : no evidence at all (closed-book, parametric knowledge only)

Nothing is invented: every evidence string is the verbatim annotated answer of a
record in this dataset.  The noisy view is a deliberate permutation and is labelled
as such wherever it is reported.
"""

from __future__ import annotations

import json
import random
import re
import unicodedata
from dataclasses import dataclass, asdict, field
from pathlib import Path

LABELS = [
    "Supported",
    "Refuted",
    "Not Enough Evidence",
    "Conflicting Evidence/Cherrypicking",
]

# Compact aliases used in prompts so the model cannot be confused by the long
# fourth label string.
LABEL_ALIAS = {
    "Supported": "SUPPORTED",
    "Refuted": "REFUTED",
    "Not Enough Evidence": "NOT_ENOUGH_EVIDENCE",
    "Conflicting Evidence/Cherrypicking": "CONFLICTING",
}
ALIAS_TO_LABEL = {v: k for k, v in LABEL_ALIAS.items()}

MAX_EVIDENCE_CHARS = 1800


def normalise_text(s: str) -> str:
    """NFKC + whitespace collapse.  Keeps punctuation: verdict reasoning needs it."""
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("\u00ad", "")          # soft hyphen
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def clean_url(u: str | None) -> str | None:
    if not u:
        return None
    u = u.strip()
    if not u.startswith(("http://", "https://")):
        return None
    # Drop the web.archive.org prefix so the displayed citation is the origin.
    m = re.match(r"https?://web\.archive\.org/web/\d+/(.*)$", u)
    return m.group(1) if m else u


def build_evidence(record: dict, budget: int = MAX_EVIDENCE_CHARS) -> str:
    """Flatten the annotated Q&A pairs into a citable evidence block."""
    lines: list[str] = []
    used = 0
    for q in record.get("questions") or []:
        qt = normalise_text(q.get("question") or "")
        answers = []
        for a in q.get("answers") or []:
            at = normalise_text(str(a.get("answer") or ""))
            if not at:
                continue
            url = clean_url(a.get("source_url"))
            answers.append(f"{at}" + (f" [source: {url}]" if url else ""))
        if not answers:
            continue
        block = f"- Q: {qt}\n  A: " + " | ".join(answers)
        if used + len(block) > budget:
            break
        lines.append(block)
        used += len(block)
    text = "\n".join(lines)
    # Hard cap: a single first block can itself exceed the budget, so truncate the
    # assembled string rather than trusting the per-block check.
    return text[:budget]


def n_sources(record: dict) -> int:
    urls = set()
    for q in record.get("questions") or []:
        for a in q.get("answers") or []:
            u = clean_url(a.get("source_url"))
            if u:
                urls.add(u)
    return len(urls)


@dataclass
class ClaimRecord:
    id: str
    claim: str
    label: str
    label_alias: str
    evidence_oracle: str
    evidence_noisy: str
    evidence_none: str
    justification: str
    speaker: str
    claim_types: list
    country: str
    n_sources: int
    n_questions: int
    n_words: int


def build(split: str = "dev", seed: int = 20261020) -> list[ClaimRecord]:
    src = Path(__file__).resolve().parents[1] / "data" / f"{split}.json"
    raw = json.loads(src.read_text(encoding="utf-8"))

    # deterministic assignment of a donor record for the noisy-evidence condition
    rng = random.Random(seed)
    by_label: dict[str, list[int]] = {}
    for i, r in enumerate(raw):
        by_label.setdefault(r["label"], []).append(i)

    donors: dict[int, int] = {}
    for lab, idxs in by_label.items():
        if len(idxs) < 2:
            continue
        pool = idxs[:]
        rng.shuffle(pool)
        for pos, i in enumerate(idxs):
            # donor = next record in the shuffled pool, never itself
            d = pool[(pool.index(i) + 1) % len(pool)] if i in pool else pool[0]
            if d == i:
                d = pool[(pool.index(i) + 2) % len(pool)]
            donors[i] = d

    out: list[ClaimRecord] = []
    for i, r in enumerate(raw):
        claim = normalise_text(r.get("claim") or "")
        if not claim:
            continue
        lab = r["label"]
        donor_ev = ""
        if i in donors:
            donor_ev = build_evidence(raw[donors[i]])
        out.append(
            ClaimRecord(
                id=f"{split}-{i:04d}",
                claim=claim,
                label=lab,
                label_alias=LABEL_ALIAS[lab],
                evidence_oracle=build_evidence(r),
                evidence_noisy=donor_ev,
                evidence_none="",
                justification=normalise_text(r.get("justification") or ""),
                speaker=normalise_text(r.get("speaker") or "") or "unknown",
                claim_types=r.get("claim_types") or [],
                country=r.get("location_ISO_code") or "unknown",
                n_sources=n_sources(r),
                n_questions=len(r.get("questions") or []),
                n_words=len(claim.split()),
            )
        )
    return out


VALID_LABELS = set(LABELS)


def validate(recs: list[ClaimRecord], budget: int = MAX_EVIDENCE_CHARS) -> list[str]:
    """Return a list of violations. Empty list means the corpus is clean."""
    problems: list[str] = []
    for r in recs:
        if not r.claim:
            problems.append(f"{r.id}: empty claim")
        if r.label not in VALID_LABELS:
            problems.append(f"{r.id}: unknown label {r.label!r}")
        if len(r.evidence_oracle) > budget:
            problems.append(f"{r.id}: oracle evidence {len(r.evidence_oracle)} > {budget}")
        if len(r.evidence_noisy) > budget:
            problems.append(f"{r.id}: noisy evidence {len(r.evidence_noisy)} > {budget}")
        if (
            r.evidence_oracle
            and r.evidence_oracle == r.evidence_noisy
        ):
            problems.append(f"{r.id}: oracle and noisy evidence are identical")
    return problems


if __name__ == "__main__":
    for split in ("dev", "train"):
        recs = build(split)
        out = Path(__file__).resolve().parents[1] / "data" / f"prepared_{split}.jsonl"
        with out.open("w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(asdict(r), ensure_ascii=False) + "\n")
        print(f"{split}: {len(recs)} records -> {out.name}")
        empty = sum(1 for r in recs if not r.evidence_oracle)
        empty_noisy = sum(1 for r in recs if not r.evidence_noisy)
        print(f"  empty oracle evidence: {empty} | empty noisy evidence: {empty_noisy}")
        problems = validate(recs)
        if problems:
            print(f"  INTEGRITY FAILURES: {len(problems)}")
            for pb in problems[:10]:
                print("   -", pb)
            raise SystemExit(1)
        print(f"  integrity checks passed ({len(recs)} records)")
