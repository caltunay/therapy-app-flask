import random

from flask import Blueprint, session

from therapy.exercises.shared_routes import add_listen_route
from therapy.practice.exercise_run import ExerciseRun
from therapy.practice.tap_choices import reply_to_tap
from therapy.services.auth_service import login_required
from therapy.services.data_services import get_picture_choices
from therapy.services.storage import get_image_url

hear_and_tap_bp = Blueprint('hear_and_tap', __name__, url_prefix='/hear-and-tap')

EXERCISE = 'hear_and_tap'
# How many pictures to choose from, and if they are all of the same kind
CHOICES = {'kolay': (2, False), 'orta': (4, False), 'zor': (4, True)}
run = ExerciseRun(EXERCISE, 'hear_and_tap', title='Resmi Bul',
                  levels={'kolay': 'Kolay', 'orta': 'Orta', 'zor': 'Zor'}, has_word_items=True,
                  session_keys=['hear_and_tap_pictures'])


@hear_and_tap_bp.route('/')
@login_required
def index():
    if run.reopen():
        return _page()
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
    session['hear_and_tap_pictures'] = [choice['s3_key'] for choice in choices]
    return _page()


def _page():
    return run.render('hear_and_tap.html',
                      image_urls=[get_image_url(s3_key) for s3_key in session['hear_and_tap_pictures']])


@hear_and_tap_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    return reply_to_tap(EXERCISE)


add_listen_route(hear_and_tap_bp, EXERCISE, gives_answer_away=False)
