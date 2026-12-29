import random

from flask import Blueprint, abort, request

from therapy.content.opposite_pairs import PAIRS
from therapy.exercises.shared_routes import add_hint_routes, add_listen_route
from therapy.practice.answers import current_item, reply_to_text, sent_text
from therapy.practice.exercise_run import ExerciseRun
from therapy.practice.item_picker import pick_next
from therapy.practice.tap_choices import reply_to_tap
from therapy.practice.voice import reply_to_voice
from therapy.practice.word_hints import hints_for
from therapy.services.auth_service import login_required
from therapy.services.read_aloud import read_aloud

opposites_bp = Blueprint('opposites', __name__, url_prefix='/opposites')

EXERCISE = 'opposites'
# kolay taps one of 2 choices, orta one of 4, and zor says or types the opposite
run = ExerciseRun(EXERCISE, 'opposites', title='Zıt Kelimeler',
                  levels={'kolay': 'Kolay', 'orta': 'Orta', 'zor': 'Zor'}, has_word_items=True)


@opposites_bp.route('/')
@login_required
def index():
    if run.reopen():
        return _page()
    if instead := run.instead_of_item():
        return instead
    level = run.choose_level()
    pair = PAIRS[pick_next(EXERCISE, PAIRS, wants_missed=run.wants_missed(), current=run.text_on_screen())]
    if level == 'zor':
        run.open_item(pair.opposite, data={'word': pair.word}, hints=hints_for(pair.opposite),
                      accepted=pair.accepted)
        return _page()
    wrong_choices = [pair.unrelated] if level == 'kolay' else pair.related
    choices = [pair.opposite, *wrong_choices]
    random.shuffle(choices)
    run.open_item(pair.opposite, data={'word': pair.word, 'choices': choices})
    return _page()


def _page():
    data = current_item(EXERCISE)['data']
    if 'choices' in data:
        return run.render('opposites_tap.html', **data)
    return run.render('opposites_typing.html', word=data['word'], can_speak=True)


@opposites_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    """Check and save a tap, a typed word or a recording, by what the item on screen asks for"""
    item = current_item(EXERCISE) or abort(400)
    if 'choices' in item['data']:
        return reply_to_tap(EXERCISE)
    if 'audio' in request.files:
        return reply_to_voice(EXERCISE)
    return reply_to_text(EXERCISE, sent_text())


@opposites_bp.route('/listen-word')
@login_required
def listen_word():
    item = current_item(EXERCISE) or abort(404)
    return read_aloud(item['data']['word'])


add_hint_routes(opposites_bp, EXERCISE)
add_listen_route(opposites_bp, EXERCISE, gives_answer_away=True)
