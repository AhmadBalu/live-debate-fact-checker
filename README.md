# Live Debate Fact-Checker — Multi-Agent Orchestrator

## Run the verification experiment

Phase 2 evaluates the pretrained `openai/gpt-oss-20b` verifier on AVeriTeC claims. From the repository root, show one saved prediction and then score the saved runs against the human labels:

```sh
python3 phase2/src/demo.py
python3 -m pip install numpy
python3 phase2/src/evaluate.py
```

The example shows the claim, its annotated evidence, the model verdict and the human verdict. Use `--id dev-0001` to inspect another example. For API inference, set `OPENROUTER_API_KEY` in your environment and run `python3 phase2/src/demo.py --live`. The client identifies cached responses. Keep the key private.

The single verifier scored 70.6% accuracy with human-selected evidence and 49.6% on the 496 parseable claim-only responses. These results measure text verification. [Experiment code](phase2/src/conditions.py) · [Recorded metrics](phase2/out/metrics.json) · [Playable debate UI](https://github.com/AhmadBalu/live-debate-factchecker-app)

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