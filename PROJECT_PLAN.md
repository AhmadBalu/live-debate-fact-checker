# Project Plan — Live Debate Fact-Checker (Multi-Agent Orchestrator)

> **Status:** v2 — revised after tech-stack decision (Groq-hosted Whisper) and product design (multi-room web app with shared Facts display).
> **Deliverable type:** Course project (NLP). Full research paper: `docs/research_paper.md`.

---

## 1. Product Design

### 1.1 Concept
A live debate fact-checker that participants join from their own phones. Each participant's microphone is captured **as a separate audio stream** by the browser, streamed to the server, transcribed, and checked for false claims in real time. A shared **Facts display** (projected) shows the room which claims were false and who said them.

### 1.2 Roles & Room Mechanics

| Actor | Description |
|-------|-------------|
| **Host / Debator 1** | Opens `www.example.com/Debate1` → server allocates the room, host enters a display name, grants mic. |
| **Debator 2** | Opens the *same* link on their phone (`www.example.com/Debate1`), enters a display name, grants mic. |
| **Audience / Observers** | Open `www.example.com/Debate1` (read-only) or `www.example.com/Facts` to watch live verdicts. |

**Key mechanic — rooms are created by link, not by invitation:**
1. Host navigates to `www.example.com/Debate1` (or `/Debate2`, …). Room is created on first visit, room code = `Debate1`.
2. Host enters display name → browser requests mic permission → `MediaRecorder` starts pushing WebM/Opus chunks to the server over WebSocket.
3. Second participant opens the *same* URL from their phone, enters their name, grants mic → becomes Debator 2.
4. Server routes each stream to a **separate per-speaker transcription channel** (see §3.1). Speaker attribution is therefore **free** — no diarization model needed.
5. Everyone in the room can open `/Facts` (or the embedded display) to watch verdicts appear live.

### 1.3 Two Interaction Modes

| Mode | URL | Behavior |
|------|-----|----------|
| **Structured Debate** | `/Debate1` | Two debators, turn-taking enforced in UI (active speaker highlighted). Claims checked as they speak. Optional per-turn time limits. |
| **Open Talk** | `/Debate1?mode=open` (or a "Open Talk" toggle) | Both participants talk simultaneously, no turn enforcement. Every check-worthy claim from either speaker is extracted and checked. This mode is the stress test: overlapping speech, interruptions, shorter fragments. |

Both modes feed the **same** pipeline; only the UI turn-management differs. The pipeline is speaker-scoped from the start, so it handles both without branching.

### 1.4 The Facts Display (`/Facts`)
A dedicated, high-contrast, large-type **broadcast view** meant to be projected on a screen for the whole room.

Per fact-check card:
- **Speaker name** (who made the claim) — prominently displayed, color-coded per participant
- **Claim text** (as spoken, normalized)
- **Verdict badge** — ✅ TRUE / ❌ FALSE / ⚠️ MIXED / ❓ UNVERIFIABLE
- **Confidence** (0–1) as a bar
- **Evidence links** (source title + URL) — clickable
- **One-line reasoning**
- **Timestamp** (relative, "12s ago") and the session's running tally (e.g. `False: 4 · Mixed: 2 · Unverifiable: 1`)

Design intent: the display makes misinformation **visible and attributable in the moment** — the core "live fact-checker" value proposition. Cards for FALSE/MIXED verdicts are emphasized; TRUE verdicts are shown compactly (or optionally hidden) so the display stays readable.

### 1.5 Site Map
```
/                    → landing: "Create a room" / "Join a room" / "Open Facts display"
/Debate1             → room (host + guest, live transcript, mic meters, per-participant panels)
/Debate1?mode=open   → same room, Open Talk mode
/Debate2 …           → additional rooms (room code = arbitrary slug)
/Facts?room=Debate1  → broadcast display of that room's verdicts
/Facts                → all active rooms (multi-room monitor)
```
Backend serves both the SPA and the WebSocket/SSE endpoints.

---

## 2. Tech Stack (Final Decisions)

| Layer | Choice | Rationale |
|-------|--------|-----------|
| **Frontend** | React + TypeScript + Vite | `getUserMedia` + `MediaRecorder` for per-participant mic capture; WebSocket client; RTL support for Arabic |
| **Backend API** | FastAPI (Python) | WebSocket + REST in one framework; Pydantic schemas shared with agents |
| **Orchestrator** | Custom async orchestrator over Redis Streams (or in-process asyncio for M1–M3) | Keeps agent contracts explicit; avoids framework lock-in |
| **ASR (transcription)** | **Groq API — `whisper-large-v3` or `whisper-large-v3-turbo`** | Free tier, OpenAI-compatible endpoint, 189–216× real-time speed factor, no GPU cost on our side |
| **Audio format** | Browser `MediaRecorder` → WebM/Opus → decode to **16 kHz mono FLAC** server-side | Groq downsamples to 16 kHz mono anyway; FLAC is lossless + smaller; WAV also supported if latency is critical |
| **Claim extraction LLM** | Local vLLM (Llama 3.1 8B Instruct) | Free, unlimited, low latency; multilingual (ar/en) |
| **Verification LLM** | Local vLLM (Llama 3.1 8B) + optional larger model for hard claims | Groq's free LLM tier (8K TPM) is far too tight for evidence reasoning |
| **Vector DB** | Qdrant (or Chroma for dev) | Hybrid retrieval: dense + BM25 |
| **Web search** | SearXNG (self-hosted) + optional Tavily | Avoids paid search; keeps citations verifiable |
| **Reranker** | Multilingual cross-encoder (mmarco-mMiniLMv2-L12-H384) | Same as LiveFC; filters irrelevant evidence, cuts hallucinated citations |
| **State** | Redis (session state, verdict log, claim cache) | Shared across agents; survives restarts |
| **UI broadcast display** | Same React app, `/Facts` route | No second frontend to maintain |

### 2.1 ASR Decision Detail (Groq)

**Endpoint:** `POST https://api.groq.com/openai/v1/audio/transcriptions` (OpenAI-compatible).
**Models:** `whisper-large-v3-turbo` (default) · `whisper-large-v3` (higher accuracy).

| Property | `whisper-large-v3` | `whisper-large-v3-turbo` |
|---|---|---|
| Real-time speed factor | 189× | 216× |
| WER (Groq published) | 10.3% | 12.0% |
| Translation endpoint | ✅ | ❌ (transcription only) |
| Cost (if we later upgrade) | $0.111/hr | $0.04/hr |

**Recommendation:** use `whisper-large-v3-turbo` as the default (speed matters most for live), keep `whisper-large-v3` behind a config flag `GROQ_ASR_MODEL` and A/B them on our own Arabic+English debate corpus in M2. Both are multilingual for **transcription** — we use the transcription endpoint, never translations, so Arabic stays in Arabic.

**Free-tier budget (verified against Groq docs):**

| Limit | Value (both models) |
|---|---|
| RPM | 20 requests/min |
| RPD | 2,000 requests/day |
| ASH | 7,200 audio-seconds/hour |
| ASD | 28,800 audio-seconds/day |
| Max upload | 25 MB (free tier) / 100 MB (dev tier) |
| Min billed length | **10 s per request** (a 3 s chunk is billed as 10 s) |
| Timestamp granularities | `segment` and `word` (both supported, `verbose_json`) |

### 2.2 ⚠️ Latency Reality Check (read before committing to a target)

Groq's speech-to-text is a **file-upload endpoint, not a streaming endpoint**. We must buffer audio client/server-side, then POST a chunk. Two consequences:

1. **Chunk-fill time dominates.** If we send a chunk every *C* seconds, the last *C* seconds of speech cannot be transcribed until the chunk completes. ASR contribution to latency ≈ *C* (fill) + ~0.3–0.8 s (inference + network) ≈ **C + 0.5 s**.
2. **Min 10 s billing makes small chunks expensive.** With chunk interval *C*, billed audio-seconds per wall-clock minute = `600/C` (each request billed at ≥10 s). The ASH budget only allows **120 billed audio-seconds per minute**.

Combining: `600/C ≤ 120` → **C ≥ 5 s**, and `60/C ≤ 20 RPM` → **C ≥ 3 s**. The binding constraint is **C ≥ 5 s**.

**Therefore:**
- **Realistic end-to-end latency with Groq: p50 ≈ 7–8 s, p95 ≈ 10 s.** Worst case the ASR stage alone costs 5.8 s (5 s chunk fill + 0.8 s inference); the downstream agents add ~4.2 s. The p50 is better than the p95 because a claim spoken just before a natural pause waits far less than the 5 s floor.
- The **< 3 s** target in the literature review is **not achievable** with hosted non-streaming ASR. We revise the target to **p50 ≤ 8 s / p95 ≤ 10 s**, and note the industry reference point: LiveFC-style live fact-checking systems report ~**14 s** from claim to on-screen citation — so a 10 s p95 is competitive, and the target is defensible in the paper.
- **Optional path to < 3 s:** run local `faster-whisper` (distil-large-v3) on GPU for the live path and use Groq as a second-pass corrector / fallback. Deferred to a stretch goal (M5), not the critical path.

**Adaptive chunking (implement in M2):** send a chunk when *any* of these fire —
- VAD detects ≥ 500 ms silence (silence is free to skip — no request, no billing), **and** elapsed ≥ 5 s; or
- elapsed ≥ 10 s of continuous speech (cap chunk size for ASH headroom); or
- participant pauses speaking (natural flush point → lowest latency, best transcript quality).

This yields ~5–10 s chunks in practice, keeps ASH utilization near 50–70% of budget, and gives the *lowest* latency exactly when it matters (right after someone finishes a sentence). Rough capacity: one free account sustains roughly **2–4 hours of continuous two-person debate** before hitting ASH/ASD, and 2,000 requests/day caps it at ~4 h of speech at 10 s chunks.

**Failure handling required:** 429 → honor `retry-after`, exponential backoff, drop to a lower-priority queue; if transcription fails for a chunk, mark the gap in the transcript (`[inaudible]`) rather than silently skipping — the facts display must never imply "nothing was said".

---

## 3. System Architecture

```
┌── Browser (Debator 1) ─┐        ┌── Browser (Debator 2) ─┐        ┌── /Facts display ──┐
│ getUserMedia → MediaRecorder │ │ getUserMedia → MediaRecorder │ │  read-only SSE view  │
└──────────┬─────────────┘        └──────────┬─────────────┘        └──────────┬──────────┘
           │ WebSocket (Opus chunks)           │                                │ SSE
           ▼                                   ▼                                ▲
┌──────────────────────────────────────────────────────────────────────────────────┐
│                              FastAPI  /  Session Manager                          │
│  room registry · per-speaker audio buffers · VAD · chunk assembler                │
└──────────┬───────────────────────────────────────────────────────────────────────┘
           │ 16k mono FLAC chunk (5–10 s) per speaker
           ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│  A1  TRANSCRIPTION AGENT  — Groq whisper-large-v3(-turbo), verbose_json,           │
│                            word+segment timestamps, per-speaker channel           │
└──────────┬───────────────────────────────────────────────────────────────────────┘
           │ TranscriptSegment{speaker_id, text, start, end, words[]}
           ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│  A2  CLAIM EXTRACTION AGENT — vLLM Llama-3.1-8B, bilingual prompt, JSONL out,     │
│                            multi-turn context, check-worthiness filter            │
└──────────┬───────────────────────────────────────────────────────────────────────┘
           │ Claim{id, text, speaker, ts, type, confidence}
           ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│  A3  VERIFICATION AGENT — query decomposition → hybrid retrieval (Qdrant +        │
│      SearXNG + fact-check archive) → cross-encoder rerank → Pro/Con LLM agents    │
│      → judge consensus → per-URL source validation                              │
└──────────┬───────────────────────────────────────────────────────────────────────┘
           │ VerificationResult{verdict, confidence, evidence[], reasoning}
           ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│  A4  AGGREGATOR AGENT — trust-weighted consensus, staleness check → final event  │
└──────────┬───────────────────────────────────────────────────────────────────────┘
           │ FactCheckEvent → Redis pub/sub → SSE → /Facts display + room UI
```

### 3.1 Speaker Attribution (free)
Because **each participant is a separate audio stream**, speaker identity is known at the transport layer — no diarization model (pyannote) required. This removes ~200 ms of latency and a whole dependency from the pipeline. Server assigns a `speaker_id` per WebSocket connection and stamps it onto every transcript segment and claim.

> Risk to note in the paper: per-device capture means one person cannot "hide" behind another speaker, but it also means a shared room mic/laptop speaker setup breaks attribution. We support a *shared-device* fallback (single stream, VAD-segmented, attributed to the room's host) for the demo if phones are unavailable.

### 3.2 Orchestrator Responsibilities
- Session lifecycle: `CREATED → LIVE → PAUSED → ENDED` (+ `ERROR → RECOVERING`)
- Per-room state: participants, transcript buffer, claim ledger, verdict log, running tallies
- **Backpressure:** bounded queues; drop-oldest for transcription, drop-newest for verification; never block the mic ingest
- **Latency budgeting:** per-stage timeouts (transcribe 8 s / extract 6 s / verify 20 s / aggregate 2 s), parallel evidence retrieval, cache-first lookups
- **Caching:** embedding-similarity cache of verified claims (cos ≥ 0.85 → < 1 s re-verdict); a claim re-raised in a debate is usually the same claim
- **Rate-limit governance:** a Groq token-bucket that respects RPM/RPD/ASH, with a visible quota meter in the admin view
- Observability: per-stage latency histograms, verdict accuracy logging, Groq quota consumption

---

## 4. Milestones

### M1: Foundation (Week 1–2)
- [ ] Lock agent interfaces (Pydantic schemas: `TranscriptSegment`, `Claim`, `VerificationResult`, `FactCheckEvent`)
- [ ] Repo + CI (lint, type-check, pytest)
- [ ] FastAPI skeleton: `/health`, session manager stub, Redis wiring
- [ ] Docker compose: Redis, Qdrant, SearXNG, vLLM (Llama-3.1-8B)
- [ ] Groq API client wrapper + token-bucket rate limiter + quota meter
- [ ] **Decide:** local vLLM vs hosted LLM for the agents

### M2: Transcription via Groq (Week 3–4)
- [ ] Browser mic capture → WebSocket → server audio buffer (per speaker)
- [ ] VAD (Silero/WebRTC) + adaptive chunk assembler (5–10 s rule, silence-skip)
- [ ] Groq `whisper-large-v3-turbo` integration (`verbose_json`, word+segment timestamps)
- [ ] A/B `whisper-large-v3` vs `-turbo` on our Arabic+English corpus → pick default
- [ ] Per-speaker attribution working end-to-end
- [ ] Unit tests: chunk assembler, VAD gating, 429/retry path, ASH quota accounting
- [ ] **Checkpoint:** live transcript on screen, WER measured per language

### M3: Room App + Facts Display (Week 4–5) ← *runs parallel with M2/M4*
- [ ] `/Debate1` room flow: create room → enter name → mic → invite link
- [ ] Guest joins same URL from a second device; both appear as named participants
- [ ] Open Talk mode toggle (`?mode=open`): no turn enforcement, both streams active
- [ ] `/Facts` broadcast display: verdict cards, speaker names, confidence bars, evidence links, running tally, RTL support
- [ ] Room UI: live transcript, mic level meters, active-speaker indicator

### M4: Claim Extraction + Verification (Week 5–7)
- [ ] Claim extraction agent (bilingual prompts, JSONL streaming, check-worthiness filter, multi-turn context)
- [ ] Qdrant + knowledge-base ingestion (Wikipedia ar/en, government/World Bank/IMF statistics)
- [ ] SearXNG web search + fact-check archive index
- [ ] Hybrid retrieval + multilingual cross-encoder rerank
- [ ] Pro/Con agent debate + judge consensus + **per-URL source validation** (kills hallucinated citations)
- [ ] Aggregator: trust-weighted consensus, OUTDATED staleness flag
- [ ] Evaluation harness: labeled live-debate claim set (ar + en)

### M5: Integration, Polish, Arabic (Week 7–9)
- [ ] Full pipeline wired over Redis Streams; end-to-end latency measured and tuned
- [ ] Graceful degradation: Groq 429, search timeout, vLLM OOM, partial evidence
- [ ] Arabic: claim-extraction prompts, Arabic KB sources, RTL end-to-end, Arabic-specific WER
- [ ] Caching + quota governance so a full debate never exhausts the free tier
- [ ] *(Stretch)* local `faster-whisper` fast path for the < 3 s target, Groq as corrector

### M6: Evaluation, Demo, Paper (Week 9–11)
- [ ] Run full evaluation suite (§6 of the research paper)
- [ ] Baselines: single-agent, text-only, English-only, offline (no latency cap)
- [ ] AVeriTeC-Live composite metric; latency percentiles per stage
- [ ] 30-minute live demo, 2 phones + projected `/Facts` display
- [ ] Final research paper, runbook, presentation

---

## 5. Deliverables & Success Criteria

| Milestone | Deliverable | Success Criteria |
|-----------|-------------|------------------|
| M1 | Running orchestrator skeleton + Groq client | Health endpoints respond; quota meter live |
| M2 | Live transcription pipeline | Streaming transcript on screen; WER < 12% (en) / < 20% (ar); attributed per speaker |
| M3 | Room app + Facts display | Two phones join one room by link; `/Facts` shows live verdict cards with speaker names |
| M4 | Claim extraction + verification | Claim F1 > 0.75; verdict macro-F1 > 0.80 on labeled set; source-hallucination < 5% |
| M5 | End-to-end live system | **p50 ≤ 8 s / p95 ≤ 10 s**; no quota exhaustion across a 30-min debate; Arabic at parity |
| M6 | Demo + paper | Stable 30-min session; full evaluation report; reproducible runbook |

**Headline metric (AVeriTeC-Live):** a claim counts as *verified* only if the verdict is correct **and** the evidence passes the quality threshold **and** the verdict was delivered within the latency budget.

---

## 6. Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| **Groq free tier exhausted mid-demo** (ASH/RPD) | High | **High** | Adaptive 5–10 s chunking; VAD silence-skip; token-bucket with quota meter; cache verified claims (re-asks are free); pre-warm quota before a demo; a 429 must degrade to "verdict pending", never crash |
| **Latency > 10 s p95** (Groq is not a streaming ASR) | High | High | Accept p50 ≈ 7–8 s / p95 ≈ 10 s as the target (beats the ~14 s industry reference); keep the chunk floor at the 5 s metering minimum; stretch goal = local faster-whisper fast path for < 3 s |
| **Min 10 s billing wastes quota on short chunks** | High | Medium | Never send chunks < 5 s; skip silence entirely; batch on natural pauses |
| **Hallucinated citations / false confidence** | High | High | Strict "must cite a fetched, validated URL" rule; per-URL verification pass; confidence gate below which we emit UNVERIFIABLE instead of a guess |
| **Arabic claim-verification quality** (no public Arabic benchmark) | High | High | Build a small labeled Arabic debate-claim set; curate Arabic KB early; fall back to English authoritative sources via translation at query time; report per-language metrics honestly |
| **Open Talk mode: overlapping speech** | Medium | Medium | Per-device capture means no acoustic overlap between channels; VAD per channel; no turn logic needed |
| **Web search latency / rate limits** | Medium | Medium | SearXNG self-hosted + caching + parallel fetch + hard timeout (5 s) → partial evidence still yields a verdict with lower confidence |
| **vLLM GPU OOM on shared box** | Medium | Medium | Quantize (AWQ/GPTQ 8B); degrade to a smaller model; queue depth limits |
| **Browser mic permissions / iOS Safari limits** | Medium | Medium | Test on iOS Safari + Android Chrome early (M3); provide a "type instead of speak" fallback input |
| **WebSocket audio backpressure** | Medium | Medium | Bounded per-speaker buffer; drop-oldest audio under pressure (never grow unbounded) |

---

## 7. Team Roles (3 members)

| Member | Role | Responsibilities |
|---|---|---|
| **Faisal Alkhalili** | RAG Engineer | Qdrant KB ingestion, SearXNG, reranking, verification agents, citation validation |
| **Ahmad Balubaid** | NLP / Orchestrator | Groq ASR pipeline, VAD/chunking, claim extraction, agent contracts, integration, demo |
| **Mohammed Fouad** | Full-stack | React room UI, `/Facts` broadcast display, WebSocket/audio plumbing, load tests, UI polish |

Shared: Arabic prompts (NLP), evaluation harness and Arabic claim-set annotation (all three,
per-language reporting is a joint responsibility).

---

## 8. Weekly Cadence
- **Mon** sprint planning (30 min) · **Wed** sync (15 min) · **Fri** demo + retro (45 min) · daily async updates in GitHub Issues

---

## 9. Definition of Done
- [ ] Two participants join one room by link from two phones; both transcribed and attributed
- [ ] `/Facts` displays live verdict cards with speaker names, confidence, and working evidence links
- [ ] Open Talk mode: both talk simultaneously; claims from both still extracted and checked
- [ ] p50 end-to-end latency ≤ 8 s and p95 ≤ 10 s, measured and reported per stage
- [ ] Claim extraction F1 > 0.75; verdict macro-F1 > 0.80; source-hallucination < 5%
- [ ] A 30-minute session never exhausts the Groq free tier
- [ ] Arabic and English metrics reported separately
- [ ] All tests pass; full evaluation report; reproducible runbook; final paper

---

## 10. Open Questions
1. Do we want the Facts display to show TRUE verdicts, or only FALSE/MIXED? (readability vs transparency)
2. Public URL for the demo — needs HTTPS for `getUserMedia` on non-localhost origins. Hosting options?
3. Is the Arabic requirement central to the course deliverable, or a stretch? (no public Arabic live-fact-check benchmark exists)
4. Do we allow a 4th API (Tavily) for search reliability, or stay fully free-tier?
5. Local vLLM on the shared box, or a hosted LLM for the verification agents?
