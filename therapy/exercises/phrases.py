import random

from flask import Blueprint, abort, request

from therapy.content.phrase_list import PHRASES
from therapy.exercises.shared_routes import add_hint_routes, add_listen_route
from therapy.practice.answers import current_item, reply_to_text, sent_text, tries_today
from therapy.practice.exercise_run import ExerciseRun
from therapy.practice.item_picker import pick_next
from therapy.practice.tap_choices import choice_at, reply_to_tap
from therapy.practice.voice import VOICE_TRIES_A_DAY, reply_to_voice
from therapy.practice.word_hints import phrase_hints
from therapy.services.auth_service import login_required
from therapy.services.read_aloud import read_aloud
from therapy.shared.text_utils import normalize

phrases_bp = Blueprint('phrases', __name__, url_prefix='/phrases')

EXERCISE = 'phrases'
# How many phrases to choose from. At zor there are none, and the patient says or types it.
CHOICES = {'kolay': 2, 'orta': 4}
run = ExerciseRun(EXERCISE, 'phrases', title='Günlük Sözler',
                  levels={'kolay': 'Kolay', 'orta': 'Orta', 'zor': 'Zor'})

# Polite forms and the everyday ones they stand for. Both are right. None drops the word.
SAME_WORDS = {
    'mısınız': 'mısın', 'misiniz': 'misin', 'musunuz': 'musun', 'müsünüz': 'müsün',
    'kimsiniz': 'kimsin', 'sizi': 'seni', 'size': 'sana', 'sesiniz': 'sesin', 'sesinizi': 'sesini',
    'saatiniz': 'saatin', 'bayramınız': 'bayramın', 'gününüz': 'günün', 'elinize': 'eline',
    'ellerinize': 'ellerine', 'geldiniz': 'geldin', 'doğdunuz': 'doğdun', 'gördünüz': 'gördün',
    'aradınız': 'aradın', 'affedersiniz': 'affedersin', 'bakmayın': 'bakma', 'buyurun': 'buyur',
    'olun': 'ol', 'kalın': 'kal', 'gidin': 'git', 'gelin': 'gel', 'lütfen': None,
    # Google writes numbers as digits
    '1': 'bir',
}


def simplify(text):
    """Leave out what does not matter for the meaning, so 'Su verir misiniz lütfen' is right too"""
    words = (SAME_WORDS.get(word, word) for word in normalize(text).split())
    return ' '.join(word for word in words if word)


@phrases_bp.route('/')
@login_required
def index():
    if run.reopen():
        return _page()
    if instead := run.instead_of_item():
        return instead
    level = run.choose_level()
    phrase = pick_next(EXERCISE, PHRASES, wants_missed=run.wants_missed(), current=run.text_on_screen())
    entry = PHRASES[phrase]
    if level not in CHOICES:
        run.open_item(phrase, hints=phrase_hints(phrase), accepted=entry['accepted'])
        return _page()
    choices = [phrase, *entry['wrong'][:CHOICES[level] - 1]]
    random.shuffle(choices)
    run.open_item(phrase, data={'choices': choices})
    return _page()


def _page():
    item = current_item(EXERCISE)
    situation = PHRASES[item['expected']]['situation']
    if item['level'] in CHOICES:
        return run.render('phrases_tap.html', situation=situation, choices=item['data']['choices'])
    return run.render('phrases_say.html', situation=situation,
                      can_speak=tries_today(EXERCISE) < VOICE_TRIES_A_DAY)


@phrases_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    item = current_item(EXERCISE) or abort(400)
    if item['level'] in CHOICES:
        return reply_to_tap(EXERCISE)
    if 'audio' in request.files:
        return reply_to_voice(EXERCISE, simplify)
    return reply_to_text(EXERCISE, sent_text(), simplify)


@phrases_bp.route('/listen-situation')
@login_required
def listen_situation():
    item = current_item(EXERCISE) or abort(404)
    return read_aloud(PHRASES[item['expected']]['situation'])


@phrases_bp.route('/listen-choice')
@login_required
def listen_choice():
    """Reads one choice. It is never a try or a hint."""
    return read_aloud(choice_at(EXERCISE, request.args.get('place', '')))


add_hint_routes(phrases_bp, EXERCISE)
add_listen_route(phrases_bp, EXERCISE, gives_answer_away=True)
