"""The experimental conditions.

Each condition is a function claim -> list of prompts, so the runner can batch every
prompt for every claim into one concurrent sweep.  The five conditions correspond to
the hypotheses derived from the literature review:

  C1 closed_book   claim only                      -> parametric knowledge floor
  C2 oracle_single claim + gold Q&A evidence       -> verifier upper bound, 1 call
  C3 oracle_debate claim + gold evidence, Pro/Con/Judge -> multi-agent, 3 calls
  C4 noisy_single  claim + a *different* claim's evidence -> retrieval-failure probe
  C5 arabic_oracle claim+evidence translated to Arabic -> language probe

C1 vs C2    isolates the value of evidence at all.
C2 vs C4    quantifies the damage of a wrong retrieval (the "retrieval is the
            bottleneck" hypothesis).
C2 vs C3    isolates whether multi-agent debate helps, at 3x the call count.
C2 vs C5    isolates the Arabic gap on translated data (a probe, not native data).
"""

from __future__ import annotations

LABEL_DEFS = """SUPPORTED - the evidence supports the claim.
REFUTED - the evidence refutes the claim.
NOT_ENOUGH_EVIDENCE - the evidence is insufficient to decide either way.
CONFLICTING - the evidence both supports and refutes, or the claim cherry-picks."""

SYSTEM = """You are a careful fact-checker. You decide whether a claim is supported, refuted,
unsupported, or based on cherry-picked evidence. You never invent facts: you reason only
from the evidence you are given, and if the evidence does not settle the question you say so."""


def _single(claim: str, evidence: str | None, lang: str = "English") -> str:
    ev = (
        f"\nEvidence:\n{evidence}\n"
        if evidence
        else "\nNo evidence is provided. Use only what you already know.\n"
    )
    return f"""{SYSTEM}

Claim: "{claim}"
{ev}
Label definitions:
{LABEL_DEFS}

Decide the label. Answer in {lang}.
Reply with JSON only, exactly one key:
{{"verdict": "one of SUPPORTED, REFUTED, NOT_ENOUGH_EVIDENCE, CONFLICTING"}}"""


def closed_book(claim: str) -> list[str]:
    return [_single(claim, None, "English")]


def oracle_single(claim: str, evidence: str) -> list[str]:
    return [_single(claim, evidence, "English")]


def noisy_single(claim: str, evidence: str) -> list[str]:
    return [_single(claim, evidence, "English")]


def _pro(claim: str, evidence: str) -> str:
    return f"""{SYSTEM}

You are the PRO advocate in a verification debate. Your assigned position is that the
claim should be SUPPORTED. Argue the strongest case the evidence actually allows.

Claim: "{claim}"
Evidence:
{evidence}

Rules: cite only what the evidence states. If the evidence does not support the claim,
say so explicitly ("the evidence does not support this claim because ...") rather than
manufacturing support. Maximum 120 words."""


def _con(claim: str, evidence: str) -> str:
    return f"""{SYSTEM}

You are the CON advocate in a verification debate. Your assigned position is that the
claim should be REFUTED. Argue the strongest case the evidence actually allows.

Claim: "{claim}"
Evidence:
{evidence}

Rules: cite only what the evidence states. If the evidence does not refute the claim,
say so explicitly ("the evidence does not refute this claim because ...") rather than
manufacturing a refutation. Maximum 120 words."""


def _judge(claim: str, evidence: str, pro: str, con: str) -> str:
    return f"""{SYSTEM}

Two advocates have argued over a claim. Decide the label yourself, weighing the evidence
rather than counting arguments.

Claim: "{claim}"
Evidence:
{evidence}

PRO advocate argued:
{pro}

CON advocate argued:
{con}

Label definitions:
{LABEL_DEFS}

Notes: "the evidence is silent" means NOT_ENOUGH_EVIDENCE. If the two sides point at
genuine support and genuine refutation in the same evidence, prefer CONFLICTING.
Reply with JSON only, exactly one key:
{{"verdict": "one of SUPPORTED, REFUTED, NOT_ENOUGH_EVIDENCE, CONFLICTING"}}"""


def oracle_debate(claim: str, evidence: str) -> list[str]:
    """Returns [pro_prompt, con_prompt] -- the judge prompt is built in a second pass."""
    return [_pro(claim, evidence), _con(claim, evidence)]


def judge_prompt(claim: str, evidence: str, pro: str, con: str) -> str:
    return _judge(claim, evidence, pro, con)


AR_SYSTEM = """أنت مدقق حقائق دقيق. تقرر ما إذا كان الادعاء مدعوماً أو مدحوضاً أو غير كافٍ
أو مبنياً على أدلة متناقضة. لا تختلق معلومات: تستند فقط إلى الأدلة المعطاة."""

AR_LABEL_DEFS = """مدعوم - الأدلة تدعم الادعاء.
مدحوض - الأدلة تدحض الادعاء.
أدلة غير كافية - الأدلة لا تكفي للحكم.
متناقض - الأدلة تدعم وتدحض في آن واحد."""


def ar_oracle(claim_ar: str, evidence_ar: str) -> str:
    return f"""{AR_SYSTEM}

الادعاء: "{claim_ar}"

الأدلة:
{evidence_ar}

التصنيفات:
{AR_LABEL_DEFS}

أجب بصيغة JSON فقط بمفتاح واحد، والقيمة واحدة من:
SUPPORTED أو REFUTED أو NOT_ENOUGH_EVIDENCE أو CONFLICTING
{{"verdict": "..."}}"""


TRANSLATE_PROMPT = """Translate the following claim into Modern Standard Arabic. Preserve
names, numbers, and units exactly. Output only the translation, with no commentary.

Claim: "{text}\""""


# --------------------------------------------------------------------------
# verdict parsing
# --------------------------------------------------------------------------
import json
import re

_ALIASES = {
    "SUPPORTED": "Supported",
    "REFUTED": "Refuted",
    "NOT_ENOUGH_EVIDENCE": "Not Enough Evidence",
    "CONFLICTING": "Conflicting Evidence/Cherrypicking",
}
# loose surface forms the models actually emit
_PATTERNS = [
    (r"NOT[_\s-]*ENOUGH[_\s-]*EVIDENCE", "Not Enough Evidence"),
    (r"\bNOT\s+ENOUGH\b", "Not Enough Evidence"),
    (r"CONFLICTING", "Conflicting Evidence/Cherrypicking"),
    (r"CHERRY[-\s]?PICK", "Conflicting Evidence/Cherrypicking"),
    (r"SUPPORTED", "Supported"),
    (r"REFUTED", "Refuted"),
]


def parse_verdict(text: str) -> tuple[str | None, str]:
    """Return (canonical_label | None, raw_snippet). Tolerant of fences and chatter."""
    if not text:
        return None, ""
    raw = text.strip()
    # 1. try strict JSON
    for cand in re.findall(r"\{[^{}]*\}", raw):
        try:
            obj = json.loads(cand)
        except json.JSONDecodeError:
            continue
        for k, v in obj.items():
            if k.lower() in ("verdict", "label", "answer"):
                up = str(v).strip().upper().replace(" ", "_").replace("-", "_")
                if up in _ALIASES:
                    return _ALIASES[up], cand[:120]
                for pat, lab in _PATTERNS:
                    if re.search(pat, up):
                        return lab, cand[:120]
    # 2. loose match on the whole reply, most specific first
    up = raw.upper()
    for pat, lab in _PATTERNS:
        if re.search(pat, up):
            return lab, raw[:120]
    return None, raw[:120]
