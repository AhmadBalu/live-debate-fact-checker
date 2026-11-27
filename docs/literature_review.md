# Literature Review & Problem Definition — Live Debate Fact-Checker using a Multi-Agent Orchestrator

## 1. Project Scope and Problem Definition

### 1.1 Project Statement
This project builds a **Live Debate Fact-Checker**: a system that consumes a live audio/video stream of a debate (e.g., TV debate, parliamentary session, public talk), transcribes it in near real time, detects *check-worthy factual claims* as they are spoken, verifies each claim against trusted evidence sources, and surfaces a verdict (True / False / Mixed / Unverifiable) with supporting citations — all while the speaker is still talking. The system is organized as a **multi-agent orchestrator**: specialized agents (Transcription, Claim Extraction, Verification, Aggregator) coordinate asynchronously over an event stream, each handling one stage of the pipeline.

### 1.2 Problem Definition (Initial)
Given a continuous audio stream *A* broadcast during a debate, produce a stream of fact-check events *E = {e₁, e₂, …, eₙ}*, where each event *eᵢ* consists of:
- **speaker id** (who said it),
- **timestamp** (when),
- **claim text** (the normalized, verifiable statement),
- **verdict** *v ∈ {TRUE, FALSE, MIXED, UNVERIFIABLE}*,
- **confidence score** in [0,1],
- **evidence** (citations with support/contradiction signal),
- **reasoning** (brief justification).

The output must satisfy: **end-to-end latency < 3 seconds** (p95) from speech to verdict; bilingual support (**Arabic + English**); and evidence that is *verifiable* (citable, current, fetched from real sources — never hallucinated).

### 1.3 Why This Problem Matters
Misinformation in live, spoken settings (political debates, talk shows, live streams) reaches audiences before any fact-check exists. Traditional fact-checking is a **post-hoc, human-authored, text-only, batch** process: professional fact-checkers publish reports hours to days after an event. This leaves a timing gap (audience consumes unverified claims live), a modality gap (most automated work assumes text input, not speech), and a coverage gap (claims are verified without structured evidence or citations). A live, speech-native, multi-agent system directly attacks these three gaps.

### 1.4 Scope Boundaries
- **In scope:** live debate/political speech (ar+en), claim extraction, evidence retrieval (web + knowledge base), verification, verdict streaming to UI.
- **Out of scope:** fully automated *all*-domain fact-checking with no human oversight; satirical/opinion content classification; deepfake/synthetic-speech detection (noted as related but excluded).

---

## 2. Collected Published Studies (Surveyed Literature)

The problem spans four research threads. A table summarizing the key studies collected is below; Section 3 maps them onto the gap analysis.

### 2.A Automated Fact-Checking: Tasks, Methods, Full-Pipeline
| # | Study / Dataset | Year | Type | Contribution |
|---|---|---|---|---|
| 1 | Thorne et al., **FEVER** (NAACL) | 2018 | Dataset+task | 185,445 claims vs. Wikipedia; SUPPORTED/REFUTED/NEI; established the pipeline: doc retrieval → sentence/evidence selection → textual entailment (NLI). |
| 2 | FEVER Shared Task baselines | 2018 | Benchmarks | First community scoring; evidence F1 + label accuracy + FEVER score. |
| 3 | Wang et al., *Automated Fact Checking: Task Formulations, Methods and Datasets* (COLING) | 2018 | Survey | Unified the three-stage framework; highlighted *evidence* as the key distinguishing factor. |
| 4 | Guo, Schlichtkrull & Vlachos, *A Survey on Automated Fact-Checking* (TACL) | 2022 | Survey | Comprehensive pipeline review: claim detection, evidence retrieval, verdict prediction, explanations. |
| 5 | MDPI *Using NLP for Fact Checking: A Survey* | 2021 | Survey | End-to-end NLP view; notes generalized claim-verification still needs improvement pre-widespread-use. |
| 6 | Panchendrarajan & Zubiaga, *Claim detection for automated fact-checking* (NLPJ) | 2024 | Survey | Dedicated review of the check-worthy claim detection step. |
| 7 | Schlichtkrull, Guo & Vlachos, **FEVEROUS** (NeurIPS D&B) | 2021 | Dataset | 87,026 claims needing unstructured *and* structured (table) evidence. |
| 8 | Schlichtkrull, Guo & Vlachos, **AVeriTeC** (NeurIPS) | 2023 | Dataset | 4,568 *real-world* claims from 50 fact-checking orgs, with QA-pair evidence + justifications; web evidence, temporal cutoff. |
| 9 | AVeriTeC Shared Task | 2024 | Benchmark | +2,000 real-world claims; AVeriTeC score (verdict **and** evidence quality). |
| 10 | Lee et al., **Ev2R** (arXiv 2411.05375) | 2024 | Eval | Reference + proxy scorers for evidence-retrieval quality (precision/recall over atomic facts). |

### 2.B Multi-Agent LLM Systems for Verification
| # | Study | Year | Type | Contribution |
|---|---|---|---|---|
| 11 | FC-MAD, *Debating to verify* (ScienceDirect) | 2026 | Method | Training-free multi-agent debate: structured critique, context summarization, judge-guided consensus; reduces hallucination vs single-agent. |
| 12 | *Towards Robust Fact-Checking: A Multi-Agent System* (arXiv 2506.17878) | 2025 | Method | MAS that distributes claim parsing, query generation, evidence retrieval, verdict synthesis across specialized agents. |
| 13 | **DebateCV**, *Debate-driven Claim Verification* (ACM) | 2026 | Method | First debate-driven verification w/ multiple LLM agents; targets multifaceted claims. |
| 14 | **MAD-Fact** (arXiv 2510.22967) | 2025 | Method+data | Debate-based multi-agent verification for *long-form* factuality; introduces weighted metrics. |
| 15 | **InsightSwarm** (IJRASET) | 2025 | System | Pro/Con adversarial agents + per-URL FactChecker (reduces source hallucination <3%); HITL; F1 0.81 on FEVER-derived set; ~47 s e2e latency. |

### 2.C Real-Time / Live Fact-Checking Systems
| # | Study / System | Year | Type | Contribution |
|---|---|---|---|---|
| 16 | **LiveFC** (arXiv) | 2024 | System | End-to-end live audio fact-checker; whisper-large-v3 + VAD; claim decomposition into questions; multi-source retrieval (Google/Bing/Wikipedia/You.com/Semantic Scholar + FactiSearch 280K fact-checks); XLM-RoBERTa NLI verification; deployed on 2024 US presidential debate → macro P/R/F1 = 82.59/85.78/83.92 on the 30 claims Politifact verified. |
| 17 | **LS-FCA** (Live-Stream Fact-Check Augmentation) | 2025 | Method+system | Incremental knowledge graph + RL-guided evidence selection; Korean live-stream dataset (32,458 utterances); precision 94.6%, recall 87.3%, **1.4 s/claim** latency; scalable to 64 GPUs. |
| 18 | Factiverse (industry) | 2024–2026 | Product | Verified 757 claims in the 2024 US debate; announcing real-time mode 2026. |
| 19 | Stanzo / ganzo (open source) | 2024 | System | Deepgram nova-3 live + speaker diarization → Gemini 2.0 Flash claim extraction → Perplexity Sonar verdicts; async event-driven. |

### 2.D Streaming Automatic Speech Recognition (the front-end)
| # | Study | Year | Contribution |
|---|---|---|---|
| 20 | Radford et al., **Whisper** | 2022 | Multilingual (97 lang) seq2seq ASR, 680k hrs weak supervision; zero-shot robust. |
| 21 | Ma*, *Whisper-Streaming* (LocalAgreement) | 2023 | Real-time Whisper; adaptive latency; ~3.3 s avg delay (English), WER +2% vs offline. |
| 22 | Whispy (arXiv 2405.03484) | 2024 | Live Whisper w/ Levenshtein agreement; 0.88–1.66 s delay (large-v3); low compute. |
| 23 | SWIM (arXiv 2601.17097) | 2025 | Multi-client real-time Whisper; model-level parallelization; ~2.4 s delay at 5 clients; multilingual (en/it/es). |
| 24 | Whisper-T (arXiv 2412.11272) | 2024 | Edge-optimized streaming Whisper; ≤0.5 s per-word delay; hush words reduce hallucination; beam pruning + CPU/GPU pipelining. |

### 2.E Arabic / Multilingual & Misinformation
| # | Study | Year | Contribution |
|---|---|---|---|
| 25 | ArFake (arXiv 2509.22808) | 2025 | Multi-dialect Arabic synthetic-speech generation/detection; highlights low-resource Arabic gap. |
| 26 | *An algorithmic system for Arabic fake news detection* (Scientific Reports) | 2026 | Shows Arabic remains underexplored; most work is English-only. |
| 27 | ACL/standard fact-checking surveys | 2021–2022 | Note dominance of English datasets; Arabic claim verification datasets scarce. |

---

## 3. Literature Review Paper: Findings and Gaps

### 3.1 Synthesis of Findings
1. **A mature pipeline standard exists.** Automated fact-checking has converged on a three-stage architecture: (i) *claim detection*, (ii) *evidence retrieval*, (iii) *verdict prediction* — articulated repeatedly since FEVER (2018) and formalized in the TACL 2022 survey. Evidence retrieval is repeatedly isolated as the critical, error-prone component (Wang 2018; Ev2R 2024).
2. **The field has shifted from synthetic to real-world claims.** FEVER (Wikipedia-verified synthetic claims) gave way to AVeriTeC (real claims from 50 fact-checking orgs, temporal credibility, QA-pair evidence). Ground truth for this project can build directly on AVeriTeC-style labels, not FEVER-style artificial claims.
3. **Single-agent LLM verification is fragile** (hallucination, poor multi-hop reasoning, inconsistent evidence). The majority 2025–2026 response is **multi-agent debate/consensus** (FC-MAD, DebateCV, MAD-Fact, InsightSwarm) — independent agents critique, retrieve, and argue toward a judge-aggregated verdict, measurably cutting hallucination (InsightSwarm: 15–30% → <3% source hallucination). This directly validates our **multi-agent orchestrator** choice.
4. **Live has been demonstrated but not scaled-and-generalized together.** LiveFC proved a full speech→verdict pipeline is *feasible* in a real debate (≈84 macro-F1 vs professional verifiers) but leaned on heavy fine-tuned models and medium latency. LS-FCA pushed latency to ~1.4 s/claim via structured knowledge graphs + RL evidence selection, but only on Korean text, and both rely on narrow domains. Industry (Factiverse) validates demand and feasibility at scale.
5. **Streaming ASR is solvable but costs quality & coherence.** Whisper is not natively streaming; effective schemes (LocalAgreement, Levenshtein agreement, buffer merging) trade 1–3 s latency for a small WER penalty and risk mid-word cuts unless content-aware segmentation is used. Speaker diarization + overlap awareness is required for debate contexts (LiveFC) and is nontrivial in real time.
6. **The front-end gap and the verification gap are joined.** Most multi-agent verification research assumes a **text claim as input** (batched). Streaming systems (LiveFC, Stanzo) solve the front-end but under-use agentic verification. Almost none combine *live speech → agentic multi-source verification → human-readable citation verdict* with low latency and bilingual coverage.

### 3.2 Identified Research Gaps (G1–G5)
- **G1 — Speech-to-verdict latency.** No published system simultaneously hits <3 s end-to-end while delivering agentic, multi-source, citation-grounded verdicts. LiveFC is speech-native but not low-latency-agentic; LS-FCA is low-latency but text-only and single-modality evidence.
- **G2 — Integrated agentic verification under a latency budget.** Multi-agent debate frameworks (FC-MAD, DebateCV, MAD-Fact) are evaluated offline on text claims; they do not address *streaming time pressure*. The orchestrator must trade debate rounds against the 3 s deadline — a design constraint the literature does not solve.
- **G3 — Speech-native claim extraction, not text-native.** Debate claims arrive as fragmented, pronoun-heavy, errorful ASR transcripts (LiveFC normalizes with Mistral-7b). Streaming claim extraction with multi-turn context (as in Stanzo) is nascent and unevaluated systematically.
- **G4 — Arabic live fact-checking.** The Arabic gap is twofold: (a) deterialized Arabic claim-verification datasets are scarce (Arabic fake-news work is mostly English-inherited), and (b) live Arabic ASR eval is thin. Claim extraction and verification prompts tuned for Arabic (RTL, dialect, source conventions) are effectively unpublished.
- **G5 — Standardized evaluation for live fact-checking.** No consensus metric jointly scores (i) verdict correctness, (ii) evidence quality, (iii) latency, and (iv) claim coverage. AVeriTeC scores verdict+evidence but is offline; WER covers only ASR; macro-F1 alone (LiveFC) ignores latency and coverage. A composite live-fact-check metric is missing.

### 3.3 Positioning Statement
This project occupies the **unfilled intersection** of four research areas that have matured separately but never integrated: *real-time speech transcription* (2.D), *agentic multi-source verification* (2.B), *live fact-checking systems* (2.C), and *claim-verification benchmarks* (2.A). It targets G1–G5: a low-latency, speech-native, agentic, bilingual Arabic+English live fact-checker with a joint evaluation metric.

---

## 4. Restated Problem Definition

**Given** a live stream of audio *A* from a debate (potentially multilingual: Arabic and/or English, multiple speakers), **produce** a time-ordered stream of fact-check events *E* such that each *check-worthy* factual claim is:

1. **detected** from streaming, speaker-attributed, normalized transcript segments (handling dialogue disfluency and ASR error),
2. **verified** against current multi-source evidence (web retrieval + curated knowledge base) by an ensemble of role-specialized agents that reach a **consensus verdict**,
3. **delivered** with a confidence score, supporting/contradicting citations, and a concise reasoning snippet,
4. all within a **hard end-to-end latency target of < 3 s (p95)** from the moment the claim is spoken,
5. in **both Arabic and English**, using models and sources that support each language.

The agentic framework must resolve an explicit conflict: **verification quality improves with more debate/evidence rounds, but live delivery demands fewer.** The orchestrator's job is to maximize verification accuracy subject to the latency budget, backpressure, and graceful degradation (cache hits, confidence-gated skipping of low-value rounds).

---

## 5. Proposed Techniques

### 5.A Pipeline Architecture (Multi-Agent Orchestrator)
Four cooperating agents over an async event bus (e.g., Redis streams / Kafka):

| Stage / Agent | Function | Proposed Technique |
|---|---|---|
| **A1 Transcription** | audio → speaker-attributed transcript chunks | faster-whisper (CTranslate2, large-v3 or distil) with LocalAgreement-style streaming (adapting 2.D #20–24); VAD to cut compute; speaker diarization + overlap awareness (pyannote) |
| **A2 Claim Extraction** | transcript window → check-worthy claims | LLM (Arabic+English) with multi-turn session context (adapting LiveFC normalization + Stanzo); structured JSONL output streamed line-by-line; claim typology (factual/statistical/causal/comparative); confidence gating |
| **A3 Verification** | claim → evidence → verdict | RAG: query decomposition → hybrid retrieval (vector KB + web search + fact-check archive) → cross-encoder rerank → LLM evidence reasoning; ensemble of role-locked agents (Pro/Con) + judge consensus (adapting 2.B #11–15) |
| **A4 Aggregator** | multiple verdicts → final event | trust-weighted consensus, majority voting over evidence, source-credibility weighting, temporal/staleness check (Outdated flag); emits the UI-ready structured event |

**Orchestrator responsibilities:** session lifecycle (create/pause/resume/end), health/restart, backpressure (bounded, drop-oldest for ASR; drop-newest for verification), **latency budgeting** (per-stage timeouts, parallel evidence fetch, cache-first), and metrics collection.

### 5.B Model & Component Choices
- **ASR:** faster-whisper large-v3 (accuracy) with a fast path (distil) for the live edge; content-aware segmentation to avoid mid-word cuts.
- **Claim extraction:** an instruction-tuned LLM (e.g., Llama-3.1-8B / Qwen bilingual) streaming JSON; bilingual prompt templates; Arabic fine-tuning/data where needed to address G4.
- **Retrieval:** hybrid — dense vector store (Qdrant/Chroma) over curated KB (Wikipedia ar/en, gov/statistical sources) + live web search (self-hosted SearXNG / Tavily) + optional fact-check archive (FactiSearch-style index); rerank with a multilingual cross-encoder (mmarco) to cut hallucinated/irrelevant evidence.
- **Verification:** multi-agent debate with a judge → consensus verdict; strict **citation requirement** (every verdict must name a fetched, validated source) + per-URL validation pass (as in InsightSwarm) to suppress source hallucination.
- **Latency control:** parallel retrieval; cache verified claims (embedding-similarity cache for re-hits <1 s); confidence-gated debate depth; streaming partial results to UI as stages complete.
- **Backend/UI:** FastAPI + WebSocket/SSE; React UI (RTL-aware for Arabic); stateful graph orchestration (e.g., LangGraph) with checkpointing for pause/resume/HITL.

### 5.C Addressing Each Gap with a Technique
- **G1 (latency):** per-stage budgets + parallel evidence fetch + cache-first + streaming partials.
- **G2 (agentic under deadline):** configurable debate-depth vs time trade; consensus-gated early termination.
- **G3 (speech-native claims):** multi-turn context extraction + claim normalization (de-diagramming pronouns, repairing ASR errors).
- **G4 (Arabic):** bilingual models, Arabic KB sources, RTL-first reasoning prompts, Arabic evaluation set.
- **G5 (evaluation):** joint composite metric (Section 6).

---

## 6. Evaluation Measures

Because live fact-checking spans ASR, claim detection, information retrieval, and classification — under a latency deadline — we define a **layered evaluation**:

### 6.1 Layer 1 — Front-End: Transcription Quality
- **WER / CER** (word/character error rate) per language; acceptable target < 10% on clean debate speech.
- **Diarization error rate (DER)** for speaker attribution.
- **Streaming latency** of transcript (word-emission delay).

### 6.2 Layer 2 — Claim Detection
- **Precision, Recall, F1** of check-worthy claim detection vs a gold-set of debate claims.
- **Coverage**: proportion of spoken check-worthy claims actually surfaced.
- **Over-segmentation / noise rate**: non-claim statements falsely flagged.

### 6.3 Layer 3 — Evidence Retrieval
- **Recall@k** on document and passage level (standard IR).
- **Evidence F1** (FEVER-style) for alignment of retrieved vs gold evidence.
- **Ev2R score** (precision/recall over atomic facts) for finer evidence quality.
- **Source-hallucination rate**: fraction of citations that do not resolve to real, on-topic content (must approach ~0).

### 6.4 Layer 4 — Verdict Accuracy
- **Accuracy / macro-F1 / weighted-F1** on the verdict labels (TRUE, FALSE, MIXED, UNVERIFIABLE), evaluated on:
  - AVeriTeC (real-world claims, evidence+justification) for text-level verification,
  - AVeriTeC-style labeled subset of live debate claims for speech-to-verdict.
- **AvariTeC score** (verdict correct **and** evidence passes quality threshold).
- **Calibration**: expected calibration error (ECE) / Brier score; confidence should track correctness.
- **Human-agreement**: macro-F1 vs. professional fact-checkers (as LiveFC did on 30/757 claims).

### 6.5 Layer 5 — System / Latency (the speech-native, live dimension)
- **End-to-end latency p50 / p95 / p99** (speech → verdict); target **< 3 s p95**.
- **Stage-level latency breakdown** (ASR, extraction, retrieval, verification, aggregation).
- **Throughput / concurrency**: verdicts per minute; stable under N simultaneous streams.
- **Cache hit rate** and its latency contribution.

### 6.6 Layer 6 — Composite Metrics (G5)
Two proposed composites aggregating the above into a single comparable number:
1. **Concatenated score** (normalized weighted sum of fine-tuned-macro-F1, evidence quality, recall@k, and a latency penalty) — a single headline number for dashboards.
2. **AVeriTeC-Live** (novel): a claim is counted **verified** only if *verdict is correct AND evidence passes quality threshold AND it was delivered within the latency budget*. Averaged across all spoken check-worthy claims → the headline acceptance metric. This is the metric most faithful to "live fact-checking works."

### 6.7 Baselines (required, to prove contribution)
- **Single-agent LLM** (no debate/ensemble) → isolates the benefit of multi-agent orchestration (G2).
- **Text-only verification** vs speech pipeline → isolates front-end error contribution (G1/G3).
- **English-only** vs bilingual → quantifies the Arabic gap and our mitigation (G4).
- **Offline** (batch, no latency budget) vs live → quantifies the cost of the 3 s constraint.
- Random-majority and a rule/keyword baseline.

> **Falsifiability:** the project is judged a success only if the AVeriTeC-Live acceptance rate is measurably above the single-agent and text-only baselines at ≤3 s p95, with verdict macro-F1 ≥ 0.75 on the live labeled set and source-hallucination rate < 5% — otherwise the latency budget or the multi-agent approach must be revised.

---

## References (Selected)
1. Thorne, Vlachos, Christodoulopoulos, Mittal. *FEVER: a Large-scale Dataset for Fact Extraction and VERification*, NAACL 2018.
2. Thorne & Vlachos. *The Fact Extraction and VERification (FEVER) Shared Task*, EMNLP 2018.
3. Wang, Gupta, Ling. *Automated Fact Checking: Task Formulations, Methods and Datasets*, COLING 2018.
4. Guo, Schlichtkrull, Vlachos. *A Survey on Automated Fact-Checking*, TACL 2022.
5. *Using NLP for Fact Checking: A Survey*, MDPI Information 2021.
6. Panchendrarajan & Zubiaga. *Claim detection for automated fact-checking: A survey*, NLP Journal 2024.
7. Aly et al. *FEVEROUS: Fact Extraction and VERification Over Unstructured and Structured information*, NeurIPS D&B 2021.
8. Schlichtkrull, Guo, Vlachos. *AVeriTeC: A Dataset for Real-world Claim Verification with Evidence from the Web*, NeurIPS 2023.
9. Schlichtkrull, Guo, Vlachos. *The Automated Verification of Textual Claims (AVeriTeC) Shared Task*, 2024.
10. Lee et al. *Ev2R: Evaluating Evidence Retrieval in Automated Fact-Checking*, arXiv 2411.05375, 2024.
11. *Debating to verify: A robust and explainable multi-agent LLM framework (FC-MAD)*, ScienceDirect 2026.
12. *Towards Robust Fact-Checking: A Multi-Agent System*, arXiv 2506.17878, 2025.
13. *Debating Truth: Debate-driven Claim Verification (DebateCV)*, ACM 2026.
14. *MAD-Fact: A Multi-Agent Debate Framework for Long-Form Factuality*, arXiv 2510.22967, 2025.
15. *InsightSwarm: A Multi-Agent Adversarial Framework for Automated Fact-Checking*, IJRASET 2025.
16. Schlichtkrull et al. *LiveFC: A System for Live Fact-Checking of Audio Streams*, 2024.
17. *Live-Stream Fact-Check Augmentation (LS-FCA)*, 2025.
18. Radford et al. *Robust Speech Recognition via Large-Scale Weak Supervision (Whisper)*, ICML 2022.
19. Ma et al. *Turning Whisper into Real-Time Transcription System (Whisper-Streaming)*, 2023.
20. *Whispy: Adapting STT Whisper Models to Real-Time Environments*, arXiv 2405.03484, 2024.
21. *SWIM: Tackling Real-Time ASR at Scale*, arXiv 2601.17097, 2025.
22. *Efficient Whisper on Streaming Speech (Whisper-T)*, arXiv 2412.11272, 2024.
23. *ArFake: A Multi-Dialect Benchmark for Arabic Speech*, arXiv 2509.22808, 2025.
24. *An algorithmic system for Arabic fake news detection*, Scientific Reports 2026.