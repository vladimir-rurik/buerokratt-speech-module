import React from 'react';
import { useVoice } from '../hooks/useVoice';

interface VoiceControlProps {
  ruuterApiUrl: string;
  language: string;
  voice?: string;
  enableSTT?: boolean;
  enableTTS?: boolean;
  onTranscription?: (text: string) => void;
  onError?: (error: Error) => void;
}

/**
 * Voice Control Component
 * Provides microphone button and visual feedback for voice interactions
 */
export const VoiceControl: React.FC<VoiceControlProps> = ({
  ruuterApiUrl,
  language,
  voice,
  enableSTT = true,
  enableTTS = true,
  onTranscription,
  onError,
}) => {
  const { state, startListening, stopListening, speak, isSupported, permission } =
    useVoice({
      ruuterApiUrl,
      language,
      voice,
      enableSTT,
      enableTTS,
      onError,
    });

  // Handle transcription result
  React.useEffect(() => {
    if (state.transcription && onTranscription) {
      onTranscription(state.transcription);
    }
  }, [state.transcription, onTranscription]);

  const handleToggleListening = async () => {
    if (state.isListening) {
      stopListening();
    } else {
      await startListening();
    }
  };

  if (!isSupported) {
    return (
      <div className="voice-control unsupported">
        <span>Voice features not supported</span>
      </div>
    );
  }

  return (
    <div className="voice-control">
      {/* Microphone Button */}
      {enableSTT && (
        <button
          className={`voice-button mic-button ${
            state.isListening ? 'listening' : ''
          } ${state.isProcessing ? 'processing' : ''}`}
          onClick={handleToggleListening}
          disabled={state.isSpeaking || permission === 'denied'}
          title={
            permission === 'denied'
              ? 'Microphone access denied'
              : state.isListening
              ? 'Stop listening'
              : 'Start voice input'
          }
        >
          {state.isListening ? (
            // Stop icon
            <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
              <rect x="6" y="6" width="12" height="12" rx="2" />
            </svg>
          ) : state.isProcessing ? (
            // Processing spinner
            <svg
              width="24"
              height="24"
              viewBox="0 0 24 24"
              className="spinner"
              fill="none"
            >
              <circle
                cx="12"
                cy="12"
                r="10"
                stroke="currentColor"
                strokeWidth="4"
                strokeOpacity="0.25"
              />
              <path
                d="M12 2a10 10 0 0 1 10 10"
                stroke="currentColor"
                strokeWidth="4"
                strokeLinecap="round"
              />
            </svg>
          ) : (
            // Microphone icon
            <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
              <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z" />
              <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z" />
            </svg>
          )}
        </button>
      )}

      {/* Visual Feedback */}
      {state.isListening && (
        <div className="voice-feedback listening">
          <div className="wave-animation">
            <span></span>
            <span></span>
            <span></span>
          </div>
          <span className="status-text">Listening...</span>
        </div>
      )}

      {state.isProcessing && (
        <div className="voice-feedback processing">
          <span className="status-text">Processing...</span>
        </div>
      )}

      {state.isSpeaking && (
        <div className="voice-feedback speaking">
          <div className="wave-animation speaking">
            <span></span>
            <span></span>
            <span></span>
          </div>
          <span className="status-text">Speaking...</span>
        </div>
      )}

      {/* Permission Denied Message */}
      {permission === 'denied' && (
        <div className="voice-permission-denied">
          <span>Microphone access denied. Please allow microphone access to use voice features.</span>
        </div>
      )}
    </div>
  );
};
