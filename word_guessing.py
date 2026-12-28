from flask import Blueprint, abort

from answers import current_item, is_solved, reply_to_text, sent_text
from auth_service import login_required
from data_services import get_image_url, get_random_entry
from exercise_run import ExerciseRun
from letter_hints import show_next_letter
from read_aloud import read_aloud

word_guessing_bp = Blueprint('word_guessing', __name__, url_prefix='/word-guessing')

EXERCISE = 'word_guessing'
run = ExerciseRun(EXERCISE, 'word_guessing', title='Kelime Çalışması')


@word_guessing_bp.route('/')
@login_required
def index():
    if run.is_over():
        return run.finish()
    entry = get_random_entry()
    if not entry:
        return run.unavailable()
    run.open_item(entry['tr_word'])
    return run.render('word_guessing.html', image_url=get_image_url(entry['s3_key']))


@word_guessing_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    return reply_to_text(EXERCISE, sent_text())


@word_guessing_bp.route('/hint', methods=['POST'])
@login_required
def hint():
    return show_next_letter(EXERCISE)


@word_guessing_bp.route('/listen')
@login_required
def listen():
    # The sound gives the word away
    if not is_solved(EXERCISE):
        abort(404)
    return read_aloud(current_item(EXERCISE)['expected'])
