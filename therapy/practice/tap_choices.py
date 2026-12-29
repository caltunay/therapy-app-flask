"""Exercises where the patient taps one of a few choices. The page is static/tap-choices.js.

The exercise opens its item with data={'choices': [...]}, in the order on screen. The page sends the
place of the tapped choice, never its text.
"""
from flask import abort, jsonify

from therapy.practice.answers import MESSAGES, RIGHT, WRONG, current_item, record_choice, sent_text

# After this many wrong taps the app shows the right choice
WRONG_TAPS = 2


def reply_to_tap(exercise):
    """Check and save a tap. The reply holds the right choice only when the item is over."""
    item = current_item(exercise)
    choice = choice_at(exercise, sent_text())
    tapped = item.setdefault('tapped', [])
    # The same choice sent twice is one try, and nothing counts after the item is over
    if choice not in tapped and not is_over(exercise):
        tapped.append(choice)
        is_right = choice == item['expected']
        record_choice(exercise, ', '.join(tapped), is_right,
                      is_done=is_right or len(tapped) == WRONG_TAPS)
    if not is_over(exercise):
        return jsonify({'is_over': False, 'message': MESSAGES[WRONG]})
    return jsonify(over_reply(exercise))


def over_reply(exercise):
    """What the page shows once the item is over"""
    item = current_item(exercise)
    is_right = item['result'] == RIGHT
    return {
        'is_over': True,
        'is_right': is_right,
        'message': f"{MESSAGES[RIGHT] if is_right else 'Doğrusu bu:'} {item['expected']}",
        'right_place': item['data']['choices'].index(item['expected']),
    }


def wrong_places(exercise):
    """The places of the wrong choices already tapped"""
    item = current_item(exercise)
    return [item['data']['choices'].index(choice) for choice in item.get('tapped', [])
            if choice != item['expected']]


def choice_at(exercise, place):
    """The choice at this place on screen, which comes from the page as text"""
    item = current_item(exercise)
    choices = (item['data'] or {}).get('choices', []) if item else []
    if not place.isdecimal() or int(place) >= len(choices):
        abort(400)
    return choices[int(place)]


def is_over(exercise):
    """True once the patient found the right choice, or the app showed it"""
    item = current_item(exercise)
    return bool(item) and (item['result'] == RIGHT or len(item.get('tapped', [])) >= WRONG_TAPS)
