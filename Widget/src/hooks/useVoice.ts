import { useEffect, useRef, useState, useCallback } from 'react';

interface VoiceConfig {
  ruuterApiUrl: string;
  language: string;
  voice?: string;
  enableSTT?: boolean;
  enableTTS?: boolean;
  onError?: (error: Error) => void;
}

interface VoiceState {
  isListening: boolean;
  isSpeaking: boolean;
  isProcessing: boolean;
  transcription: string;
}

interface UseVoiceReturn {
  state: VoiceState;
  startListening: () => Promise<void>;
  stopListening: () => void;
  speak: (text: string) => Promise<void>;
  stopSpeaking: () => void;
  isSupported: boolean;
  permission: PermissionState | null;
}

type PermissionState = 'prompt' | 'granted' | 'denied';

/**
 * Hook for managing voice interactions (STT and TTS)
 * Integrates with Bürokratt's voice services
 */
export const useVoice = (config: VoiceConfig): UseVoiceReturn => {
  const {
    ruuterApiUrl,
    language,
    voice,
    enableSTT = true,
    enableTTS = true,
    onError,
  } = config;

  const [state, setState] = useState<VoiceState>({
    isListening: false,
    isSpeaking: false,
    isProcessing: false,
    transcription: '',
  });

  const [permission, setPermission] = useState<PermissionState | null>(null);
  const [isSupported, setIsSupported] = useState(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const audioContextRef = useRef<AudioContext | null>(null);
  const sessionIdRef = useRef<string>(generateSessionId());

  // Check browser support
  useEffect(() => {
    const supported =
      'MediaRecorder' in window &&
      'AudioContext' in window &&
      'webkitSpeechRecognition' in window ||
      'SpeechRecognition' in window;

    setIsSupported(supported);

    if (!supported) {
      onError?.(new Error('Voice features not supported in this browser'));
    }
  }, [onError]);

  // Check microphone permission
  useEffect(() => {
    if (!isSupported) return;

    if ('permissions' in navigator) {
      navigator.permissions
        .query({ name: 'microphone' as PermissionName })
        .then((result) => {
          setPermission(result.state);
          result.addEventListener('change', () => {
            setPermission(result.state);
          });
        })
        .catch(() => {
          setPermission('prompt');
        });
    }
  }, [isSupported]);

  const generateSessionId = () => {
    return `voice_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  };

  /**
   * Start listening for voice input (STT)
   */
  const startListening = useCallback(async () => {
    if (!enableSTT || !isSupported) {
      throw new Error('STT not enabled or not supported');
    }

    if (state.isListening) {
      console.warn('Already listening');
      return;
    }

    try {
      // Request microphone access
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          sampleRate: 16000,
        },
      });

      setPermission('granted');

      // Create MediaRecorder
      const mediaRecorder = new MediaRecorder(stream, {
        mimeType: 'audio/webm;codecs=opus',
        audioBitsPerSecond: 16000,
      });

      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      // Handle data available
      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      // Handle recording stop
      mediaRecorder.onstop = async () => {
        setState((prev) => ({ ...prev, isProcessing: true }));

        try {
          // Combine audio chunks
          const audioBlob = new Blob(audioChunksRef.current, {
            type: 'audio/webm;codecs=opus',
          });

          // Convert to WAV format
          const wavBlob = await convertToWav(audioBlob);

          // Transcribe audio
          const transcription = await transcribeAudio(wavBlob);

          setState((prev) => ({
            ...prev,
            transcription,
            isProcessing: false,
          }));
        } catch (error) {
          onError?.(error as Error);
          setState((prev) => ({ ...prev, isProcessing: false }));
        }

        // Stop all tracks
        stream.getTracks().forEach((track) => track.stop());
      };

      // Start recording
      mediaRecorder.start(100); // Capture in 100ms chunks
      setState((prev) => ({ ...prev, isListening: true }));
    } catch (error) {
      if ((error as Error).name === 'NotAllowedError') {
        setPermission('denied');
      }
      onError?.(error as Error);
    }
  }, [enableSTT, isSupported, state.isListening, onError]);

  /**
   * Stop listening and transcribe
   */
  const stopListening = useCallback(() => {
    if (mediaRecorderRef.current && state.isListening) {
      mediaRecorderRef.current.stop();
      setState((prev) => ({ ...prev, isListening: false }));
    }
  }, [state.isListening]);

  /**
   * Transcribe audio blob to text
   */
  const transcribeAudio = async (audioBlob: Blob): Promise<string> => {
    const formData = new FormData();
    formData.append('audio_file', audioBlob, 'audio.wav');

    const response = await fetch(`${ruuterApiUrl}/voice/transcribe`, {
      method: 'POST',
      headers: {
        'X-Session-ID': sessionIdRef.current,
        'X-Language': language,
      },
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Transcription failed');
    }

    const result = await response.json();
    return result.text;
  };

  /**
   * Convert audio blob to WAV format
   */
  const convertToWav = async (audioBlob: Blob): Promise<Blob> => {
    const arrayBuffer = await audioBlob.arrayBuffer();
    const audioContext = new AudioContext({ sampleRate: 16000 });
    const audioBuffer = await audioContext.decodeAudioData(arrayBuffer);

    // Convert to WAV
    const wavBuffer = audioBufferToWav(audioBuffer);
    return new Blob([wavBuffer], { type: 'audio/wav' });
  };

  /**
   * Speak text using TTS
   */
  const speak = useCallback(
    async (text: string) => {
      if (!enableTTS || !text) {
        return;
      }

      setState((prev) => ({ ...prev, isSpeaking: true }));

      try {
        const response = await fetch(`${ruuterApiUrl}/voice/synthesize`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-Session-ID': sessionIdRef.current,
            'X-Language': language,
            'X-Voice': voice || 'estonian-male',
          },
          body: JSON.stringify({
            text,
            speed: 1.0,
            pitch: 1.0,
            output_format: 'wav',
          }),
        });

        if (!response.ok) {
          throw new Error('Synthesis failed');
        }

        const audioBlob = await response.blob();
        await playAudio(audioBlob);

        setState((prev) => ({ ...prev, isSpeaking: false }));
      } catch (error) {
        onError?.(error as Error);
        setState((prev) => ({ ...prev, isSpeaking: false }));
      }
    },
    [enableTTS, language, voice, ruuterApiUrl, onError]
  );

  /**
   * Play audio blob
   */
  const playAudio = async (audioBlob: Blob): Promise<void> => {
    return new Promise((resolve, reject) => {
      const audio = new Audio();
      audio.src = URL.createObjectURL(audioBlob);

      audio.onended = () => {
        URL.revokeObjectURL(audio.src);
        resolve();
      };

      audio.onerror = () => {
        URL.revokeObjectURL(audio.src);
        reject(new Error('Audio playback failed'));
      };

      audio.play();
    });
  };

  /**
   * Stop current speech
   */
  const stopSpeaking = useCallback(() => {
    // Note: Stopping audio playback requires tracking the current audio element
    setState((prev) => ({ ...prev, isSpeaking: false }));
  }, []);

  /**
   * Cleanup on unmount
   */
  useEffect(() => {
    return () => {
      if (mediaRecorderRef.current && state.isListening) {
        mediaRecorderRef.current.stop();
      }

      // Cleanup session
      fetch(`${ruuterApiUrl}/voice/cleanup`, {
        method: 'POST',
        headers: {
          'X-Session-ID': sessionIdRef.current,
        },
      }).catch(console.error);
    };
  }, []);

  return {
    state,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
    isSupported,
    permission,
  };
};

/**
 * Convert AudioBuffer to WAV format
 */
function audioBufferToWav(buffer: AudioBuffer): ArrayBuffer {
  const numChannels = buffer.numberOfChannels;
  const sampleRate = buffer.sampleRate;
  const format = 1; // PCM
  const bitDepth = 16;

  const bytesPerSample = bitDepth / 8;
  const blockAlign = numChannels * bytesPerSample;

  const length = buffer.length * blockAlign;
  const arrayBuffer = new ArrayBuffer(44 + length);
  const view = new DataView(arrayBuffer);

  // Write WAV header
  writeString(view, 0, 'RIFF');
  view.setUint32(4, 36 + length, true);
  writeString(view, 8, 'WAVE');
  writeString(view, 12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, format, true);
  view.setUint16(22, numChannels, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * blockAlign, true);
  view.setUint16(32, blockAlign, true);
  view.setUint16(34, bitDepth, true);
  writeString(view, 36, 'data');
  view.setUint32(40, length, true);

  // Write audio data
  const channels = [];
  for (let i = 0; i < numChannels; i++) {
    channels.push(buffer.getChannelData(i));
  }

  let offset = 44;
  for (let i = 0; i < buffer.length; i++) {
    for (let channel = 0; channel < numChannels; channel++) {
      const sample = Math.max(-1, Math.min(1, channels[channel][i]));
      view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
      offset += 2;
    }
  }

  return arrayBuffer;
}

function writeString(view: DataView, offset: number, string: string) {
  for (let i = 0; i < string.length; i++) {
    view.setUint8(offset + i, string.charCodeAt(i));
  }
}

function generateSessionId(): string {
  return `voice_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
}
