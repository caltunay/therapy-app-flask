"""Turn a recording into text with Google Speech-to-Text."""
import base64
import os

from google.cloud import speech

# Set up Google Cloud credentials based on environment
env = os.environ.get('LOCAL', '').lower()

if env == 'local':
    # Local development - use local file
    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = 'google_stt.json'
elif env == 'render':
    # Render deployment - use mounted secrets file
    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = '/etc/secrets/google_stt.json'
else: #if env == 'railway':
    # Railway deployment - decode base64 environment variable
    json_b64 = os.getenv("GOOGLE_STT_JSON_BASE64")
    if json_b64:
        with open("google_stt.json", "wb") as f:
            f.write(base64.b64decode(json_b64))
        os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = 'google_stt.json'
    else:
        raise ValueError("GOOGLE_STT_JSON_BASE64 environment variable not found for Railway deployment")

# Initialize Google Speech client (cached)
_speech_client = None


def get_speech_client():
    global _speech_client
    if _speech_client is None:
        _speech_client = speech.SpeechClient()
    return _speech_client


def detect_encoding(audio_data):
    """Return the encoding settings for a browser recording, based on its first bytes"""
    encodings = speech.RecognitionConfig.AudioEncoding
    if audio_data.startswith(b'\x1aE\xdf\xa3'):
        return {'encoding': encodings.WEBM_OPUS}
    if audio_data.startswith(b'OggS'):
        return {'encoding': encodings.OGG_OPUS, 'sample_rate_hertz': 48000}
    # WAV files describe themselves
    return {'encoding': encodings.ENCODING_UNSPECIFIED}


def transcribe_audio(audio_data):
    """Transcribe audio using Google Speech-to-Text API. Returns None if no speech is recognised."""
    client = get_speech_client()
    audio = speech.RecognitionAudio(content=audio_data)
    encoding = detect_encoding(audio_data)

    # latest_short is built for single words. The default model often returns nothing for them.
    # The expected word is not sent as a hint: it would hide pronunciation mistakes.
    for model in ('latest_short', 'default'):
        try:
            config = speech.RecognitionConfig(
                language_code='tr-TR',
                audio_channel_count=1,
                model=model,
                **encoding
            )
            response = client.recognize(config=config, audio=audio)
            if response.results:
                print(f"Speech recognised with model {model}")
                return response.results[0].alternatives[0].transcript
            print(f"No speech recognised with model {model}")
        except Exception as e:
            print(f"Speech model {model} failed: {e}")

    return None
