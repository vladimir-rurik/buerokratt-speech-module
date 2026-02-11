# Bürokratt Voice Communication Module

## Overview

This module provides voice capabilities for Bürokratt, including:

- **Speech-to-Text (STT)**: Real-time audio transcription using OpenAI Whisper
- **Text-to-Speech (TTS)**: High-quality speech synthesis using Coqui TTS and Piper
- **Multi-Language Support**: Estonian, English, Russian, German, Finnish, Latvian, Lithuanian
- **Streaming Mode**: Low-latency real-time transcription and synthesis
- **Security & Privacy**: GDPR-compliant data processing with immediate deletion
- **Scalability**: Kubernetes-ready with horizontal autoscaling

## Key Features

### STT (Speech-to-Text)
- **Technology**: OpenAI Whisper (state-of-the-art accuracy)
- **Model Sizes**: Tiny, Base, Small, Medium, Large (adaptive selection)
- **Streaming**: Real-time transcription with Server-Sent Events (SSE)
- **Voice Activity Detection (VAD)**: WebRTC VAD for speech segmentation
- **Auto-Language Detection**: Identifies language from audio automatically
- **Confidence Scoring**: Per-segment confidence metrics

### TTS (Text-to-Speech)
- **Engines**: Coqui TTS (high quality) + Piper (fast, lightweight)
- **Voices**: Multiple voices per language (male/female)
- **Speed & Pitch Control**: Adjustable speech parameters
- **Result Caching**: Redis-based caching for improved performance
- **Audio Formats**: WAV, Opus, MP3 output

### Security & Privacy
- **No Audio Storage**: Immediate deletion after processing
- **Data Anonymization**: Integration with Bürokratt's Data-Anonymizer module
- **Encryption**: TLS 1.3 for network, AES-256-GCM for data at rest
- **Session Isolation**: Ephemeral session keys (rotated per session)
- **Audit Logging**: Compliance logging without sensitive data

### Performance
- **Latency**: < 500ms end-to-end (STT + TTS combined)
- **STT Latency**: < 200ms (first token), < 100ms (streaming)
- **TTS Latency**: < 300ms (first audio), < 100ms per chunk (streaming)
- **Throughput**: 10 concurrent requests per STT instance, 20 per TTS instance
- **Scalability**: Horizontal scaling with Kubernetes HPA

##  Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Client Browser                          │
│              Chat Widget (React + Web Audio API)                │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTPS/WSS
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Ruuter (API Gateway)                         │
│              Voice Routes (YAML Configuration)                  │
└───────────────────┬─────────────────────────────────────────────┘
                    │
        ┌───────────┴───────────┐
        ▼                       ▼
┌──────────────────┐    ┌──────────────────┐
│   STT Service    │    │   TTS Service    │
│   (Whisper)      │    │   (Coqui/Piper)  │
└──────────────────┘    └──────────────────┘
        │                       │
        └───────────┬───────────┘
                    ▼
        ┌───────────────────────┐
        │  Redis Cache          │
        │  + Data Anonymizer    │
        └───────────────────────┘
```

## Installation

### Prerequisites

- Docker & Docker Compose
- Kubernetes (optional, for production)
- Python 3.11+
- Node.js 18+ (for Widget)
- 16GB+ RAM (for local development)
- GPU (optional, for faster inference)

### Quick Start (Docker Compose)

1. **Clone and navigate to the module:**
```bash
cd Speech-Module
```

2. **Start services:**
```bash
docker-compose up -d
```

3. **Verify services:**
```bash
# Check STT service
curl http://localhost:8000/health

# Check TTS service
curl http://localhost:8001/health

# Check available voices
curl http://localhost:8001/voice/voices
```

4. **View monitoring:**
- Grafana: http://localhost:3000 (admin/admin)
- Prometheus: http://localhost:9090

### Kubernetes Deployment

1. **Create namespace and deploy:**
```bash
kubectl apply -f k8s/deployment.yml
```

2. **Check status:**
```bash
kubectl get pods -n voice-module
kubectl get services -n voice-module
```

3. **Check logs:**
```bash
kubectl logs -f deployment/stt-service -n voice-module
kubectl logs -f deployment/tts-service -n voice-module
```

## Configuration

### STT Service Environment Variables

```bash
# Model
MODEL_SIZE=medium              # tiny, base, small, medium, large
DEVICE=cpu                    # cpu or cuda

# Audio Processing
SAMPLE_RATE=16000
MAX_DURATION_SECONDS=30

# Languages
DEFAULT_LANGUAGE=et
SUPPORTED_LANGUAGES=et,en,ru,de,fi,lv,lt

# Cache
REDIS_URL=redis://redis:6379/0
CACHE_ENABLED=true

# Security
ENABLE_AUDIT_LOGGING=true
AUDIO_RETENTION_SECONDS=0    # Immediate deletion
```

### TTS Service Environment Variables

```bash
# Engine
TTS_ENGINE=coqui             # coqui or piper
DEVICE=cpu

# Voice
DEFAULT_VOICE=estonian-male
SUPPORTED_VOICES=estonian-male,estonian-female,english-male,english-female

# Cache
REDIS_URL=redis://redis:6379/1
CACHE_ENABLED=true
CACHE_TTL_SECONDS=86400      # 24 hours

# Processing
MAX_TEXT_LENGTH=5000
DEFAULT_SPEED=1.0
DEFAULT_PITCH=1.0
```

## API Documentation

### STT Endpoints

#### Transcribe Audio
```http
POST /voice/transcribe
Content-Type: audio/wav
X-Session-ID: <session-id>
X-Language: et
X-Model-Size: medium

<audio-data>
```

**Response:**
```json
{
  "text": "Transcribed text here",
  "language": "et",
  "confidence": 0.95,
  "duration_ms": 2340,
  "segments": [
    {
      "start": 0.0,
      "end": 1.5,
      "text": "First segment",
      "confidence": 0.98
    }
  ]
}
```

### TTS Endpoints

#### Synthesize Speech
```http
POST /voice/synthesize
Content-Type: application/json
X-Session-ID: <session-id>
X-Language: et
X-Voice: estonian-male

{
  "text": "Text to synthesize",
  "speed": 1.0,
  "pitch": 1.0,
  "output_format": "wav"
}
```

**Response:**
```
<audio-data>
```

Headers:
```
X-Audio-Duration: 5432
X-Cache: MISS
```

#### List Voices
```http
GET /voice/voices?language=et
```

**Response:**
```json
{
  "voices": [
    {
      "id": "estonian-male",
      "name": "Estonian Male",
      "language": "et",
      "gender": "male",
      "quality": "high",
      "sample_rate": 22050
    }
  ]
}
```

##  Widget Integration

### Installation

1. **Copy files to Chat Widget:**
```bash
cp -r Widget/* /path/to/Chat-Widget/src/
```

2. **Import and use in Chat Widget:**
```tsx
import { VoiceControl } from './components/VoiceControl';

function ChatWidget() {
  return (
    <div className="chat-widget">
      {/* Chat UI components */}

      <VoiceControl
        ruuterApiUrl={window._env_.RUUTER_API_URL}
        language="et"
        voice="estonian-male"
        enableSTT={true}
        enableTTS={true}
        onTranscription={(text) => {
          // Handle transcription
          console.log('Transcribed:', text);
        }}
        onError={(error) => {
          // Handle errors
          console.error('Voice error:', error);
        }}
      />
    </div>
  );
}
```

3. **Include styles:**
```tsx
import './styles/voice.css';
```

### Widget Configuration

```javascript
window._env_ = {
  // ... existing config
  ENABLE_VOICE: true,
  VOICE_LANGUAGE: 'et',
  VOICE_INPUT_ENABLED: true,
  VOICE_OUTPUT_ENABLED: true,
};
```

## Security & Compliance

### GDPR Compliance

- **Data Minimization**: Only speech segments processed, no storage
- **Right to Erasure**: Immediate audio deletion after processing
- **Data Portability**: Export transcriptions on request
- **Consent Management**: Opt-in voice features
- **Privacy by Design**: No audio storage, session IDs only

### Security Measures

- **Encryption**: TLS 1.3 (network), AES-256-GCM (data at rest)
- **Input Validation**: File size limits, format validation, duration checks
- **Rate Limiting**: 600 requests/minute per session
- **Audit Logging**: All requests logged without sensitive content
- **Data Anonymization**: PII removal via Data-Anonymizer integration

### Data Flow Security

```
Client Audio
    ↓ [TLS 1.3]
Ruuter (Session ID, no user data)
    ↓ [Internal network]
STT/TTS Services (Ephemeral processing)
    ↓ [Immediate deletion]
No audio storage
```

## Monitoring & Observability

### Metrics

- Request latency (p50, p95, p99)
- Audio processing time
- Queue depth
- Error rates
- Cache hit/miss ratio
- Active sessions

### Grafana Dashboards

Pre-configured dashboards for:
- Service health
- Performance metrics
- Resource usage
- Error tracking

### Logging

```json
{
  "timestamp": "2024-02-09T12:34:56Z",
  "level": "INFO",
  "session_id": "uuid",
  "request_id": "uuid",
  "endpoint": "/voice/transcribe",
  "duration_ms": 234,
  "language": "et",
  "audio_length_ms": 5000,
  "text_length": 123,
  "confidence": 0.95
}
```

**Important**: No audio data or transcriptions logged (unless opt-in).

## Testing

### STT Testing

```bash
# Test transcription
curl -X POST http://localhost:8000/voice/transcribe \
  -H "Content-Type: audio/wav" \
  -H "X-Language: et" \
  --data-binary @test_audio.wav
```

### TTS Testing

```bash
# Test synthesis
curl -X POST http://localhost:8001/voice/synthesize \
  -H "Content-Type: application/json" \
  -H "X-Voice: estonian-male" \
  -d '{"text":"Tere, kuidas saan aidata?","speed":1.0,"pitch":1.0}' \
  --output output.wav
```

### Load Testing

```bash
# Using k6
k6 run --vus 10 --duration 30s tests/load/stt-load-test.js
k6 run --vus 10 --duration 30s tests/load/tts-load-test.js
```

## Performance Optimization

### STT Optimization

1. **Model Selection**:
   - Tiny model: < 100ms latency (quick response)
   - Medium model: Best accuracy/latency tradeoff

2. **Streaming**: Real-time results with partial updates

3. **Caching**: Common phrases cached in Redis

### TTS Optimization

1. **Result Caching**: 24-hour TTL for common responses

2. **Audio Streaming**: Start playback before synthesis complete

3. **Engine Selection**:
   - Piper: Fast synthesis (< 100ms)
   - Coqui: High quality (< 300ms)

## Multi-Language Support

### Auto Language Detection

```yaml
# Automatic detection from audio
STT:
  - Detects language if not specified
  - Confidence threshold: 0.7
  - Fallback to user preference

TTS:
  - Uses user's selected language
  - Automatic voice selection by language
```

##  Troubleshooting

### Common Issues

**STT Service High Latency:**
```bash
# Check model size (smaller = faster)
export MODEL_SIZE=tiny

# Enable GPU acceleration
export DEVICE=cuda
```

**TTS Service Cache Misses:**
```bash
# Check Redis connection
redis-cli -h redis ping

# Clear cache
curl -X DELETE http://localhost:8001/voice/cache
```

**Widget Permission Denied:**
```bash
# Check browser permissions
navigator.permissions.query({name: 'microphone'})

# Ensure HTTPS (required for microphone access)
```

### Debug Mode

```bash
# Enable debug logging
export LOG_LEVEL=DEBUG
export DEBUG=true

# Restart services
docker-compose restart
```

## Documentation

- [Architecture Design](ARCHITECTURE.md) - Detailed technical architecture
- [Quickstart](QUICKSTART.md) - Complete quick start reference


