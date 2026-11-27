# Live Debate Fact-Checker — Multi-Agent Orchestrator

## Project Overview
Real-time fact-checking system for live debates using a multi-agent architecture. Processes streaming audio → transcription → claim extraction → verification → verdict delivery.

## Target
- **Latency budget**: < 3s end-to-end (speech → verdict)
- **Languages**: Arabic + English
- **Deployment**: Local/on-prem (GPU available)

## Architecture
```
Audio Stream → Transcription Agent → Claim Extraction Agent → Verification Agent → Verdict Aggregator → UI
                    ↓                        ↓                      ↓                    ↓
              (Whisper/faster-whisper)   (LLM + prompts)    (RAG + search)      (WebSocket)
```

## Agents
1. **Transcription Agent** — Streaming ASR, speaker diarization
2. **Claim Extraction Agent** — Identifies verifiable claims from transcript chunks
3. **Verification Agent** — RAG retrieval + LLM reasoning against knowledge base
4. **Aggregator Agent** — Combines verdicts, handles conflicts, emits final output

## Tech Stack (Proposed)
| Layer | Candidate |
|-------|-----------|
| Orchestrator | LangGraph / custom async |
| LLM | Local (Llama 3.1 8B/70B via vLLM) or API |
| ASR | faster-whisper (streaming) |
| Vector DB | Qdrant / Chroma |
| Search | SearXNG / Tavily / custom |
| Streaming | WebSocket / Server-Sent Events |

## Project Structure
```
NLP_Project/
├── docs/
│   ├── architecture.md
│   ├── agents.md
│   ├── data-sources.md
│   └── evaluation.md
├── src/
│   ├── agents/
│   ├── orchestrator/
│   ├── streaming/
│   └── api/
├── tests/
└── configs/
```

## Milestones
- [ ] M1: Architecture spec + tech decisions
- [ ] M2: Transcription → claim extraction pipeline (offline)
- [ ] M3: Verification agent with RAG
- [ ] M4: End-to-end streaming prototype
- [ ] M5: Arabic support + evaluation harness
- [ ] M6: Demo-ready system

## Next Steps
1. Finalize tech stack (see `docs/tech-stack.md`)
2. Define agent interfaces (see `docs/agents.md`)
3. Set up local dev environment