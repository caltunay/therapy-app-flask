import random

from flask import Blueprint, abort, jsonify, session

from answers import MESSAGES, RIGHT, WRONG, current_item, record_choice, sent_text
from auth_service import login_required
from data_services import get_image_url, get_picture_choices
from exercise_run import ExerciseRun
from read_aloud import read_aloud

hear_and_tap_bp = Blueprint('hear_and_tap', __name__, url_prefix='/hear-and-tap')

EXERCISE = 'hear_and_tap'
# How many pictures to choose from, and if they are all of the same kind
CHOICES = {'kolay': (2, False), 'orta': (4, False), 'zor': (4, True)}
# After this many wrong taps the app shows the right picture
WRONG_TAPS = 2
run = ExerciseRun(EXERCISE, 'hear_and_tap', title='Resmi Bul',
                  levels={'kolay': 'Kolay', 'orta': 'Orta', 'zor': 'Zor'}, has_word_items=True)


@hear_and_tap_bp.route('/')
@login_required
def index():
    if instead := run.instead_of_item():
        return instead
    count, is_same_kind = CHOICES[run.choose_level()]
    entry = get_picture_choices(session['access_token'], count, is_same_kind,
                                wants_missed=run.wants_missed(), current_word=run.text_on_screen())
    if not entry:
        return run.unavailable()
    choices = entry['choices']
    random.shuffle(choices)
    run.open_item(entry['word'], data={'choices': [choice['word'] for choice in choices]})
    return run.render('hear_and_tap.html',
                      image_urls=[get_image_url(choice['s3_key']) for choice in choices])


@hear_and_tap_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    """Check and save a tap. The page sends the place of the picture, so it never holds the words."""
    item = current_item(EXERCISE)
    place = sent_text()
    if not item or not place.isdecimal() or int(place) >= len(item['data']['choices']):
        abort(400)
    words = item['data']['choices']
    word = words[int(place)]
    tapped = item.setdefault('tapped', [])
    # The same picture sent twice is one try, and nothing counts after the item is over
    if word not in tapped and not _is_over(item):
        tapped.append(word)
        is_right = word == item['expected']
        record_choice(EXERCISE, ', '.join(tapped), is_right,
                      is_done=is_right or len(tapped) == WRONG_TAPS)
    if not _is_over(item):
        return jsonify({'is_over': False, 'message': MESSAGES[WRONG]})
    is_right = item['result'] == RIGHT
    return jsonify({
        'is_over': True,
        'is_right': is_right,
        'message': f"{MESSAGES[RIGHT] if is_right else 'Doğrusu bu:'} {item['expected']}",
        'right_place': words.index(item['expected']),
    })


def _is_over(item):
    return item['result'] == RIGHT or len(item['tapped']) >= WRONG_TAPS


@hear_and_tap_bp.route('/listen')
@login_required
def listen():
    item = current_item(EXERCISE) or abort(404)
    return read_aloud(item['expected'])
