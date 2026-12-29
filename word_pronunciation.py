from flask import Blueprint, abort, jsonify, render_template, request, session
import os
import base64
from google.cloud import speech
from answers import current_item, is_solved, reply_to_text, tries_today
from auth_service import login_required
from daily_session import close_step
from data_services import get_word_or_sentence
from exercise_run import ExerciseRun
from read_aloud import read_aloud

# Create blueprint
word_pronunciation_bp = Blueprint('word_pronunciation', __name__, url_prefix='/word-pronunciation')

EXERCISE = 'word_pronunciation'
# Google charges for each recording. One with no speech in it does not count.
VOICE_TRIES_A_DAY = 40
run = ExerciseRun(EXERCISE, 'word_pronunciation', title='Telaffuz Çalışması',
                  levels={'kelime': 'Kelime', 'cumle': 'Cümle'}, has_word_items=True)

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

@word_pronunciation_bp.route('/')
@login_required
def index():
    is_again = run.reopen()
    if is_again and is_solved(EXERCISE):
        return _page()
    if not is_again and (instead := run.instead_of_item()):
        return instead
    if tries_today(EXERCISE) >= VOICE_TRIES_A_DAY:
        # The daily session goes on with the next step
        if run.is_in_session():
            close_step(EXERCISE)
        return render_template('exercise_closed.html', title=run.title, heading='Bugünlük bu kadar',
                               can_go_on=run.is_in_session(),
                               text='Bugün çok konuştun. Telaffuz yarın yine açılacak. '
                                    'Yazarak çalışmaya devam edebilirsin.')
    if is_again:
        return _page()
    level = run.choose_level()
    text = get_word_or_sentence(session['access_token'], EXERCISE, level, wants_missed=run.wants_missed(),
                                current=run.text_on_screen())
    if not text:
        return run.unavailable()
    run.open_item(text)
    return _page()


def _page():
    return run.render('word_pronunciation.html', text=current_item(EXERCISE)['expected'])

@word_pronunciation_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    return reply_to_voice(EXERCISE)

def reply_to_voice(exercise, simplify=str):
    """Check and save one recording. Only its text is saved, never the audio.

    Other exercises use this too, when the patient can say or type the answer. Every try of that
    exercise today counts toward its limit, also the typed ones. simplify is for reply_to_text.
    """
    if 'audio' not in request.files or not current_item(exercise) or is_solved(exercise):
        abort(400)
    used = tries_today(exercise)
    if used >= VOICE_TRIES_A_DAY:
        return jsonify({'is_right': False, 'is_closed': True})
    transcript = transcribe_audio(request.files['audio'].read())
    if not transcript:
        return jsonify({'is_right': False, 'message': 'Seni duyamadım. Bir daha dene.'})
    return reply_to_text(exercise, transcript, simplify, is_closed=used + 1 >= VOICE_TRIES_A_DAY)

@word_pronunciation_bp.route('/listen')
@login_required
def listen():
    item = current_item(EXERCISE) or abort(404)
    return read_aloud(item['expected'])
