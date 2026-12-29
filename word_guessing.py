from flask import Blueprint, abort, session

from answers import current_item, is_solved, reply_to_text, sent_text
from auth_service import login_required
from data_services import get_image_url, get_word
from exercise_run import ExerciseRun
from read_aloud import read_aloud
from word_hints import hints_for, read_hint, show_hint

word_guessing_bp = Blueprint('word_guessing', __name__, url_prefix='/word-guessing')

EXERCISE = 'word_guessing'
run = ExerciseRun(EXERCISE, 'word_guessing', title='Kelime Çalışması', has_word_items=True,
                  session_keys=['word_guessing_picture'])


@word_guessing_bp.route('/')
@login_required
def index():
    if run.reopen():
        return _page()
    if instead := run.instead_of_item():
        return instead
    entry = get_word(session['access_token'], EXERCISE, needs_hints=True, wants_missed=run.wants_missed(),
                     current_word=run.text_on_screen())
    if not entry:
        return run.unavailable()
    run.open_item(entry['tr_word'], hints=hints_for(
        entry['tr_word'], entry['meaning_hint'], entry['first_syllable']))
    session['word_guessing_picture'] = entry['s3_key']
    return _page()


def _page():
    return run.render('word_guessing.html', image_url=get_image_url(session['word_guessing_picture']))


@word_guessing_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    return reply_to_text(EXERCISE, sent_text())


@word_guessing_bp.route('/hint', methods=['POST'])
@login_required
def hint():
    return show_hint(EXERCISE)


@word_guessing_bp.route('/listen-hint')
@login_required
def listen_hint():
    return read_hint(EXERCISE)


@word_guessing_bp.route('/listen')
@login_required
def listen():
    # The sound gives the word away
    if not is_solved(EXERCISE):
        abort(404)
    return read_aloud(current_item(EXERCISE)['expected'])
