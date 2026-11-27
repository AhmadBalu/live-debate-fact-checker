"""Minimal OpenRouter client: concurrency, retry with backoff, on-disk cache, cost ledger.

The cache is keyed on (model, prompt) so a re-run after a crash never re-spends on a
completion that already succeeded.  Every call appends to a JSONL ledger, which is the
source of the cost and latency numbers reported in the paper.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "out" / "cache.jsonl"
LEDGER = ROOT / "out" / "ledger.jsonl"
MODEL = os.environ.get("FACTCHECK_MODEL", "openai/gpt-oss-20b")


def _api_key() -> str:
    if k := os.environ.get("OPENROUTER_API_KEY"):
        return k
    for line in open("/root/.hermes/.env", encoding="utf-8"):
        if line.startswith("OPENROUTER_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("OPENROUTER_API_KEY not found")


_API_KEY = _api_key()

_lock = threading.Lock()
_cache: dict[str, dict] = {}


def _key(model: str, prompt: str, max_tokens: int) -> str:
    h = hashlib.sha256()
    h.update(model.encode())
    h.update(b"\x00")
    h.update(str(max_tokens).encode())
    h.update(b"\x00")
    h.update(prompt.encode())
    return h.hexdigest()


def _load_cache() -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    if not CACHE.exists():
        return
    for line in CACHE.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        _cache[rec["key"]] = rec


def _append(path: Path, rec: dict) -> None:
    with _lock, path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _post(model: str, prompt: str, max_tokens: int, temperature: float) -> dict:
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
    ).encode()
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {_API_KEY}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=75) as resp:
        return json.load(resp)


def complete(
    prompt: str,
    model: str = MODEL,
    max_tokens: int = 1200,
    temperature: float = 0.0,
    tag: str = "",
    retries: int = 3,
) -> dict:
    """Return {text, latency_s, cost_usd, cached, usage}. Never raises on API error:
    returns text='' with an error field, so one bad call cannot abort a sweep."""
    k = _key(model, prompt, max_tokens)
    with _lock:
        if k in _cache:
            rec = dict(_cache[k])
            rec["cached"] = True
            return rec

    delay = 1.5
    last_err = ""
    for attempt in range(retries):
        t0 = time.time()
        try:
            d = _post(model, prompt, max_tokens, temperature)
            msg = d["choices"][0]["message"]
            text = msg.get("content") or ""
            usage = d.get("usage") or {}
            rec = {
                "key": k,
                "text": text,
                "reasoning": msg.get("reasoning") or "",
                "latency_s": round(time.time() - t0, 3),
                "cost_usd": float(usage.get("cost") or 0.0),
                "usage": usage,
                "model": model,
                "tag": tag,
                "cached": False,
            }
            # Only cache completions that produced content.  A reasoning model that
            # exhausted its token budget returns text="" -- caching that would make the
            # failure permanent, so it is returned but not stored and will be retried.
            if text.strip():
                with _lock:
                    _cache[k] = rec
                _append(CACHE, rec)
            return rec
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:200]
            last_err = f"HTTP {e.code}: {body}"
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:  # timeout, connection reset, JSON error
            last_err = str(e)[:200]
        time.sleep(delay)
        delay = min(delay * 1.8, 25)

    rec = {
        "key": k,
        "text": "",
        "reasoning": "",
        "latency_s": 0.0,
        "cost_usd": 0.0,
        "usage": {},
        "model": model,
        "tag": tag,
        "cached": False,
        "error": last_err,
    }
    _append(LEDGER, rec)
    return rec


def run_many(jobs: list[tuple[str, str, str]], workers: int = 10, **kw) -> dict[str, dict]:
    """jobs = [(job_id, prompt, tag)]. Returns {job_id: result}."""
    _load_cache()
    out: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {
            ex.submit(complete, prompt, tag=tag, **kw): jid
            for jid, prompt, tag in jobs
        }
        done = 0
        for f in as_completed(futs):
            jid = futs[f]
            try:
                out[jid] = f.result()
            except Exception as e:
                out[jid] = {"text": "", "error": str(e)[:200], "cost_usd": 0.0}
            done += 1
            if done % 50 == 0:
                print(f"    {done}/{len(jobs)} done", flush=True)
    return out


def totals(results: dict[str, dict]) -> dict:
    cost = sum(r.get("cost_usd", 0.0) for r in results.values())
    lat = [r.get("latency_s", 0.0) for r in results.values() if not r.get("cached")]
    calls = len(results)
    cached = sum(1 for r in results.values() if r.get("cached"))
    # a result is only an error if it produced neither content nor reasoning
    errs = sum(
        1 for r in results.values()
        if r.get("error") or not (r.get("text") or r.get("reasoning"))
    )
    return {
        "calls": calls,
        "cached": cached,
        "errors": errs,
        "cost_usd": round(cost, 6),
        "mean_latency_s": round(sum(lat) / len(lat), 3) if lat else 0.0,
    }
