# Voice Communication Module - Architecture Design

## Executive Summary

This document outlines the architecture for Text-to-Speech (TTS) and Speech-to-Text (STT) capabilities in Bürokratt, enabling voice-based interactions while maintaining strict security standards, low latency, and multi-language support.

---

## 1. Technology Selection

### STT (Speech-to-Text) - OpenAI Whisper

**Justification:**
- **Accuracy**: State-of-the-art accuracy across multiple languages and domains
- **Multilingual**: Native support for 99 languages including Estonian
- **Streaming Mode**: Supports real-time transcription with low latency
- **Open Source**: Can be deployed on-premise for data security
- **Robustness**: Handles background noise, accents, and overlapping speech
- **Model Sizes**: Multiple sizes (tiny/base/small/medium/large) for different latency/accuracy tradeoffs

**Alternatives Considered:**
- **Vosk**: Good for offline use but lower accuracy, no streaming support
- **Google Cloud Speech**: High accuracy but cloud-only (security concerns)
- **AssemblyAI**: Excellent streaming but requires external API (GDPR concerns)

### TTS (Text-to-Speech) - Coqui TTS + Piper

**Justification:**
- **Coqui TTS**:
  - Open-source, highly natural voices
  - Supports multiple languages including Estonian
  - Custom voice cloning capabilities
  - Low-latency inference

- **Piper** (as backup/fast TTS):
  - Extremely fast (sub-100ms latency)
  - Small footprint (<100MB)
  - Supports 20+ languages
  - Neural network quality with minimal resources

**Alternatives Considered:**
- **Amazon Polly**: High quality but cloud-only
- **Mozilla TTS**: Good but slower inference
- **WaveNet**: Excellent quality but proprietary

### Audio Processing - Web Audio API & WebRTC

**Client-side:**
- Native browser support, no plugins required
- Real-time audio capture and playback
- Echo cancellation and noise suppression built-in
- Low-latency streaming capabilities

**Server-side:**
- FastAPI for async audio processing
- WebRTC VAD (Voice Activity Detection) for speech segmentation
- Opus codec for efficient audio compression

---

## 2. System Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Client Browser                          │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │           Chat Widget (React + Web Audio API)             │  │
│  │  ┌────────────────┐              ┌─────────────────┐      │  │
│  │  │  Audio Capture │              │  Audio Playback │      │  │
│  │  │ (MediaRecorder)│              │   (AudioContext)│      │  │
│  │  └────────────────┘              └─────────────────┘      │  │
│  │           │                                 │             │  │
│  │           └────────────┬────────────────────┘             │  │
│  │                        ▼                                  │  │
│  │              ┌─────────────────┐                          │  │
│  │              │  Voice Manager  │                          │  │
│  │              │  (State Machine)│                          │  │
│  │              └─────────────────┘                          │  │
│  └───────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTPS/WSS
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                         Ruuter (API Gateway)                    │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  Voice Routes (YAML configuration)                         │ │
│  │  - /voice/transcribe (STT)                                 │ │
│  │  - /voice/synthesize (TTS)                                 │ │
│  │  - /voice/stream/start                                     │ │
│  │  - /voice/stream/stop                                      │ │
│  └────────────────────────────────────────────────────────────┘ │
└───────────────────┬─────────────────────────────────────────────┘
                    │
        ┌───────────┴───────────┐
        ▼                       ▼
┌──────────────────┐    ┌──────────────────┐
│   STT Service    │    │   TTS Service    │
│   (Whisper)      │    │   (Coqui/Piper)  │
│  ┌─────────────┐ │    │  ┌─────────────┐ │
│  │  Whisper    │ │    │  │   Coqui     │ │
│  │  Inference  │ │    │  │   Engine    │ │
│  │  Server     │ │    │  │             │ │
│  └─────────────┘ │    │  └─────────────┘ │
│  ┌─────────────┐ │    │  ┌─────────────┐ │
│  │    VAD      │ │    │  │  Voice Cache│ │
│  │   (Webrtc)  │ │    │  │   (Redis)   │ │
│  └─────────────┘ │    │  └─────────────┘ │
└──────────────────┘    └──────────────────┘
        │                       │
        └───────────┬───────────┘
                    ▼
        ┌───────────────────────┐
        │  Security & Privacy   │
        │  ┌─────────────────┐  │
        │  │  Data Anonymizer│  │
        │  │  Integration    │  │
        │  └─────────────────┘  │
        │  ┌─────────────────┐  │
        │  │  Audit Logging  │  │
        │  └─────────────────┘  │
        └───────────────────────┘
```

### Component Details

#### 2.1 Client-Side (Chat Widget)

**Components:**
1. **AudioCaptureManager**
   - Manages MediaRecorder API
   - Handles microphone permissions
   - Real-time audio chunking (100ms windows)
   - Opus encoding for bandwidth efficiency
   - Voice Activity Detection (client-side VAD)

2. **AudioPlaybackManager**
   - Web Audio API for playback
   - Buffer queue management
   - Gapless playback for streaming
   - Volume control and muting

3. **VoiceStateManager**
   - Manages conversation state (idle, listening, processing, speaking)
   - Handles turn-taking logic
   - Visual feedback to users

4. **SecurityManager**
   - Audio data encryption before transmission
   - Session key management
   - Automatic data purging after use

#### 2.2 API Gateway (Ruuter)

**STT Routes:**
```yaml
# DSL/Ruuter/POST/voice/transcribe.yml
method: POST
path: /voice/transcribe
description: Transcribe audio chunk to text
steps:
  - http-post:
      url: http://stt-service:8000/transcribe
      headers:
        Content-Type: audio/opus
        X-Session-ID: ${request.headers.X-Session-ID}
        X-Language: ${request.headers.X-Language}
      body: ${request.body}
      response:
        transcribe_response: ${response.body}
  - return:
      body: ${transcribe_response}
```

**TTS Routes:**
```yaml
# DSL/Ruuter/POST/voice/synthesize.yml
method: POST
path: /voice/synthesize
description: Synthesize text to speech audio
steps:
  - script: |
      // Sanitize text to remove PII before synthesis
      const sanitized = anonymizeText(request.body.text);
    save_to: sanitized_text
  - http-post:
      url: http://tts-service:8001/synthesize
      headers:
        Content-Type: application/json
        X-Session-ID: ${request.headers.X-Session-ID}
        X-Language: ${request.headers.X-Language}
        X-Voice: ${request.headers.X-Voice}
      body:
        text: ${sanitized_text}
        speed: 1.0
        pitch: 1.0
      response:
        audio_response: ${response.body}
  - return:
      headers:
        Content-Type: audio/wav
      body: ${audio_response.audio}
```

#### 2.3 STT Service (FastAPI + Whisper)

**Architecture:**
```python
# Main application structure
stt-service/
├── app/
│   ├── main.py              # FastAPI application
│   ├── routers/
│   │   ├── transcribe.py    # Transcription endpoints
│   │   ├── stream.py        # Streaming endpoints
│   │   └── health.py        # Health checks
│   ├── services/
│   │   ├── whisper.py       # Whisper model wrapper
│   │   ├── vad.py           # Voice Activity Detection
│   │   └── audio_processor.py
│   ├── models/
│   │   └── models.py        # Pydantic models
│   └── utils/
│       ├── security.py      # Security utilities
│       └── config.py        # Configuration
├── models/                  # Model storage
├── Dockerfile
└── requirements.txt
```

**Key Features:**
- Asynchronous audio processing
- Model caching in memory
- Request queuing with prioritization
- Auto-scaling support (horizontal pod autoscaler)
- Graceful shutdown with request draining

#### 2.4 TTS Service (FastAPI + Coqui/Piper)

**Architecture:**
```python
tts-service/
├── app/
│   ├── main.py
│   ├── routers/
│   │   ├── synthesize.py
│   │   └── voices.py
│   ├── services/
│   │   ├── coqui_engine.py
│   │   ├── piper_engine.py
│   │   └── voice_manager.py
│   └── cache/
│       └── redis_cache.py   # Audio result caching
├── voices/                  # Voice models
├── Dockerfile
└── requirements.txt
```

---

## 3. Security & Privacy

### 3.1 Data Protection Strategy

**Privacy by Design Principles:**

1. **Edge Processing (Client-Side)**
   - VAD runs client-side to reduce server load
   - Audio normalization and noise reduction client-side
   - Optional on-device STT for sensitive queries

2. **Data Minimization**
   - Only audio segments containing speech transmitted
   - Automatic silence removal
   - Maximum audio duration limits (30s per chunk)

3. **Anonymization Integration**
   - Integration with existing Data-Anonymizer module
   - PII redaction from transcriptions before storage
   - Session IDs instead of user IDs for voice data

4. **Encryption**
   - TLS 1.3 for all network traffic
   - AES-256-GCM for audio data at rest
   - Ephemeral session keys (rotated per session)

5. **Data Retention**
   - No audio storage beyond session duration
   - Immediate deletion after transcription/synthesis
   - Optional opt-in for model improvement

### 3.2 Security Architecture

```mermaid
graph TB
    A[Client Browser] -->|Encrypted Audio| B[Ruuter]
    B -->|Sanitized Request| C[STT/TTS Services]
    C -->|Temporary Processing| D[In-Memory Buffer]
    D -->|Transcription| E[Data Anonymizer]
    E -->|Anonymized Text| F[Chat Response]
    C -->|Immediate Delete| G[No Storage]

    style A fill:#e1f5e1
    style B fill:#ffe1e1
    style C fill:#e1e1ff
    style G fill:#ffcccc
```

**Security Measures:**

1. **Input Validation**
   - File size limits (max 10MB per audio chunk)
   - Duration limits (max 30s per chunk)
   - Format validation (only Opus/WAV/PCM accepted)
   - Rate limiting (10 requests per second per session)

2. **Audit Logging**
   - All voice requests logged without audio content
   - Session metadata for compliance
   - Failed authentication attempts
   - Data access logs

3. **Compliance**
   - GDPR compliant (data processing agreements)
   - ISO 27001 security standards
   - Regular security audits
   - Privacy by design certification

---

## 4. API Design

### 4.1 REST API Endpoints

#### STT Endpoints

**POST /voice/transcribe**
Transcribe audio file to text

```yaml
Request:
  Headers:
    Content-Type: audio/opus | audio/wav | audio/pcm
    X-Session-ID: string (UUID)
    X-Language: string (et, en, ru, de, etc.)
    X-Model-Size: string (tiny, base, small, medium, large) [optional]
  Body: binary audio data

Response:
  Status: 200 OK
  Headers:
    Content-Type: application/json
  Body:
    {
      "text": "Transcribed text here",
      "confidence": 0.95,
      "language": "et",
      "duration_ms": 1234,
      "segments": [
        {
          "start": 0.0,
          "end": 1.5,
          "text": "First segment",
          "confidence": 0.98
        }
      ]
    }

Status: 400 Bad Request
Body:
  {
    "error": "Invalid audio format",
    "code": "INVALID_FORMAT"
  }

Status: 429 Too Many Requests
Body:
  {
    "error": "Rate limit exceeded",
    "code": "RATE_LIMIT",
    "retry_after": 60
  }
```

**POST /voice/transcribe/stream**
Real-time streaming transcription

```yaml
Request:
  Headers:
    Content-Type: audio/opus
    X-Session-ID: string
    X-Language: string
  Body: Streaming audio chunks (100ms each)

Response:
  Status: 200 OK
  Headers:
    Content-Type: text/event-stream
  Body: Server-Sent Events
    data: {"text": "Partial", "is_final": false}
    data: {"text": "Partial result", "is_final": false}
    data: {"text": "Partial result final", "is_final": true}
```

**POST /voice/transcribe/cleanup**
Cleanup session data

```yaml
Request:
  Headers:
    X-Session-ID: string
Response:
  Status: 204 No Content
```

#### TTS Endpoints

**POST /voice/synthesize**
Synthesize text to speech

```yaml
Request:
  Headers:
    Content-Type: application/json
    X-Session-ID: string
    X-Language: string
    X-Voice: string (e.g., "estonian-male", "english-female") [optional]
  Body:
    {
      "text": "Text to synthesize",
      "speed": 1.0,  // 0.5 to 2.0
      "pitch": 1.0,  // 0.5 to 2.0
      "output_format": "wav" | "opus" | "mp3"
    }

Response:
  Status: 200 OK
  Headers:
    Content-Type: audio/wav
    X-Audio-Duration: 1234 (ms)
  Body: binary audio data

Status: 400 Bad Request
Body:
  {
    "error": "Text too long (max 5000 characters)",
    "code": "TEXT_TOO_LONG"
  }
```

**GET /voice/voices**
List available voices

```yaml
Request:
  Query Parameters:
    language: string [optional]

Response:
  Status: 200 OK
  Body:
    {
      "voices": [
        {
          "id": "estonian-male",
          "name": "Estonian Male",
          "language": "et",
          "gender": "male",
          "quality": "high",
          "sample_rate": 22050
        },
        {
          "id": "estonian-female",
          "name": "Estonian Female",
          "language": "et",
          "gender": "female",
          "quality": "high",
          "sample_rate": 22050
        }
      ]
    }
```

### 4.2 WebSocket API (Low-Latency Alternative)

**Connection:**
```
wss://buerokratt.ee/voice/ws?session_id={uuid}&language=et
```

**Protocol:**

Client → Server (Audio data):
```json
{
  "type": "audio_chunk",
  "data": "base64_encoded_audio",
  "sequence": 1,
  "timestamp": 1234567890
}
```

Server → Client (Transcription):
```json
{
  "type": "transcription",
  "text": "Transcribed text",
  "is_final": true,
  "confidence": 0.95
}
```

Client → Server (Stop recording):
```json
{
  "type": "stop_recording"
}
```

---

## 5. Data Flow

### 5.1 Voice Input Flow (STT)

```
1. User clicks microphone button
   ↓
2. Widget requests microphone permission
   ↓
3. AudioCaptureManager starts MediaRecorder
   ↓
4. Real-time audio capture (100ms chunks)
   ↓
5. Client-side VAD filters silence
   ↓
6. Audio chunks encoded to Opus
   ↓
7. Encrypted transmission to Ruuter
   ↓
8. Ruuter validates and forwards to STT service
   ↓
9. Whisper processes audio (streaming mode)
   ↓
10. Partial results returned via SSE
   ↓
11. Final transcription returned
   ↓
12. Text displayed in chat input
   ↓
13. Audio data immediately purged from memory
```

### 5.2 Voice Output Flow (TTS)

```
1. Bot generates text response
   ↓
2. Text passed through Data-Anonymizer (PII removal)
   ↓
3. Ruuter sends synthesis request to TTS service
   ↓
4. TTS checks Redis cache for existing audio
   ↓
5a. Cache hit: Return cached audio
5b. Cache miss: Synthesize new audio
   ↓
6. Audio returned to Widget
   ↓
7. AudioPlaybackManager queues for playback
   ↓
8. Audio played through Web Audio API
   ↓
9. Visual feedback during playback (waveform/vu meter)
```

### 5.3 Full Voice Conversation Flow

```
User press mic → Widget listens → STT processing → Text sent to chat
                                                            ↓
Bot response ← Text returned ← TTS synthesis ← Text received
     ↓
Widget speaks → Audio playback → Visual feedback
```

---

## 6. Performance Optimization

### 6.1 Latency Targets

- **End-to-End Latency**: < 500ms (STT + TTS combined)
- **STT Latency**: < 200ms (first token), < 100ms (streaming updates)
- **TTS Latency**: < 300ms (first audio), < 100ms per chunk (streaming)

### 6.2 Optimization Strategies

**STT Optimization:**
1. **Model Selection**
   - Tiny model for initial quick response (< 100ms)
   - Medium model for final accurate result
   - Adaptive model switching based on complexity

2. **Streaming Architecture**
   - Process audio chunks in parallel
   - Overlap audio capture with transcription
   - Speculative decoding (predict next tokens)

3. **Caching**
   - Common phrases cache
   - User-specific phrase cache
   - Session-based context caching

**TTS Optimization:**
1. **Result Caching**
   - Redis cache with TTL (24 hours)
   - Pre-synthesize common responses
   - Cache key: hash(text + voice + speed + pitch)

2. **Audio Streaming**
   - Stream synthesis results as they're generated
   - Start playback before synthesis complete
   - Pipeline: synthesis → streaming → playback

3. **Model Optimization**
   - Use Piper for short responses (< 50 words)
   - Use Coqui for longer responses
   - Quantized models for faster inference

### 6.3 Scalability

**Horizontal Scaling:**
- Stateless services (STT/TTS)
- Kubernetes HPA based on CPU/memory
- Queue-based load distribution (Redis/RabbitMQ)
- Graceful scale-down with request draining

**Resource Requirements:**

STT Service (per instance):
- CPU: 4 cores (medium model)
- RAM: 8 GB (model loading + processing)
- GPU: Optional (NVIDIA T4 for acceleration)
- Max concurrent: 10 requests

TTS Service (per instance):
- CPU: 2 cores
- RAM: 4 GB
- GPU: Optional
- Max concurrent: 20 requests

**Autoscaling Policy:**
- Scale up when CPU > 70% for 2 minutes
- Scale down when CPU < 30% for 5 minutes
- Min replicas: 2
- Max replicas: 10

---

## 7. Multi-Language Support

### 7.1 Supported Languages

**Priority Languages (High Quality):**
- Estonian (et) - Native support, custom models
- English (en) - Whisper large-v3
- Russian (ru) - Whisper large-v3

**Secondary Languages (Standard Quality):**
- German (de)
- Finnish (fi)
- Latvian (lv)
- Lithuanian (lt)

### 7.2 Language Detection

**Automatic Detection:**
```yaml
# STT service auto-detects language if not specified
Strategy:
  1. Check X-Language header
  2. If missing, detect from audio (Whisper built-in)
  3. Fallback to user's preferred language
  4. Final fallback: Estonian

Confidence threshold: 0.7
Retries: 1 (with explicit language hint)
```

### 7.3 Language-Specific Optimizations

**Estonian:**
- Custom Whisper model fine-tuned on Estonian corpus
- Specialized tokenizers for Estonian morphology
- Custom pronunciation dictionary for TTS
- Faster-than-real-time synthesis (0.7x real-time)

**English:**
- Standard Whisper large-v3 model
- Multiple accent options (US, UK, etc.)
- Emotional prosody options

### 7.4 Language Switching

**Session-based Language:**
```yaml
# User preference stored in session
Session Management:
  - Language preference persisted per user
  - Automatic language detection override
  - Real-time language switching support

Example:
  User: "Tere, mis kell on?" (Estonian)
  Bot: [Responds in Estonian]

  User: "What's the time?" (English)
  Bot: [Detects switch, responds in English]
```

---

## 8. Monitoring & Observability

### 8.1 Metrics to Track

**Performance Metrics:**
- Request latency (p50, p95, p99)
- Audio processing time
- Queue depth
- Error rates by endpoint
- Cache hit/miss ratio

**Business Metrics:**
- Voice feature usage rate
- Average session duration
- Language distribution
- User satisfaction scores

### 8.2 Logging Strategy

```yaml
Log Levels:
  - INFO: Request received, response sent
  - WARN: High latency, cache miss
  - ERROR: Processing failures, invalid input
  - DEBUG: Detailed processing steps (dev only)

Log Format (JSON):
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

**Important:**
- NO audio data logged
- NO transcriptions logged (unless opt-in)
- Only metadata for monitoring

### 8.3 Alerts

```yaml
Alerts:
  - name: HighLatency
    condition: p95_latency > 1000ms
    severity: warning

  - name: HighErrorRate
    condition: error_rate > 5%
    severity: critical

  - name: ServiceDown
    condition: health_check_fails > 3
    severity: critical

  - name: CacheSaturation
    condition: cache_hit_rate < 20%
    severity: info
```

---

## 9. Deployment Strategy

### 9.1 Kubernetes Deployment

**STT Service:**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: stt-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: stt-service
  template:
    metadata:
      labels:
        app: stt-service
    spec:
      containers:
      - name: stt-service
        image: buerokratt/stt-service:latest
        ports:
        - containerPort: 8000
        resources:
          requests:
            cpu: "2"
            memory: "4Gi"
          limits:
            cpu: "4"
            memory: "8Gi"
        env:
        - name: MODEL_SIZE
          value: "medium"
        - name: MAX_CONCURRENT_REQUESTS
          value: "10"
        volumeMounts:
        - name: model-cache
          mountPath: /models
      volumes:
      - name: model-cache
        persistentVolumeClaim:
          claimName: stt-models-pvc
```

**TTS Service:**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tts-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: tts-service
  template:
    metadata:
      labels:
        app: tts-service
    spec:
      containers:
      - name: tts-service
        image: buerokratt/tts-service:latest
        ports:
        - containerPort: 8001
        resources:
          requests:
            cpu: "1"
            memory: "2Gi"
          limits:
            cpu: "2"
            memory: "4Gi"
        env:
        - name: REDIS_URL
          valueFrom:
            secretKeyRef:
              name: tts-secrets
              key: redis-url
        volumeMounts:
        - name: voice-models
          mountPath: /voices
      volumes:
      - name: voice-models
        persistentVolumeClaim:
          claimName: tts-voices-pvc
```

### 9.2 Docker Configuration

**STT Service Dockerfile:**
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download Whisper model on build
RUN python -c "import whisper; whisper.load_model('medium')"

COPY app/ ./app/

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

**TTS Service Dockerfile:**
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for audio
RUN apt-get update && apt-get install -y \
    libsndfile1 \
    espeak-ng \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Piper for fast TTS
RUN wget -qO- https://github.com/rhasspy/piper/releases/latest/download/piper_amd64.tar.gz | tar xz

COPY app/ ./app/
COPY voices/ ./voices/

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "2"]
```

### 9.3 Configuration Management

**Environment Variables:**

```yaml
# STT Service
STT_MODEL_SIZE: medium  # tiny, base, small, medium, large
STT_MAX_DURATION: 30    # seconds
STT_SUPPORTED_LANGUAGES: et,en,ru,de,fi,lv,lt
STT_CACHE_ENABLED: true
STT_REDIS_URL: redis://redis:6379/0

# TTS Service
TTS_DEFAULT_VOICE: estonian-male
TTS_CACHE_ENABLED: true
TTS_CACHE_TTL: 86400  # 24 hours
TTS_MAX_TEXT_LENGTH: 5000
TTS_REDIS_URL: redis://redis:6379/1

# Security
ENABLE_ENCRYPTION: true
AUDIT_LOGGING: true
DATA_RETENTION_SECONDS: 0  # Immediate deletion
```

---

## 10. Testing Strategy

### 10.1 Unit Testing

```python
# STT Service tests
test_whisper_transcription()
test_vad_detection()
test_audio_preprocessing()
test_language_detection()
test_confidence_scoring()

# TTS Service tests
test_synthesis_quality()
test_voice_switching()
test_speed_adjustment()
test_cache_hit()
test_cache_miss()
```

### 10.2 Integration Testing

```python
test_end_to_end_stt_flow()
test_end_to_end_tts_flow()
test_full_conversation_flow()
test_multi_language_support()
test_error_handling()
test_rate_limiting()
```

### 10.3 Performance Testing

```python
test_concurrent_requests()
test_latency_under_load()
test_memory_leaks()
test_cache_performance()
test_autoscaling_behavior()
```

### 10.4 Security Testing

```python
test_sql_injection_attempts()
test_malicious_audio_files()
test_rate_limit_enforcement()
test_data_deletion()
test_encryption_validity()
```

---

## 11. Roadmap & Future Enhancements

### Phase 1: MVP (Current)
- Basic STT with Whisper
- Basic TTS with Coqui/Piper
- Estonian + English support
- REST API
- Basic security

### Phase 2: Enhanced Experience
- WebSocket API for lower latency
- Streaming transcription
- Multi-language support (6+ languages)
- Advanced caching
- Real-time visual feedback

### Phase 3: Advanced Features
- Emotion detection in speech
- Voice biometrics for authentication
- Custom voice cloning for organizations
- On-device STT for privacy
- Speaker diarization (multi-user conversations)

### Phase 4: AI Enhancements
- Context-aware language models
- Personalized voice responses
- Proactive assistance based on voice patterns
- Integration with LLMs for natural conversations

---
