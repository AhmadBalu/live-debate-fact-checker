"""Show one AVeriTeC claim from the experiment, with optional API inference."""
import argparse
import json
import os
from pathlib import Path

import conditions

ROOT = Path(__file__).resolve().parents[1]


def record(path, claim_id):
    with path.open(encoding="utf-8") as rows:
        for line in rows:
            row = json.loads(line)
            if row["id"] == claim_id:
                return row
    raise SystemExit(f"Unknown claim ID: {claim_id}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", default="dev-0000")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    row = record(ROOT / "data/prepared_dev.jsonl", args.id)
    print(f"Claim {args.id}\n{row['claim']}\n\nEvidence\n{row['evidence_oracle']}", flush=True)
    if args.live:
        if not os.getenv("OPENROUTER_API_KEY"):
            raise SystemExit("Set OPENROUTER_API_KEY in the host environment for live inference.")
        import llm
        prompt, = conditions.oracle_single(row["claim"], row["evidence_oracle"])
        result = llm.complete(prompt, tag="classroom-demo")
        if result.get("error"):
            raise SystemExit(result["error"])
        pred, _ = conditions.parse_verdict(result.get("text") or result.get("reasoning", ""))
        origin = ("Cached" if result["cached"] else "Live") + " prediction from " + llm.MODEL
    else:
        pred = record(ROOT / "out/oracle_single.jsonl", args.id)["pred"]
        origin = "Saved prediction"
    print(f"\n{origin}: {pred or 'Unparsed'}\nHuman label: {row['label']}")


if __name__ == "__main__":
    main()
