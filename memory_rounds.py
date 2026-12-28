"""What the number and picture memory games share: levels, rounds and the screen.

A round has two pages. The patient first looks at the set, then taps Hazırım and finds it
among the choices. A card is a dict with a key, a name and, for pictures, an image_url.
"""
from flask import jsonify, redirect, render_template, request, session, url_for

from answers import record_round_tap, start_item

ROUNDS = 3
# How many cards to remember. The patient picks them out of twice as many.
SET_SIZES = {'Kolay': 2, 'Orta': 3, 'Zor': 4, 'Cok Zor': 5}
LEVEL_NAMES = {'Cok Zor': 'Çok Zor'}
DEFAULT_LEVEL = 'Kolay'


class MemoryGame:
    def __init__(self, exercise, blueprint, title, look_heading, level_key):
        self.exercise = exercise
        self.blueprint = blueprint
        self.title = title
        self.look_heading = look_heading
        self.level_key = level_key
        self.round_key = f'round_{exercise}'
        self.found_key = f'found_{exercise}'

    def choose_level(self):
        """Take the level from the address, or keep the last one. Returns how many cards to remember."""
        level = request.args.get('level', session.get(self.level_key))
        session[self.level_key] = level if level in SET_SIZES else DEFAULT_LEVEL
        return SET_SIZES[session[self.level_key]]

    def is_over(self):
        return self._asked_round() > ROUNDS

    def finish(self):
        self._open_round('')
        return render_template('exercise_done.html', title=self.title, again_url=self._url('index'),
                               item_number=ROUNDS + 1, item_count=ROUNDS)

    def start_round(self, cards):
        """Remember the new round and show its set"""
        self._open_round(', '.join(card['name'] for card in cards))
        return self._show(cards)

    def is_current_round(self):
        """False when the patient went back to a round whose set is gone"""
        return self._asked_round() == session.get(self.round_key) and not self.is_over()

    def restart_round(self):
        return redirect(self._url('index', round=self._asked_round()))

    def _open_round(self, expected):
        round_number = self._asked_round()
        # Loading the same round again is not a skip
        asked_for_next = round_number == session.get(self.round_key, 0) + 1 and round_number > 1
        session[self.round_key] = round_number
        start_item(self.exercise, expected, session[self.level_key], asked_for_next=asked_for_next)

    def show_choices(self, cards, choices):
        # Every card is back on screen, so none counts as found
        session[self.found_key] = []
        return self._show(cards, choices)

    def check(self, key, name, set_keys):
        """Save one tap and tell the page if it was right"""
        is_right = key in set_keys
        found = session.get(self.found_key, [])
        if is_right and key not in found:
            found = found + [key]
            session[self.found_key] = found
        all_found = set(found) == set(set_keys)
        record_round_tap(self.exercise, name, is_right, all_found, set_size=len(set_keys))
        return jsonify({
            'is_right': is_right,
            'all_found': all_found,
            'place': set_keys.index(key) if is_right else None,
        })

    def _asked_round(self):
        return max(request.args.get('round', 1, type=int), 1)

    def _url(self, page, **params):
        return url_for(f'{self.blueprint}.{page}', **params)

    def _show(self, cards, choices=None):
        round_number = session[self.round_key]
        options = [{'label': LEVEL_NAMES.get(level, level), 'url': self._url('index', level=level),
                    'is_current': level == session[self.level_key]}
                   for level in SET_SIZES]
        return render_template(
            'memory_game.html', title=self.title, look_heading=self.look_heading,
            cards=cards, choices=choices, options=options,
            item_number=round_number, item_count=ROUNDS,
            play_url=self._url('play', round=round_number), check_url=self._url('check'),
            next_url=self._url('index', round=round_number + 1))
