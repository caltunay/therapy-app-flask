import random

from flask import Blueprint, abort, request

from answers import current_item, reply_to_text, sent_text
from auth_service import login_required
from exercise_run import ExerciseRun
from item_picker import pick_next
from opposite_pairs import PAIRS
from read_aloud import read_aloud
from tap_choices import is_over, reply_to_tap
from word_hints import hints_for, read_hint, show_hint
from word_pronunciation import reply_to_voice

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


@opposites_bp.route('/hint', methods=['POST'])
@login_required
def hint():
    return show_hint(EXERCISE)


@opposites_bp.route('/listen-hint')
@login_required
def listen_hint():
    return read_hint(EXERCISE)


@opposites_bp.route('/listen-word')
@login_required
def listen_word():
    item = current_item(EXERCISE) or abort(404)
    return read_aloud(item['data']['word'])


@opposites_bp.route('/listen')
@login_required
def listen():
    # The sound gives the answer away
    if not is_over(EXERCISE):
        abort(404)
    return read_aloud(current_item(EXERCISE)['expected'])
