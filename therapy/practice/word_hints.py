"""Step-by-step hints in the word finding exercises: meaning, first syllable, full word.
For a family photo the relation takes the place of the meaning.

The hints are kept with the item on screen, and one button on the page asks for the next.
See templates/typing_exercise.html and static/word-hints.js for the page.
"""
from flask import abort, jsonify, request

from therapy.practice.answers import count_hints, current_item, is_solved
from therapy.services.read_aloud import read_aloud

NAMES = {'meaning': 'Anlamı', 'relation': 'Yakınlığı', 'syllable': 'İlk hecesi', 'word': 'Kelime',
         'first_word': 'İlk kelime', 'phrase': 'Tamamı'}
# These show only the start, so dots follow
STARTS = {'syllable', 'first_word'}

VOWELS = set('aeıioöuüâîûAEIİOÖUÜÂÎÛ')
# After another consonant these pairs stay together: kon-trol, not kont-rol
OPENING_PAIRS = {first + second for first in 'bcdfgkpt' for second in 'lr'}


def first_syllable(text):
    """The first syllable of the first word: 'Şem' for 'Şemsiye', 'Çay' for 'Çay Bardağı'"""
    word = text.split()[0]
    vowels = [i for i, char in enumerate(word) if char in VOWELS]
    if len(vowels) < 2:
        return word
    first, second = vowels[:2]
    between = second - first - 1
    if between < 2:
        # a-ra-ba and sa-at
        return word[:first + 1]
    opens_with_two = between > 2 and word[second - 2:second].lower() in OPENING_PAIRS
    return word[:second - (2 if opens_with_two else 1)]


def hints_for(word, meaning=None, syllable=None, relation=None):
    """The hints for a word, in order.

    Leave meaning out when the exercise already shows it. A word that is one syllable long
    skips the second one, because the syllable would already be the full word.
    """
    syllable = syllable or first_syllable(word)
    hints = [{'kind': 'meaning', 'text': meaning}] if meaning else []
    if relation:
        hints.append({'kind': 'relation', 'text': relation})
    if syllable != word:
        hints.append({'kind': 'syllable', 'text': syllable})
    return hints + [{'kind': 'word', 'text': word}]


def phrase_hints(phrase):
    """The hints for something to say: the first word, then all of it. One word starts at its first syllable."""
    words = phrase.rstrip('.?!').split()
    if len(words) == 1:
        return hints_for(words[0])
    return [{'kind': 'first_word', 'text': words[0].rstrip(',')}, {'kind': 'phrase', 'text': phrase}]


def next_hint(exercise):
    """What the hint button offers now: number, kind and name. None if there is nothing left."""
    item = current_item(exercise)
    return _offer(item, item['hints'] + 1) if item else None


def show_hint(exercise):
    """Reply with the hint the page asked for, count it, and say what comes after it"""
    item, number, _ = _asked_hint(exercise)
    if is_solved(exercise):
        abort(400)
    count_hints(exercise, number)
    return jsonify({**_shown(item, number), 'next': _offer(item, number + 1)})


def hints_so_far(exercise):
    """The hints the patient has already seen on the item on screen"""
    item = current_item(exercise)
    return [_shown(item, number) for number in range(1, item['hints'] + 1)]


def _shown(item, number):
    """A hint with its text, as the page shows it"""
    hint = item['hint_list'][number - 1]
    text = hint['text'] + '...' if hint['kind'] in STARTS else hint['text']
    return {**_offer(item, number), 'text': text}


def read_hint(exercise):
    """Reply with the asked hint as sound.

    Does not check that the hint was shown: the page asks for both at once, so the sound can
    start on the tap itself. iPhones block sounds that start later.
    """
    _, _, hint = _asked_hint(exercise)
    return read_aloud(hint['text'])


def _asked_hint(exercise):
    item = current_item(exercise)
    number = request.args.get('number', 0, type=int)
    hints = item.get('hint_list', []) if item else []
    if not 1 <= number <= len(hints):
        abort(400)
    return item, number, hints[number - 1]


def _offer(item, number):
    hints = item.get('hint_list', [])
    if number > len(hints):
        return None
    kind = hints[number - 1]['kind']
    return {'number': number, 'kind': kind, 'name': NAMES[kind]}
