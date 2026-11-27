# Architecture

## System Overview
```
┌─────────────┐    ┌──────────────────┐    ┌────────────────┐    ┌─────────────────┐    ┌──────────────┐
│ Audio Input │───▶│ Transcription    │───▶│ Claim          │───▶│ Verification   │───▶│ Aggregator &   │
│ (Stream)    │    │ Agent            │    │ Extraction     │    │ Agent          │    │ Output         │
└─────────────┘    └──────────────────┘    └────────────────┘    └─────────────────┘    └──────────────┘
      │                   │                       │                     │                      │
      ▼                   ▼                       ▼                     ▼                      ▼
  WebSocket          faster-whisper           LLM + prompts       RAG + Search           WebSocket/
  /RTMP              (streaming)              (structured out)    (vector + web)         SSE / UI
```

## Component Responsibilities

### Transcription Agent
- **Input**: Raw audio chunks (WebSocket/RTMP)
- **Output**: Timestamped transcript segments with speaker labels
- **Model**: faster-whisper (distil-large-v3 for speed, large-v3 for accuracy)
- **Streaming**: VAD-based chunking, partial results every ~500ms
- **Diarization**: pyannote.audio (optional, adds ~200ms)

### Claim Extraction Agent
- **Input**: Transcript segments (rolling window ~30s)
- **Output**: Structured claims `{text, speaker, timestamp, type, confidence}`
- **Types**: Factual, statistical, causal, definitional, comparative
- **Filtering**: Discards opinions, hedging, rhetorical questions

### Verification Agent
- **Input**: Claims from extraction agent
- **Process**: 
  1. Vector search (local knowledge base)
  2. Web search (SearXNG/Tavily) for recent data
  3. LLM reasoning with citations
- **Output**: `{claim_id, verdict, confidence, evidence[], reasoning}`

### Aggregator Agent
- **Input**: Multiple verdicts per claim (if multi-source)
- **Logic**: Conflict resolution, confidence weighting, temporal consistency
- **Output**: Final verdict stream to UI

## Data Flow
- **Async**: All agents run as independent processes communicating via message queues (Redis/RabbitMQ) or in-process async
- **Backpressure**: Bounded queues, drop-oldest for transcription, drop-newest for verification
- **State**: Per-debate session state in Redis (transcript buffer, claim history, verdict log)

## Latency Budget (Target: <3s)
| Stage | Target | Notes |
|-------|--------|-------|
| Audio → Transcript | 800ms | faster-whisper streaming |
| Transcript → Claims | 400ms | LLM call (batched) |
| Claim → Verification | 1200ms | RAG + web search parallel |
| Aggregation → UI | 100ms | Local merge |
| **Total** | **~2.5s** | With headroom |