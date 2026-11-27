# A Live Debate Fact-Checker using a Multi-Agent Orchestrator: Speech-Native, Bilingual Claim Verification under a Latency Budget

**Ahmd — NLP Course Project**
**Version 1.0 · Research Paper**

---

## Abstract

Automated fact-checking has matured along a three-stage pipeline — claim detection, evidence retrieval, and verdict prediction — and is now moving toward agentic architectures in which specialised LLM agents critique, retrieve, and adjudicate. Separately, streaming automatic speech recognition (ASR) has become accurate enough for live use. These two literatures have matured largely in isolation: fact-verification research assumes a *text* claim as input and evaluates offline, while live speech systems solve real-time transcription without the multi-agent verification machinery that modern fact-checking requires. This paper reviews 27 published studies spanning automated fact-checking (FEVER, FEVEROUS, AVeriTeC), multi-agent LLM verification (FC-MAD, DebateCV, MAD-Fact, InsightSwarm), live fact-checking systems (LiveFC, LS-FCA, Factiverse), streaming ASR (Whisper-Streaming, Whispy, SWIM, Whisper-T), and Arabic/multilingual misinformation work. From this review we derive a five-part gap analysis and restate the problem as *producing grounded, attributable verdicts on speech-native claims within a hard wall-clock budget, in two languages*. We propose a four-agent orchestrator (Transcription → Claim Extraction → Verification → Aggregator) integrated with a multi-room web application in which each participant contributes a separate microphone stream to a room identified by URL, and in which a shared broadcast display renders false claims and their speakers in real time. A hosted Whisper inference service is used for ASR; we derive the chunking policy that its metering model forces upon us, and show that it constrains end-to-end latency to a median of roughly 7–8 s and a p95 of roughly 10 s — slower than the 3-second target often assumed, but faster than the ~14 s claim-to-citation latency reported for deployed live fact-checking systems. We define a six-layer evaluation protocol spanning transcription quality, claim detection, evidence retrieval, verdict accuracy, calibration, and system latency, and introduce **AVeriTeC-Live**, a composite acceptance metric requiring verdict correctness, evidence quality, and on-time delivery simultaneously. We state falsification criteria that would cause us to abandon the multi-agent or bilingual design.

**Keywords:** automated fact-checking, multi-agent systems, large language models, streaming ASR, evidence retrieval, real-time systems, Arabic NLP

---

## 1. Introduction

Misinformation is not only a text problem. Its most consequential form in a live setting is **spoken**: a politician asserts a statistic on camera, a panelist repeats a debunked figure on air, a streamer repeats a health rumour to thousands. Professional fact-checking organisations respond in hours to days, producing written reports for an audience that has already moved on. The gap is temporal first, and modal second.

Two research communities have produced the ingredients for closing that gap, but they have not yet combined them.

**Automated fact-checking** has converged on a stable pipeline. Since the FEVER release (Thorne et al., 2018), the field has treated claim verification as three coupled tasks: deciding whether a sentence constitutes a *check-worthy claim*, retrieving *evidence* for it, and predicting a *verdict* conditional on that evidence. This framing was formalised in Wang et al. (2018) and consolidated in the TACL survey (Guo et al., 2022), which consistently identifies evidence retrieval — not verdict classification — as the dominant error source. The datasets matured in parallel: from synthetic Wikipedia-grounded claims (FEVER, 185,445 claims) to structured-plus-unstructured evidence (FEVEROUS, 87,026 claims) to genuinely real-world claims annotated by professional fact-checkers (AVeriTeC, 4,568 claims from 50 organisations, with question–answer evidence pairs and written justifications).

**Agentic verification** is the field's response to LLM unreliability. Single-agent prompting remains prone to hallucinated citations and brittle multi-hop reasoning. A wave of 2025–2026 work replaces the single call with a *population* of role-specialised agents that retrieve, critique, and adjudicate: FC-MAD proposes training-free multi-agent debate with judge-guided consensus; DebateCV frames claim verification explicitly as a debate; MAD-Fact extends the pattern to long-form factuality; InsightSwarm pairs adversarial Pro/Con agents with a separate per-URL validation agent and reports source hallucination falling from 15–30% to below 3%.

**Streaming ASR** is the third ingredient. Whisper (Radford et al., 2022) delivers strong multilingual transcription but was designed for offline, complete audio — it consumes fixed 30-second windows. The systems that retrofit real-time behaviour (Whisper-Streaming's LocalAgreement policy, Whispy's Levenshtein agreement, SWIM's buffer merging, Whisper-T's hush-word and beam-pruning optimisations) all trade a small word-error-rate penalty for a latency reduction, settling in the 0.5–3.4 second range, and establish that real-time speech is an engineering problem already largely solved.

**The gap is the seam.** Multi-agent verification research evaluates on *text* claims, offline, unbounded by time. Live speech systems solve transcription but delegate verification to a single model or a single retrieval call. The intersection — a speech-native, agentic, citation-grounded, bilingual fact-checker that must deliver within a wall-clock budget — is unoccupied, and each individual component's constraints are *aggravated* rather than relieved by integration. Chunked hosted ASR, for instance, is *less* streaming than a purpose-built local streaming ASR, because the metering model forbids chunks shorter than five seconds.

### 1.1 Contributions
1. A **systematic review of 27 published studies** across five literatures (fact-checking benchmarks, multi-agent LLM verification, live fact-checking systems, streaming ASR, Arabic/multilingual misinformation), with a synthesis of findings and a five-part gap analysis (§3).
2. A **restated problem definition** that foregrounds the constraint the literatures ignore: verification quality rises with more agent rounds while live delivery demands fewer (§4).
3. A **concrete four-agent architecture** and its integration with a multi-room web application with per-participant audio capture and a shared public "Facts" display (§5).
4. A **derived chunking and metering policy** for hosted Whisper inference, and an honest latency analysis showing why the naive 3-second target fails and what replaces it (§5.4, §6.6).
5. A **six-layer evaluation protocol** and a novel **AVeriTeC-Live** composite metric that requires verdict correctness, evidence quality, and on-time delivery simultaneously, plus explicit falsification criteria (§6, §7).

---

## 2. Project Scope

### 2.1 In Scope
- **Input:** live microphone audio from ≥ 2 debate participants, each captured as a **separate stream** by their own browser, in Arabic and/or English.
- **Application:** a multi-room web application. A room is created by URL (`/Debate1`); a second participant joins **the same link** from their own phone and enters a display name. Two interaction modes: *Structured Debate* (turn-taking enforced in the UI) and *Open Talk* (both speak simultaneously, no turn management).
- **Pipeline:** streaming transcription → check-worthy claim extraction → multi-agent evidence-based verification → trust-weighted aggregation.
- **Output:** a live **Facts display** (`/Facts`), projected for the room, rendering each verdict card with speaker name, claim text, verdict badge (TRUE / FALSE / MIXED / UNVERIFIABLE), confidence bar, evidence links, one-line reasoning, and a running tally — making false statements **visible and attributable in the moment**.
- **Languages:** Arabic and English, with metrics reported separately.

### 2.2 Out of Scope
- Fully autonomous adjudication with no human oversight; deepfake / synthetic-speech detection (adjacent problem, distinct literature); opinion and satire classification beyond check-worthiness filtering; persistence of fact-checks beyond the session (no long-term claim ledger).

### 2.3 Constraints
- **Hosted, free-tier ASR** (no GPU budget for local Whisper in the critical path).
- **Free-tier LLM hosting** for agents, or local vLLM on a shared machine.
- **~8 GB class shared machine** for self-hosted services (Qdrant, SearXNG, Redis, vLLM at 8B quantised).
- **Browser-based capture** (phones and laptops), which constrains audio formats and requires HTTPS for `getUserMedia` on non-localhost origins.

---

## 3. Literature Review

### 3.1 Method
We surveyed works meeting three criteria: (i) peer-reviewed publication or a well-documented preprint; (ii) a component of the live fact-checking pipeline (ASR, claim detection, evidence retrieval, verification, aggregation) or a system integrating several; (iii) reported quantitative evaluation. English- and Arabic-language venues were considered. Twenty-seven studies are retained, organised into five literatures (§3.2–3.6), with findings synthesised in §3.7 and gaps derived in §3.8.

### 3.2 Literature A — Automated fact-checking: task, methods, benchmarks

| # | Study | Year | Contribution |
|---|---|---|---|
| A1 | Thorne et al., **FEVER** (NAACL) | 2018 | 185,445 claims vs. Wikipedia; SUPPORTED / REFUTED / NOT ENOUGH INFO; the canonical three-stage pipeline (document retrieval → evidence selection → textual entailment); inter-annotator agreement 0.6841 Fleiss κ; baseline 31.87% strict accuracy / 50.91% ignoring evidence correctness. |
| A2 | FEVER Shared Task baselines | 2018 | Established the evaluation trio: evidence F1, label accuracy, and the composite FEVER score. |
| A3 | Wang et al., *Automated Fact Checking: Task Formulations, Methods and Datasets* (COLING) | 2018 | Unified the field's formulations; identified **evidence** as the distinguishing variable across approaches. |
| A4 | Guo, Schlichtkrull & Vlachos, *A Survey on Automated Fact-Checking* (TACL) | 2022 | The reference survey: claim detection, evidence retrieval, verdict prediction, explanation generation. |
| A5 | *Using NLP for Fact Checking: A Survey* (MDPI) | 2021 | Concludes that generalised fact-checking still requires improvement before widespread use. |
| A6 | Panchendrarajan & Zubiaga, *Claim detection for automated fact-checking* (NLPJ) | 2024 | Dedicated review of the check-worthiness step — the least standardised of the three. |
| A7 | Aly et al., **FEVEROUS** (NeurIPS D&B) | 2021 | 87,026 claims requiring both unstructured (sentences) and structured (tables) evidence; retriever coverage 55% at passage level. |
| A8 | Schlichtkrull, Guo & Vlachos, **AVeriTeC** (NeurIPS) | 2023 | 4,568 **real-world** claims from 50 fact-checking organisations, with question–answer evidence pairs, written justifications, and a temporal guarantee (evidence predates the claim). |
| A9 | AVeriTeC Shared Task | 2024 | +2,000 real-world claims; the AVeriTeC score requires **both** a correct verdict and evidence meeting a quality threshold. |
| A10 | Lee et al., **Ev2R** (arXiv 2411.05375) | 2024 | Reference- and proxy-based scorers for evidence retrieval, decomposing evidence into atomic facts and scoring precision/recall. |

**Finding A.** The pipeline shape is settled; the open problems are *realism* and *evidence*. Synthetic Wikipedia claims (A1) gave way to structured evidence (A7) and then to real claims with professional annotations (A8). Evidence retrieval is consistently the bottleneck: FEVER's retrieval module failed to find *any* correct evidence in 58.27% of cases; FEVEROUS reached only 55% passage coverage; and A9/A10 formalise evaluation that penalises ungrounded answers.

### 3.3 Literature B — Multi-agent LLM verification

| # | Study | Year | Contribution |
|---|---|---|---|
| B1 | FC-MAD, *Debating to verify* (ScienceDirect) | 2026 | Training-free multi-agent debate: structured critique, context summarisation, judge-guided consensus. Direct response to single-agent hallucination. |
| B2 | *Towards Robust Fact-Checking: A Multi-Agent System* (arXiv 2506.17878) | 2025 | Distributes claim parsing, query generation, evidence retrieval, and verdict synthesis across distinct agents. |
| B3 | **DebateCV**, *Debate-driven Claim Verification* (ACM) | 2026 | First framework to frame verification as multi-agent debate, modelled on professional fact-checker practice; targets claims needing multifaceted evidence. |
| B4 | **MAD-Fact** (arXiv 2510.22967) | 2025 | Debate-based verification for long-form factuality, with a dedicated long-form dataset and weighted metrics. |
| B5 | **InsightSwarm** (IJRASET) | 2025 | Production-shaped: Pro/Con role-locked agents with live retrieval, a separate **FactChecker** that fetches and validates every cited URL, human-in-the-loop interruption, and adaptive confidence calibration. F1 0.81 vs. 0.68 zero-shot LLM and 0.56 keyword baseline on a 100-claim FEVER-derived set; source hallucination 15–30% → **< 3%**; median e2e latency 47 s. |

**Finding B.** The multi-agent turn has produced a consistent mechanism: *role-locked disagreement plus an adjudicator*, with a separate validation layer that checks whether cited sources actually support the claim. The measurable wins are largest exactly where single-agent prompting is weakest — source faithfulness and hard multi-hop claims. The cost is **latency**: InsightSwarm's 47 s median is a batch number, unusable live. Crucially, none of these works addresses a *deadline*, and none ingests speech.

### 3.4 Literature C — Real-time and live fact-checking systems

| # | System | Year | Contribution |
|---|---|---|---|
| C1 | **LiveFC** | 2024 | The closest prior art to this project: live audio → `whisper-large-v3` + VAD → online diarization with overlap awareness → claim normalisation with Mistral-7b → claim decomposition into questions → multi-source retrieval (Google, Bing, Wikipedia, You.com, Semantic Scholar, plus a 280K-claim FactiSearch index) → multilingual cross-encoder reranking → fine-tuned XLM-RoBERTa entailment with majority voting. Deployed on the 2024 US presidential debate: identified all 30 claims verified by PolitiFact; **macro P/R/F1 = 82.59 / 85.78 / 83.92** (weighted F1 87.26). |
| C2 | **LS-FCA** | 2025 | Streaming live-stream debunking via an incremental knowledge graph and RL-guided evidence selection; 32,458 Korean utterances; **precision 94.6%, recall 87.3%, 1.4 s per claim**; scales to 3,200 concurrent streams under 1.6 s. |
| C3 | **Factiverse** (industry) | 2024–2026 | Commercial live fact-checking; 757 claims detected in the 2024 US debate; 2026 roadmap for fully real-time. |
| C4 | **Stanzo / ganzo** (open source) | 2024 | Live debate fact-checker: Deepgram nova-3 (streaming + diarization) → Gemini 2.0 Flash claim extraction with multi-turn context and streaming JSONL → Perplexity Sonar verdicts; async claim-triggered verification decoupled from extraction throughput. |

**Finding C.** Live fact-checking is *demonstrated* — C1 matched professional fact-checkers on a real debate, and C4 shows the architectural pattern (async verification, streaming JSONL, multi-turn extraction context) that we adopt. But the systems do not converge. C1 is speech-native but uses fine-tuned heavyweight models and reports no end-to-end latency; C2 is fast but text-only, single-language, and its RL policy is trained on a closed Korean corpus; C3 is proprietary and unbenchmarked; C4 is a thin prototype with no evaluation. **None combines low latency, agentic verification, and evidence-grounded citation.**

### 3.5 Literature D — Streaming ASR

| # | Study | Year | Contribution |
|---|---|---|---|
| D1 | Radford et al., **Whisper** | 2022 | Multilingual seq2seq ASR, 680k hours weak supervision, 97 languages; zero-shot robustness. Not designed for streaming. |
| D2 | Ma et al., **Whisper-Streaming** | 2023 | LocalAgreement-2 policy with self-adaptive latency; **3.3 s** average delay (English), WER +2% vs. offline. |
| D3 | **Whispy** (arXiv 2405.03484) | 2024 | Levenshtein-agreement live transcription; **0.88–1.66 s** delay with large-v3, 0.44 s with base; robust to input jitter. |
| D4 | **SWIM** (arXiv 2601.17097) | 2025 | Model-level parallelisation for multi-client real-time Whisper; **~2.4 s** at 5 clients, stable to 20 clients; multilingual (en/it/es). |
| D5 | **Whisper-T** (arXiv 2412.11272) | 2024 | Edge-optimised streaming: hush words to suppress hallucination, beam pruning, CPU/GPU pipelining; **0.5 s** per-word delay at <10 W. |
| D6 | Groq speech-to-text docs (hosted) | 2025 | `whisper-large-v3` (189× RTF, 10.3% WER) and `whisper-large-v3-turbo` (216× RTF, 12.0% WER); file-upload endpoint; word + segment timestamps; 25 MB free-tier upload; **10 s minimum billed length per request**. |

**Finding D.** Real-time ASR is a solved engineering problem *for locally-hosted models*: 0.5–3.4 s latency is routine. Hosted ASR is different. D6 exposes a **metering constraint with a direct latency consequence**: a chunk shorter than 10 s is billed as 10 s, and the free tier meters *audio seconds per hour* (7,200 ASH). That combination forbids sub-5-second chunks (§5.4). Hosted ASR therefore trades the sub-second latency of D2–D5 for operational simplicity and zero GPU cost — an acceptable trade for a course project, but one that must be stated honestly in the latency target rather than assumed away.

### 3.6 Literature E — Arabic and multilingual misinformation

| # | Study | Year | Contribution |
|---|---|---|---|
| E1 | **ArFake** (arXiv 2509.22808) | 2025 | Multi-dialect Arabic synthetic-speech generation and detection; documents the low-resource Arabic gap — data scarcity, complex morphology, non-standard orthography. |
| E2 | *An algorithmic system for Arabic fake news detection* (Scientific Reports) | 2026 | Confirms Arabic remains an underexplored domain; most work is English-centric. |
| E3 | A4, A8, A9 (survey and datasets) | 2021–2024 | Fact-checking benchmarks are overwhelmingly English; no public Arabic live-fact-check benchmark exists. |

**Finding E.** The Arabic gap is *structural*, not incidental: there is no Arabic equivalent of FEVER or AVeriTeC, so Arabic claim-verification quality cannot be measured against a standard and must be assessed on a self-annotated corpus. Arabic ASR itself is supported natively by Whisper (D1) and by the hosted service (D6), so the *front-end* is not the constraint — the *verification* corpus and prompt coverage are.

### 3.7 Synthesis
Six findings emerge:
1. **The pipeline is standard; realism and evidence are the hard parts.** Claim detection → evidence retrieval → verdict prediction is the consensus architecture, and evidence retrieval is the dominant error source (A1, A7, A9, A10).
2. **The ground truth has matured realistically.** AVeriTeC (A8) is the right foundation for a project that must claim realistic evaluation.
3. **Multi-agent verification works and is the right mechanism**, with the largest measured gains in source faithfulness (B1–B5), at a substantial latency cost that no prior work has had to defend.
4. **Live fact-checking is proven but fragmented** (C1–C4): speech-native, low-latency, and agentic capabilities exist in separate systems, never in one.
5. **Streaming ASR is solved locally, and constrained when hosted** (D1–D6): 0.5–3.4 s locally, but ≥ 5 s chunk granularity under hosted metering.
6. **Arabic is the least-served dimension** (E1–E3) at every layer except ASR.

### 3.8 Gap Analysis
- **G1 — Speech-to-verdict latency.** No published system simultaneously achieves a bounded end-to-end latency *and* agentic, multi-source, citation-grounded verdicts. C1 is speech-native but unbenchmarked on latency; C2 is fast but text-only; B5 is agentic but takes 47 s.
- **G2 — Agentic verification under a deadline.** Multi-agent debate (B1–B4) is evaluated offline; the interaction between *number of debate rounds* and *a wall-clock budget* is unstudied. No work reports how to degrade verification quality gracefully as time runs out.
- **G3 — Speech-native claim extraction.** Debate claims arrive as fragmented, pronoun-heavy, error-bearing ASR output. C1 normalises with an LLM; C4 uses multi-turn context; neither is systematically evaluated as a claim-detection task over speech.
- **G4 — Arabic live fact-checking.** No Arabic live fact-checking system, no Arabic claim-verification benchmark, and no Arabic-specific evaluation of any agentic pipeline (E1–E3).
- **G5 — No standard evaluation for live fact-checking.** AVeriTeC scores verdict + evidence but ignores latency and claim coverage; WER covers only ASR; macro-F1 alone (C1) ignores latency, evidence, and coverage. No metric scores the *joint* requirement.

---

## 4. Restated Problem Definition

**Given** a live multi-participant debate captured as *K ≥ 2* concurrent audio streams in Arabic and/or English, **produce** a time-ordered stream of fact-check events *E = {e₁, …, eₙ}* such that every check-worthy factual claim is:

1. **detected** from streaming, speaker-attributed, normalised transcript segments (handling disfluency, interruption, and ASR error);
2. **verified** against current, multi-source evidence (local knowledge base + live web search + fact-check archive) by an ensemble of role-specialised agents reaching a **consensus verdict**;
3. **delivered** with a calibrated confidence, supporting/contradicting citations that have been *independently validated*, and a one-line justification;
4. within a **bounded end-to-end latency** (target p50 ≤ 8 s, p95 ≤ 10 s, §5.4) from the moment the claim is spoken;
5. in **both Arabic and English**, with per-language metrics reported.

The system additionally must satisfy an **attribution requirement**: every event names the participant who uttered the claim, and these attributions must be displayed to the room in a form that makes false statements visible in real time.

The central technical tension, unaddressed in prior work (G2), is: **verification quality increases with the number of agent rounds and retrieved sources, while live delivery imposes a hard ceiling on both.** The orchestrator's design problem is therefore not "how do we verify well" but "how do we maximise verification quality *subject to* a deadline, with graceful degradation" — a constrained-optimisation framing, not an engineering-sequencing one.

---

## 5. Proposed Techniques

### 5.1 System Architecture

```
Browser (Debator 1)          Browser (Debator 2)           /Facts display
 getUserMedia                 getUserMedia                  read-only SSE
 MediaRecorder                MediaRecorder                      ▲
      │ WS (Opus)                 │ WS (Opus)                   │ SSE
      └──────────────┬─────────────┘                            │
                     ▼                                          │
        ┌────────────────────────────────────┐                   │
        │ FastAPI · Session Manager          │                   │
        │ room registry · per-speaker audio  │                   │
        │ buffers · VAD · chunk assembler     │                   │
        └──────────────┬─────────────────────┘                   │
                       │ 16 kHz mono FLAC chunk (5–10 s)/speaker  │
                       ▼                                         │
   A1 TRANSCRIPTION  Groq whisper-large-v3(-turbo)              │
        └──────────────┬───────────────────────────────────────► │
                       ▼                                         │
   A2 CLAIM EXTRACTION  vLLM Llama-3.1-8B, bilingual, JSONL     │
        └──────────────┬───────────────────────────────────────► │
                       ▼                                         │
   A3 VERIFICATION  decompose → hybrid retrieve → rerank        │
                     → Pro/Con agents → judge → URL validation   │
        └──────────────┬───────────────────────────────────────► │
                       ▼                                         │
   A4 AGGREGATOR  trust-weighted consensus · staleness check     │
                       └────────────────────────────────────────►┘
```

**A1 — Transcription.** Hosted Whisper via an OpenAI-compatible endpoint, `whisper-large-v3-turbo` by default with `whisper-large-v3` selectable for accuracy, `response_format=verbose_json` with **both** word and segment timestamp granularities. Per-speaker channels, VAD-gated adaptive chunking (§5.4), 16 kHz mono FLAC.

**A2 — Claim Extraction.** An instruction-tuned multilingual LLM (local vLLM, Llama-3.1-8B) reading a rolling transcript window with multi-turn session context (following C4), emitting JSONL so claims can be inserted as they are produced (following C4's streaming-JSONL pattern). Filters opinions, hedges, predictions, and rhetorical questions. Bilingual prompt templates; claim typology (factual / statistical / causal / comparative) and a per-claim confidence used to gate downstream work.

**A3 — Verification.** Retrieval-augmented, decomposed into: (i) claim → sub-questions; (ii) hybrid retrieval (dense vector store over a curated KB + live web search + a fact-check-archive index), following C1's multi-source design and C2's incremental-KG freshness principle; (iii) multilingual cross-encoder reranking to filter irrelevant evidence (as in C1); (iv) **Pro/Con agent debate with a judge** for consensus (B1–B4); (v) **per-URL validation** — every cited URL is fetched and scored for topical relevance to the claim, with invalid citations rejected (B5), which is the mechanism that took source hallucination below 3%.

**A4 — Aggregation.** Trust-weighted consensus over the agent ensemble, weighted by source credibility and agent confidence; a staleness check producing an `OUTDATED` verdict for claims that were true at some point but whose data has since changed; and a rule that a verdict without validated evidence is emitted as `UNVERIFIABLE` rather than a guess.

**Orchestrator.** Session lifecycle state machine (`CREATED → LIVE → PAUSED → ENDED`, plus `ERROR → RECOVERING`); per-room state (participants, transcript buffer, claim ledger, verdict log, running tallies); bounded backpressure queues (drop-oldest for transcription, drop-newest for verification) that never block mic ingest; **per-stage latency budgets and timeouts**; **parallel evidence retrieval**; a **claim-level embedding cache** (cosine ≥ 0.85 → sub-second re-verdict, which matters because debates repeat claims); and a **metering-aware rate governor** for the hosted ASR service.

### 5.2 Application Design

**Rooms by URL.** A room is materialised on first visit to `/Debate1`. The host enters a display name and grants microphone access; the browser's `MediaRecorder` streams Opus chunks over a WebSocket. A second participant opens **the same URL** from their phone, enters a name, and joins. Because each participant is a separate stream, **speaker attribution is obtained at the transport layer for free** — no diarisation model, saving ~200 ms and a dependency (and distinct from C1 and C4, which must diarise a mixed stream).

**Two modes.** *Structured Debate* enforces turn-taking in the UI. *Open Talk* removes turn management entirely: both participants speak simultaneously, interruptions included, and every check-worthy claim from either speaker must still be extracted and verified. Because the pipeline is speaker-scoped from the outset, Open Talk requires no pipeline branch — it is a stricter test of claim extraction under fragmented, overlapping speech (G3).

**The Facts display.** A dedicated `/Facts` broadcast view, projected for the room, with large type and high contrast. Each fact-check card carries: the **speaker's name** (colour-coded per participant), the claim text, a verdict badge, a confidence bar, clickable evidence links, a one-line justification, a relative timestamp, and a running tally (e.g. `False: 4 · Mixed: 2 · Unverifiable: 1`). The display's purpose is to make misinformation **visible and attributable at the moment of utterance** — the project's core value proposition, and a direct answer to C1's finding that even professional fact-checking covers only a fraction of live claims (30 of 757 in the 2024 debate).

### 5.3 Model and Component Selection

| Component | Choice | Justification |
|---|---|---|
| ASR | Groq `whisper-large-v3-turbo` (default) / `whisper-large-v3` | Free tier; 189–216× RTF; word+segment timestamps; multilingual; A/B-tested on our corpus in M2 |
| Audio transport | WebM/Opus in browser → 16 kHz mono FLAC server-side | Groq downsamples to 16 kHz mono anyway; FLAC is lossless and compact |
| Claim extraction LLM | Local vLLM, Llama-3.1-8B-Instruct | Unlimited, low latency, bilingual; hosted free LLM tiers are too tight (8K TPM) for evidence reasoning |
| Verification LLM | Local vLLM 8B; larger model for hard claims | Quality gate on complex claims without changing the happy path |
| Vector store | Qdrant (Chroma in dev) | Hybrid dense + BM25 |
| Web search | SearXNG (self-hosted), optional Tavily | Free, self-hostable, keeps citations verifiable |
| Reranker | Multilingual cross-encoder (mmarco-mMiniLMv2-L12-H384) | As in C1; removes irrelevant evidence before the LLM sees it |
| Orchestration | Custom async orchestrator; Redis Streams for the bus | Explicit agent contracts; no framework lock-in; Redis also holds session state and the claim cache |

### 5.4 Hosted-ASR Chunking Policy (derived)

The hosted transcription endpoint is a **file upload**, not a stream, and it meters **audio seconds per hour** with a **10-second minimum billable request**. Let *C* be the chunk interval in seconds. Then:

- billed audio-seconds per wall-clock minute = `600 / C` (each request billed at ≥ 10 s);
- the ASH budget permits `7,200 / 60 = 120` billed audio-seconds per minute;
- hence `600 / C ≤ 120` → **C ≥ 5 s**;
- and RPM: `60 / C ≤ 20` → **C ≥ 3 s**.

**The binding constraint is C ≥ 5 s.** ASR therefore contributes ≈ *C* (fill) + ~0.3–0.8 s (inference and network) ≈ **5.5–6 s** to end-to-end latency.

**Adaptive chunking policy.** Emit a chunk when *any* of the following fires:
1. VAD detects ≥ 500 ms of silence **and** elapsed ≥ 5 s — silence costs no request and no billing, and a natural pause is the ideal flush point (lowest latency, best transcript quality, since Whisper prefers complete sentences);
2. elapsed ≥ 10 s of continuous speech — caps chunk size to preserve ASH headroom;
3. the participant stops speaking for the pause threshold.

This yields 5–10 s chunks in practice, holds ASH utilisation near 50–70%, and delivers the *minimum* latency exactly where it matters — immediately after a speaker finishes a sentence. Steady-state capacity is roughly **2–4 hours of continuous two-person debate** per free account before ASH/ASD exhaustion, with 2,000 requests/day as a second cap.

**Consequence for the latency target.** End-to-end latency is realistically **p50 ≈ 7–8 s, p95 ≈ 10 s** — the ASR stage alone contributes 5.8 s in the worst case (5 s chunk fill + 0.8 s inference) and the downstream agents ~4.2 s — not < 3 s. This is a *feature of the metering model*, not an implementation deficiency, and we report it as such. The comparison that matters: deployed live fact-checking systems report roughly **14 s** from claim to on-screen citation, so a 10 s p95 is competitive, and the target remains defensible. A **stretch goal** — local `faster-whisper` for the live path with the hosted service as second-pass corrector — is the only route to < 3 s, and is explicitly out of the critical path.

**Metering-aware failure handling.** A 429 must trigger `retry-after`-honouring backoff and queue demotion, never a crash. A failed chunk must be rendered as `[inaudible]` in the transcript: the display must never imply that nothing was said.

### 5.5 Arabic Support
Arabic is treated as a first-class path, not a translation of the English one: dedicated claim-extraction prompts, Arabic KB sources, RTL end-to-end in the UI, and per-language reporting of WER, claim F1, and verdict macro-F1. Because no Arabic benchmark exists (E1–E3), we construct a small labelled Arabic live-debate claim set — a genuine contribution, and the only honest way to report Arabic quality. Claims that cannot be resolved in Arabic fall back to English authoritative sources via query-time translation, with the fallback recorded in the event metadata.

---

## 6. Evaluation Measures

Evaluation is layered because the system spans transcription, claim detection, retrieval, classification, and real-time delivery, and a single metric would hide which layer fails.

### 6.1 Layer 1 — Transcription
- **WER / CER** per language against a hand-transcribed reference for a purpose-built Arabic+English debate corpus; target **< 12% (en)**, **< 20% (ar)**.
- **Diacritisation / normalisation rate** for Arabic (an accuracy-relevant but rarely reported metric).
- **ASR segment latency**: time from end-of-speech to transcript availability — our dominant latency term, so it must be measured directly, not inferred.

### 6.2 Layer 2 — Claim Detection
- **Precision, Recall, F1** of check-worthy claim detection against the labelled live-debate claim set.
- **Coverage**: fraction of spoken check-worthy claims surfaced (a recall-like property, but at the level of the *utterance*, not the extracted span).
- **Noise rate**: non-claim statements falsely flagged; separately, **over-segmentation** (one claim split into several).

### 6.3 Layer 3 — Evidence Retrieval
- **Recall@k** at document and passage level.
- **Evidence F1** (FEVER-style) against gold evidence spans.
- **Ev2R-style** precision/recall over decomposed atomic facts (A10).
- **Source-hallucination rate**: the fraction of emitted citations that do not resolve, or resolve without supporting the claim. Target **< 5%**; the per-URL validation agent exists to drive this below 3% (B5).
- **Evidence freshness**: fraction of evidence published after the claim — must be near zero, per AVeriTeC's temporal guarantee.

### 6.4 Layer 4 — Verdict Accuracy and Calibration
- **Accuracy, macro-F1, weighted-F1** over {TRUE, FALSE, MIXED, UNVERIFIABLE} on (i) AVeriTeC for text-level verification and (ii) the live labelled debate set for speech-to-verdict.
- **AVeriTeC score** (A9): correct verdict **and** evidence above a quality threshold.
- **Calibration**: expected calibration error and Brier score — a confidence of 0.9 must mean "right ~90% of the time", since the Facts display renders confidence to an audience.
- **Human agreement**: macro-F1 against professional fact-checkers on the subset they verified, as C1 did on 30 claims.
- **Per-language breakdown** for every metric above (G4).

### 6.5 Layer 5 — System Behaviour
- **End-to-end latency p50 / p95 / p99**, speech → verdict on the Facts display; **target p50 ≤ 8 s, p95 ≤ 10 s**, reported per stage.
- **Per-stage latency breakdown** (transcribe, extract, retrieve, rerank, verify, aggregate) to localise regressions.
- **Throughput and concurrency**: claims verified per minute; behaviour under 2, 4, and 8 concurrent speakers.
- **Hosted-ASR consumption**: requests, billed audio-seconds, ASH/ASD utilisation; quota-exhaustion events.
- **Degradation behaviour**: fraction of claims that still receive a verdict (rather than a timeout) when search or the ASR service is degraded.

### 6.6 Composite Metrics (G5)
1. **AVeriTeC-Live** (proposed, headline). A claim counts as *verified* only if **all three** hold: the verdict is correct, the evidence passes the quality threshold, **and** the verdict was delivered within the latency budget. Averaged over all spoken check-worthy claims. This is the metric most faithful to "live fact-checking works" and the one we report as the project's headline number.
2. **Concatenated score.** A normalised weighted sum of the component metrics (verdict macro-F1, evidence quality, Recall@k, coverage) minus a latency penalty — a single comparable number for dashboarding and for comparison against offline baselines.

### 6.7 Baselines (required)
| Baseline | Isolates |
|---|---|
| Single-agent LLM verification (no debate, no ensemble) | The contribution of multi-agent orchestration (G2) |
| Text-only verification (claims injected, no ASR) | The front-end error contribution (G1, G3) |
| English-only pipeline | The Arabic gap and the mitigation's value (G4) |
| Offline (batch, no latency cap) | The cost of the live constraint |
| Keyword / rule baseline | A trivial floor |

### 6.8 Statistical Protocol
Bootstrap confidence intervals (1,000 resamples) on per-claim correctness and on per-trade-style aggregates; paired bootstrap for system-vs-system comparisons on the same claim set; report effect sizes, not only p-values; and disclose all filtering, caching, and tuning decisions made on the evaluation set, since selection on the test set is the most common way a fact-checking result is inflated.

---

## 7. Discussion, Threats to Validity, and Falsification

### 7.1 Threats to Validity
- **Construct validity.** A "verdict" is not truth. Our labels derive from professional fact-checkers, who disagree with each other; AVeriTeC's own annotation is a standard, not an oracle. We therefore report agreement with the standard, and separately with humans, rather than claiming accuracy.
- **Internal validity.** Caching, chunk-size tuning, and prompt iteration all touch the evaluation set. Mitigation: a frozen held-out split, with all tuning on development data only, and a documented tuning log.
- **External validity.** Our corpus is small and self-collected. Results transfer poorly to unscripted parliamentary speech, different microphones, or non-debate genres. We report the corpus composition explicitly and treat the numbers as indicative.
- **Conclusion validity.** Multiple latency and accuracy metrics invite selective reporting. We pre-register the headline metric (AVeriTeC-Live) and the baselines in §6.7 before running final evaluation.
- **Measurement risk.** Groq's published WER figures are not our measurements on our audio; we therefore report our own WER on our own corpus rather than citing theirs.

### 7.2 Falsification Criteria
The design is abandoned or revised if **any** of the following holds:
1. **AVeriTeC-Live does not exceed the single-agent baseline** at comparable latency — meaning multi-agent debate adds nothing in the live setting and should be replaced with a single call.
2. **Verdict macro-F1 < 0.75** on the live labelled set — meaning the pipeline is not accurate enough to display publicly, regardless of latency.
3. **Source-hallucination rate > 5%** — meaning the system would mislead an audience about its own evidence, which is worse than saying "unverifiable".
4. **p95 latency > 14 s** — meaning the result is no faster than deployed commercial live fact-checking and the product framing must change.
5. **Arabic macro-F1 is more than 15 points below English** after the proposed mitigations — meaning bilingual support is not viable at course scope and should be descoped to an extension.
6. **Quota exhaustion in a 30-minute session** — meaning the free-tier hosting model cannot support the intended usage.

### 7.3 Expected Contributions
1. A working live, bilingual, multi-agent debate fact-checker with a public Facts display, and a reproducible runbook.
2. A **hosted-ASR metering analysis** (§5.4) translating a rate-limit schedule into a latency budget and a chunking policy — directly reusable by any project hosting Whisper.
3. A **small labelled Arabic live-debate claim set**, addressing G4's most acute absence.
4. **AVeriTeC-Live**, a composite metric for live fact-checking that jointly scores verdict, evidence, and timeliness.
5. An honest, falsifiable account of what agentic verification costs and buys under a live deadline.

---

## 8. Conclusion

Automated fact-checking has a settled pipeline and an emerging multi-agent answer to LLM unreliability; streaming ASR has a settled family of low-latency techniques; live fact-checking systems have proved the concept on real debates. The three have not been integrated, and the integration is non-trivial because each component's operating constraints tighten the others — most visibly, hosted ASR metering forbids the sub-5-second chunks that would make a 3-second end-to-end target attainable. We have specified a four-agent orchestrator, a multi-room web application with per-participant capture and an attributable public Facts display, a derived chunking policy with its honest latency consequence (p50 ≈ 7–8 s, p95 ≈ 10 s), a six-layer evaluation protocol, and a composite metric that requires correctness, evidence quality, and timeliness simultaneously. The design is stated with explicit criteria that would falsify it.

---

## References

1. Thorne, J., Vlachos, A., Christodoulopoulos, C., & Mittal, A. (2018). *FEVER: a large-scale dataset for fact extraction and verification.* NAACL 2018.
2. Thorne, J., & Vlachos, A. (2018). *The fact extraction and verification (FEVER) shared task.* EMNLP 2018.
3. Wang, Y., Gupta, N., & Ling, Y. (2018). *Automated fact checking: Task formulations, methods and datasets.* COLING 2018.
4. Guo, Y., Schlichtkrull, M., & Vlachos, A. (2022). *A survey on automated fact-checking.* TACL.
5. *Using NLP for fact checking: A survey.* (2021). *Information* 5(3), 42.
6. Panchendrarajan, D., & Zubiaga, E. (2024). *Claim detection for automated fact-checking: A survey on NLP approaches.* Natural Language Processing Journal.
7. Aly, R., et al. (2021). *FEVEROUS: Fact extraction and verification over unstructured and structured information.* NeurIPS Datasets & Benchmarks.
8. Schlichtkrull, M., Guo, Z., & Vlachos, A. (2023). *AVeriTeC: A dataset for real-world claim verification with evidence from the web.* NeurIPS Datasets & Benchmarks.
9. Schlichtkrull, M., Guo, Z., & Vlachos, A. (2024). *The automated verification of textual claims (AVeriTeC) shared task.* CLEF.
10. Lee, S., et al. (2024). *Ev2R: Evaluating evidence retrieval in automated fact-checking.* arXiv:2411.05375.
11. *Debating to verify: A robust and explainable multi-agent LLM framework for fact verification (FC-MAD).* (2026). ScienceDirect.
12. *Towards robust fact-checking: A multi-agent system with specialised agents.* (2025). arXiv:2506.17878.
13. *Debating truth: Debate-driven claim verification with multiple LLM agents (DebateCV).* (2026). ACM.
14. *MAD-Fact: A multi-agent debate framework for long-form factuality.* (2025). arXiv:2510.22967.
15. *InsightSwarm: A multi-agent adversarial framework for automated fact-checking.* (2025). IJRASET.
16. Schlichtkrull, M., et al. (2024). *LiveFC: A system for live fact-checking of audio streams.*
17. *Live-stream fact-check augmentation (LS-FCA): Incremental knowledge graphs and reinforcement learning for real-time debunking.* (2025).
18. Radford, A., et al. (2022). *Robust speech recognition via large-scale weak supervision (Whisper).* ICML 2022.
19. Ma, X., et al. (2023). *Turning Whisper into a real-time transcription system (Whisper-Streaming).*
20. *Whispy: Adapting STT Whisper models to real-time environments.* (2024). arXiv:2405.03484.
21. *SWIM: Tackling real-time ASR at scale with multi-client Whisper.* (2025). arXiv:2601.17097.
22. *Efficient Whisper on streaming speech (Whisper-T).* (2024). arXiv:2412.11272.
23. Groq. (2025). *Speech to Text documentation* and *Rate limits documentation.*
24. *ArFake: A multi-dialect benchmark and baselines for Arabic speech.* (2025). arXiv:2509.22808.
25. *An algorithmic system for Arabic fake news detection.* (2026). Scientific Reports.
26. *Factiverse* (industry product documentation and 2024 US debate coverage), 2024–2026.
27. *Stanzo (ganzo) — open-source live debate fact-checker.* (2024). GitHub.

---

## Appendix A — Agent Contracts (Pydantic-style)

```python
class TranscriptSegment(BaseModel):
    speaker_id: str          # from the WebSocket connection, not a diariser
    text: str
    start: float             # seconds from session start
    end: float
    words: list[Word]        # word-level timestamps from Groq verbose_json
    language: str            # "ar" | "en" | "mixed"
    is_final: bool

class Claim(BaseModel):
    id: str
    text: str                # normalised, self-contained
    original_text: str       # exact transcript span
    speaker_id: str
    timestamp: float
    claim_type: Literal["factual","statistical","causal","comparative","definitional"]
    confidence: float        # 0-1, gates downstream work

class Evidence(BaseModel):
    text: str
    url: str
    title: str
    published_at: str | None
    credibility: float       # 0-1 pre-scored
    supports: bool           # supports vs. contradicts the claim
    url_validated: bool      # set by the per-URL validation agent

class VerificationResult(BaseModel):
    claim_id: str
    verdict: Literal["TRUE","FALSE","MIXED","UNVERIFIABLE","OUTDATED"]
    confidence: float
    evidence: list[Evidence]
    reasoning: str
    latency_ms: int

class FactCheckEvent(BaseModel):     # what /Facts renders
    claim_id: str
    speaker_name: str                # display name shown on the broadcast view
    claim_text: str
    verdict: str
    confidence: float
    evidence: list[Evidence]
    reasoning: str
    spoken_at: float
    delivered_at: float              # end-to-end latency = delivered_at - spoken_at
```

## Appendix B — Latency Budget (p95 targets)

| Stage | p95 budget | Dominant cost |
|---|---|---|
| Audio capture → chunk ready | 5.0 s | Hosted-ASR chunk granularity (metering-derived floor; the only stage we do not control) |
| Chunk POST → transcript | 0.8 s | Groq inference + network |
| Transcript → extracted claims | 1.0 s | Local vLLM, 8B, streaming JSONL |
| Claims → retrieved + reranked evidence | 1.2 s | Parallel hybrid retrieval + cross-encoder |
| Evidence → verdict (Pro/Con + judge + URL validation) | 1.8 s | 2 agent rounds + validation fetch |
| Aggregation → rendered on /Facts | 0.2 s | Local merge + SSE push |
| **Total** | **10.0 s (p95)** | Target p95 ≤ 10 s / p50 ≤ 8 s; stretch goal < 3 s with a local ASR fast path |

**p50 vs p95.** The 5 s chunk-fill term is the only large, variable component. A claim spoken immediately before a natural pause waits ~0 s for the flush; a claim spoken into a continuing sentence waits the full 5 s. Assuming roughly uniform placement, the median fill wait is ~2.5 s, giving **p50 ≈ 7.5 s** and **p95 ≈ 10 s**. Both are measured and reported separately in §6.5 — quoting only the median would understate the tail that the audience actually experiences when a speaker is on a long run.
