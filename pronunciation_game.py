from flask import Blueprint, abort, session

from answers import current_item, reply_to_text, sent_text
from auth_service import login_required
from data_services import get_word_or_sentence
from exercise_run import ExerciseRun
from read_aloud import read_aloud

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


@pronunciation_game_bp.route('/listen')
@login_required
def listen():
    item = current_item(EXERCISE) or abort(404)
    return read_aloud(item['expected'])
