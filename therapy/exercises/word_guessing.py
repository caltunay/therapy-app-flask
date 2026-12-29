from flask import Blueprint, session

from therapy.exercises.shared_routes import add_hint_routes, add_listen_route
from therapy.practice.answers import reply_to_text, sent_text
from therapy.practice.exercise_run import ExerciseRun
from therapy.practice.word_hints import hints_for
from therapy.services.auth_service import login_required
from therapy.services.data_services import get_word
from therapy.services.storage import get_image_url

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


add_hint_routes(word_guessing_bp, EXERCISE)
add_listen_route(word_guessing_bp, EXERCISE, gives_answer_away=True)
