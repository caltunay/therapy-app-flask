from flask import Blueprint, session

from therapy.exercises.shared_routes import add_listen_route
from therapy.practice.answers import current_item, reply_to_text, sent_text
from therapy.practice.exercise_run import ExerciseRun
from therapy.services.auth_service import login_required
from therapy.services.data_services import get_word_or_sentence

pronunciation_game_bp = Blueprint('pronunciation_game', __name__, url_prefix='/pronunciation-game')

EXERCISE = 'pronunciation_game'
run = ExerciseRun(EXERCISE, 'pronunciation_game', title='Dinleme Egzersizi',
                  levels={'kelime': 'Kelime', 'cumle': 'Cümle'}, has_word_items=True)


@pronunciation_game_bp.route('/')
@login_required
def index():
    if run.reopen():
        return _page()
    if instead := run.instead_of_item():
        return instead
    level = run.choose_level()
    text = get_word_or_sentence(session['access_token'], EXERCISE, level, wants_missed=run.wants_missed(),
                                current=run.text_on_screen())
    if not text:
        return run.unavailable()
    run.open_item(text)
    return _page()


def _page():
    return run.render('pronunciation_game.html', is_sentence=current_item(EXERCISE)['level'] == 'cumle')


@pronunciation_game_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    return reply_to_text(EXERCISE, sent_text())


add_listen_route(pronunciation_game_bp, EXERCISE, gives_answer_away=False)
