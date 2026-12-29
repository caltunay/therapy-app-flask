"""Score each try and save one answer per item.

An item lives in the login session from the moment it is shown. Its row in Supabase is
written on the first try and updated on every later one, so nothing is lost if the patient
closes the page. An item nobody tried is saved as skipped when the patient asks for the next.
"""
import uuid
from datetime import datetime

import requests
from flask import abort, jsonify, request, session
from Levenshtein import distance as levenshtein_distance

from therapy.practice.daily_session import TURKISH_TIME, finish_item, miss_item
from therapy.services.supabase_rest import http, patient_headers, table_url
from therapy.shared.background import start_save
from therapy.shared.text_utils import normalize, turkish_lower

ANSWER_TABLE = 'user_exercise_engagement'

RIGHT = 'right'
CLOSE = 'close'
WRONG = 'wrong'
SKIPPED = 'skipped'

# Shown after a try. None of them gives the word away.
MESSAGES = {
    RIGHT: 'Doğru!',
    CLOSE: 'Çok yakın. Bir daha dene.',
    WRONG: 'Henüz değil. Bir daha dene.',
}

CLOSE_SCORE = 75
# The login session is a cookie of about 4 KB, so a long text cannot be kept whole
MAX_TRY_LENGTH = 300


def score_text(expected, try_text):
    """Compare two texts. Returns the letter match from 0 to 100, and the result."""
    expected = normalize(expected)
    try_text = normalize(try_text)
    if expected and expected == try_text:
        return 100, RIGHT
    longest = max(len(expected), len(try_text), 1)
    # Rounded down, so only an exact match can show 100
    score = int((longest - levenshtein_distance(expected, try_text)) * 100 / longest)
    return score, CLOSE if score >= CLOSE_SCORE else WRONG


def start_item(exercise, expected, level=None, asked_for_next=False, data=None, hints=None,
               accepted=None, step_item=None):
    """Remember the item now on screen.

    asked_for_next says the patient left the previous item by asking for another one. Without
    a try, that item is saved as skipped. Changing the level does not count as skipping.
    Some exercises have word and sentence modes instead of levels, and those are saved as the level.
    hints are the ones on offer, in order, from word_hints.hints_for.
    accepted are other words that count as right, because they mean the same.
    step_item is the item's number if it belongs to a step of the daily session.
    """
    level = turkish_lower(level) if level else None
    previous = session.pop(_key(exercise), None)
    if previous and asked_for_next and not previous['tries'] and previous['level'] == level:
        _save(exercise, previous)
    if expected:
        session[_key(exercise)] = {
            'id': str(uuid.uuid4()),
            'expected': expected,
            'level': level,
            'data': data,
            'result': SKIPPED,
            'score': 0,
            'try_text': '',
            'tries': 0,
            'hints': 0,
            'hint_list': hints or [],
            'accepted': accepted or [],
            'step_item': step_item,
        }


def current_item(exercise):
    """The item now on screen, or None"""
    return session.get(_key(exercise))


def is_solved(exercise):
    item = current_item(exercise)
    return bool(item) and item['result'] == RIGHT


def sent_text():
    """The typed text or tapped choice in a JSON request, or an empty string"""
    body = request.get_json(silent=True)
    text = body.get('text') if isinstance(body, dict) else None
    return text.strip() if isinstance(text, str) else ''


def reply_to_text(exercise, try_text, simplify=str, **extra):
    """Score and save a typed or spoken try, and tell the page. Only a right reply holds the word.

    simplify changes both texts before they are compared, to ignore differences that do not matter.
    """
    item = current_item(exercise)
    if not item or not try_text:
        abort(400)
    # The best match counts. A full match always has the highest score.
    score, result = max(score_text(simplify(word), simplify(try_text))
                        for word in [item['expected'], *item.get('accepted', [])])
    # Saying the word on screen again is not close, even if its opposite looks like it: binmek, inmek
    if result == CLOSE and normalize(try_text) == normalize((item['data'] or {}).get('word', '')):
        score, result = 0, WRONG
    _record_try(exercise, item, try_text, score, result)
    if result != RIGHT:
        miss_item(exercise, item)
    if result == RIGHT:
        return jsonify({**right_reply(exercise), **extra})
    return jsonify({'is_right': False, 'message': MESSAGES[result], **extra})


def right_reply(exercise):
    """What the page shows once a text is right"""
    return {'is_right': True, 'message': MESSAGES[RIGHT], 'answer': current_item(exercise)['expected']}


def record_choice(exercise, try_text, is_right, is_done=False):
    """Save a tap where one choice is right. is_done ends the item even if the tap is wrong."""
    item = current_item(exercise)
    _record_try(exercise, item, try_text, 100 if is_right else 0, RIGHT if is_right else WRONG,
                is_done=is_done)
    if not is_right:
        miss_item(exercise, item)


def record_round_tap(exercise, try_text, is_right, all_found, set_size):
    """Save a tap in a memory round. Right means the whole set was found with no wrong tap.

    The score is the share of right taps, and items not found yet count against it.
    """
    item = current_item(exercise)
    if not item:
        return
    right_taps = item.get('right_taps', 0) + int(is_right)
    item['right_taps'] = right_taps
    tries = item['tries'] + 1
    result = RIGHT if all_found and right_taps == tries else WRONG
    texts = f"{item['try_text']}, {try_text}" if item['try_text'] else str(try_text)
    _record_try(exercise, item, texts, int(right_taps * 100 / max(tries, set_size)), result,
                is_done=all_found)
    if not is_right:
        miss_item(exercise, item)


def count_hints(exercise, number):
    """Remember that the patient has seen this many hints. Hints after the right answer do not count."""
    item = current_item(exercise)
    if not item or item['result'] == RIGHT or number <= item['hints']:
        return
    item['hints'] = number
    session.modified = True
    miss_item(exercise, item)
    if item['tries']:
        _save(exercise, item)


def tries_today(exercise):
    """How many tries the patient made since midnight in Turkey. 0 if it cannot be loaded."""
    midnight = datetime.now(TURKISH_TIME).replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        response = http.get(
            table_url(ANSWER_TABLE),
            headers=patient_headers(),
            params={
                'select': 'tries',
                'user_id': f"eq.{session['user_id']}",
                'exercise_name': f'eq.{exercise}',
                'timestamp': f'gte.{midnight.isoformat()}',
            },
            timeout=5)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f'Tries not counted: {type(e).__name__} {getattr(e.response, "status_code", "")}')
        return 0
    return sum(row['tries'] for row in response.json())


def _key(exercise):
    return f'item_{exercise}'


def _record_try(exercise, item, try_text, score, result, is_done=False):
    # Practising again after the right answer does not change it
    if not item or item['result'] == RIGHT:
        return
    item['try_text'] = str(try_text)[:MAX_TRY_LENGTH]
    item['score'] = score
    item['result'] = result
    item['tries'] += 1
    session.modified = True
    _save(exercise, item)
    if is_done or result == RIGHT:
        finish_item(exercise, item)


def _save(exercise, item):
    """Write the answer to Supabase as the logged-in user, while the rest of the request goes on"""
    # A skip must never replace a try that is already saved
    on_duplicate = 'merge' if item['tries'] else 'ignore'
    start_save(
        _send_answer,
        {**patient_headers(), 'Prefer': f'resolution={on_duplicate}-duplicates,return=minimal'},
        {
            'id': item['id'],
            'user_id': session['user_id'],
            'exercise_name': exercise,
            'to_be_guessed': item['expected'],
            'user_guess': item['try_text'],
            'result': item['result'],
            'score': item['score'],
            'tries': item['tries'],
            'hints_used': item['hints'],
            'level': item['level'],
            'exercise_data': item['data'],
        })


def _send_answer(headers, row):
    """A failure never stops the exercise"""
    try:
        response = http.post(f'{table_url(ANSWER_TABLE)}?on_conflict=id', headers=headers, json=row, timeout=5)
        response.raise_for_status()
    except requests.RequestException as e:
        # Only the error type: the full message can hold personal data
        print(f'Answer not saved: {type(e).__name__} {getattr(e.response, "status_code", "")}')
