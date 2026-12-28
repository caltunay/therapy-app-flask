import random

from flask import Blueprint, abort, jsonify, session

from answers import MESSAGES, RIGHT, WRONG, current_item, is_solved, record_choice, sent_text
from auth_service import login_required
from data_services import get_random_sentence
from exercise_run import ExerciseRun
from read_aloud import read_aloud
from text_utils import turkish_lower

bosluk_bp = Blueprint('bosluk_bp', __name__, url_prefix='/bosluk')

EXERCISE = 'bosluk'
CHOICES = 5
PUNCTUATION = '.,;:!?"\'()[]…“”‘’«»-–—'
run = ExerciseRun(EXERCISE, 'bosluk_bp', title='Boşluk Doldurma',
                  levels={'kolay': 'Kolay', 'zor': 'Zor'})


def pick_word(sentence):
    """Pick a random word to hide.

    Returns the word without its punctuation, and the text before and after it. None if no word fits.
    """
    tokens = sentence.split()
    candidates = []
    for position, token in enumerate(tokens):
        word = token.strip(PUNCTUATION)
        if word.isalpha() and len(word) > 1:
            candidates.append((position, word))
    if not candidates:
        return None
    position, word = random.choice(candidates)
    start, end = tokens[position].split(word, 1)
    return word, ' '.join(tokens[:position] + [start]), ' '.join([end] + tokens[position + 1:])


def split_word(word, level, is_first_half_hidden):
    """Return the part to show before the gap, the part to hide, and the part to show after it"""
    if level == 'zor':
        return '', word, ''
    half = len(word) // 2
    if is_first_half_hidden:
        return '', word[:half], word[half:]
    return word[:half], word[half:], ''


@bosluk_bp.route('/')
@login_required
def index():
    level = run.choose_level()
    if run.is_over():
        return run.finish()
    # The first sentence is the item. The others only give wrong choices.
    entries = [get_random_sentence(level) for _ in range(CHOICES)]
    sentences = [entry['sentence'] for entry in entries if entry]
    picks = [(sentence, pick) for sentence in sentences if (pick := pick_word(sentence))]
    if not picks:
        return run.unavailable()

    is_first_half_hidden = random.choice([True, False])
    sentence, (word, before, after) = picks[0]
    word_start, hidden, word_end = split_word(word, level, is_first_half_hidden)
    # Two sentences can hide the same word, so repeats are dropped
    choices = list(dict.fromkeys(
        turkish_lower(split_word(pick[0], level, is_first_half_hidden)[1]) for _, pick in picks))
    random.shuffle(choices)

    run.open_item(turkish_lower(word), data={'sentence': sentence})
    session['bosluk_right_choice'] = turkish_lower(hidden)
    return run.render('bosluk.html', before=before + word_start, after=word_end + after, choices=choices)


@bosluk_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    """Check and save the tapped choice"""
    item = current_item(EXERCISE)
    choice = sent_text()
    if not item or not choice:
        abort(400)
    is_right = choice == session['bosluk_right_choice']
    record_choice(EXERCISE, choice, is_right)
    if not is_right:
        return jsonify({'is_right': False, 'message': MESSAGES[WRONG]})
    return jsonify({'is_right': True, 'message': f"{MESSAGES[RIGHT]} {item['expected']}",
                    'sentence': item['data']['sentence']})


@bosluk_bp.route('/listen')
@login_required
def listen():
    # The sound gives the word away
    if not is_solved(EXERCISE):
        abort(404)
    return read_aloud(current_item(EXERCISE)['data']['sentence'])
