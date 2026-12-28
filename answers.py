"""Score each try and save one answer per item.

An item lives in the login session from the moment it is shown. Its row in Supabase is
written on the first try and updated on every later one, so nothing is lost if the patient
closes the page. An item nobody tried is saved as skipped when the patient asks for the next.
"""
import os
import uuid

import requests
from flask import Blueprint, jsonify, request, session
from Levenshtein import distance as levenshtein_distance

from auth_service import login_required
from text_utils import normalize, turkish_lower

answers_bp = Blueprint('answers', __name__, url_prefix='/answers')

SUPABASE_ANON_PUBLIC_KEY = os.getenv('SUPABASE_ANON_PUBLIC_KEY')
SUPABASE_PROJECT_URL = os.getenv('SUPABASE_PROJECT_URL')
ANSWER_TABLE = 'user_exercise_engagement'

RIGHT = 'right'
CLOSE = 'close'
WRONG = 'wrong'
SKIPPED = 'skipped'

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


def feedback(score, result):
    """The message shown after a typed or spoken try"""
    if result == RIGHT:
        return '🎉 Harika! Doğru cevap!'
    if result == CLOSE:
        return '👍 Çok yakın! Neredeyse oldu!'
    if score >= 60:
        return '👌 Güzel! Doğru yoldasınız!'
    return '💪 Harika bir başlangıç! Tekrar deneyin!'


def start_item(exercise, expected, level=None, asked_for_next=False, data=None):
    """Remember the item now on screen.

    asked_for_next says the patient left the previous item by asking for another one. Without
    a try, that item is saved as skipped. Changing the level does not count as skipping.
    Some exercises have word and sentence modes instead of levels, and those are saved as the level.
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
        }


def record_text(exercise, expected, try_text):
    """Score and save a typed or spoken try. Returns the score and result of this try."""
    score, result = score_text(expected, try_text)
    _record_try(exercise, session.get(_key(exercise)), try_text, score, result)
    return score, result


def record_choice(exercise, try_text, is_right):
    """Save a tap where one choice is right"""
    item = session.get(_key(exercise))
    _record_try(exercise, item, try_text, 100 if is_right else 0, RIGHT if is_right else WRONG)


def record_round_tap(exercise, try_text, is_right, all_found, set_size):
    """Save a tap in a memory round. Right means the whole set was found with no wrong tap.

    The score is the share of right taps, and items not found yet count against it.
    """
    item = session.get(_key(exercise))
    if not item:
        return
    right_taps = item.get('right_taps', 0) + int(is_right)
    item['right_taps'] = right_taps
    tries = item['tries'] + 1
    result = RIGHT if all_found and right_taps == tries else WRONG
    texts = f"{item['try_text']}, {try_text}" if item['try_text'] else str(try_text)
    _record_try(exercise, item, texts, int(right_taps * 100 / max(tries, set_size)), result)


def record_hint(exercise):
    """Count a hint on the item now on screen. Hints after the right answer do not count."""
    item = session.get(_key(exercise))
    if not item or item['result'] == RIGHT:
        return
    item['hints'] += 1
    session.modified = True
    if item['tries']:
        _save(exercise, item)


@answers_bp.route('/listened', methods=['POST'])
@login_required
def listened():
    """Count hearing the answer read aloud as a hint.

    Kept apart from the audio request. That one takes seconds, and its late reply would
    overwrite the session cookie of any try made in the meantime.
    """
    record_hint((request.get_json(silent=True) or {}).get('exercise'))
    return jsonify({'success': True})


def _key(exercise):
    return f'item_{exercise}'


def _record_try(exercise, item, try_text, score, result):
    # Practising again after the right answer does not change it
    if not item or item['result'] == RIGHT:
        return
    item['try_text'] = str(try_text)[:MAX_TRY_LENGTH]
    item['score'] = score
    item['result'] = result
    item['tries'] += 1
    session.modified = True
    _save(exercise, item)


def _save(exercise, item):
    """Write the answer to Supabase as the logged-in user. A failure never stops the exercise."""
    # A skip must never replace a try that is already saved
    on_duplicate = 'merge' if item['tries'] else 'ignore'
    try:
        response = requests.post(
            f'{SUPABASE_PROJECT_URL}/rest/v1/{ANSWER_TABLE}?on_conflict=id',
            headers={
                'apikey': SUPABASE_ANON_PUBLIC_KEY,
                'Authorization': f"Bearer {session['access_token']}",
                'Prefer': f'resolution={on_duplicate}-duplicates,return=minimal',
            },
            json={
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
            },
            timeout=5)
        response.raise_for_status()
    except requests.RequestException as e:
        # Only the error type: the full message can hold personal data
        print(f'Answer not saved: {type(e).__name__} {getattr(e.response, "status_code", "")}')
