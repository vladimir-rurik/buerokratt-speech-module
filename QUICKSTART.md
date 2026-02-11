# Quick Start Guide - Voice Module

## Setup

### Prerequisites
- Docker and Docker Compose installed
- 8GB+ RAM available
- MacOS/Linux/WSL2

### Step 1: Start Services

```bash
cd /Users/rurik/buerokratt/Speech-Module
docker-compose up -d
```

Wait for services to start (~2-3 minutes for model downloads).

### Step 2: Verify Health

```bash
# Check STT service
curl http://localhost:8000/health

# Expected output:
# {
#   "status": "healthy",
#   "version": "1.0.0",
#   "model_loaded": true,
#   "uptime_seconds": 123.45
# }

# Check TTS service
curl http://localhost:8001/health

# List available voices
curl http://localhost:8001/voice/voices
```

### Step 3: Test STT

```bash
# If you have an audio file:
curl -X POST http://localhost:8000/voice/transcribe \
  -H "Content-Type: audio/wav" \
  -H "X-Language: et" \
  --data-binary @test_audio.wav

# Expected output:
# {
#   "text": "Tere, kuidas saan aidata?",
#   "language": "et",
#   "confidence": 0.95,
#   "duration_ms": 2340
# }
```

### Step 4: Test TTS

```bash
curl -X POST http://localhost:8001/voice/synthesize \
  -H "Content-Type: application/json" \
  -H "X-Voice: estonian-male" \
  -d '{"text":"Tere, kuidas saan aidata?","speed":1.0,"pitch":1.0}' \
  --output test_output.wav

# Play the audio:
# macOS: afplay test_output.wav
# Linux: aplay test_output.wav
```

### Step 5: View Monitoring

Open your browser:
- **Grafana**: http://localhost:3000 (admin/admin)
- **Prometheus**: http://localhost:9090

## What's Included

After starting, you have:

- **STT Service** (port 8000): Speech-to-Text with Whisper
- **TTS Service** (port 8001): Text-to-Speech with Coqui/Piper
- **Redis** (port 6379): Result caching
- **Grafana** (port 3000): Monitoring dashboards
- **Prometheus** (port 9090): Metrics collection

## Testing

### Using the Widget

1. Open the Chat Widget in your browser
2. Click the microphone button
3. Speak (Estonian or English)
4. See transcription appear in chat
5. Bot response will be spoken aloud

## Stop Services

```bash
docker-compose down

# To remove all data (including models):
docker-compose down -v
```

## Troubleshooting

**Services not starting?**
```bash
# Check logs
docker-compose logs stt-service
docker-compose logs tts-service
```

**Out of memory?**
- Reduce model size in `docker-compose.yml`: `MODEL_SIZE=tiny`


