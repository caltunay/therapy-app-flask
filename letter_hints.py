"""The hint in the typing exercises: show one more random letter of the word"""
import random

from flask import abort, jsonify

from answers import current_item, is_solved, record_hint


def show_next_letter(exercise):
    item = current_item(exercise)
    if not item or is_solved(exercise):
        abort(400)
    word = item['expected']
    shown = item.setdefault('shown_letters', [])
    hidden = [i for i, char in enumerate(word) if char.isalpha() and i not in shown]
    if hidden:
        shown.append(hidden.pop(random.randrange(len(hidden))))
        record_hint(exercise)
    letters = ''.join('_' if i in hidden else char for i, char in enumerate(word))
    return jsonify({'letters': letters, 'has_more': bool(hidden)})
