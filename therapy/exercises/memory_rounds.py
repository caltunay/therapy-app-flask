"""What the number and picture memory games share: levels, rounds and the screen.

A round has two pages. The patient first looks at the set, then taps Hazırım and finds it
among the choices. A card is a dict with a key, a name and, for pictures, an image_url.
"""
from flask import jsonify, redirect, session

from therapy.practice.answers import record_round_tap
from therapy.practice.exercise_run import ExerciseRun

ROUNDS = 3
# How many cards to remember. The patient picks them out of twice as many.
SET_SIZES = {'Kolay': 2, 'Orta': 3, 'Zor': 4, 'Cok Zor': 5}
LEVELS = {'Kolay': 'Kolay', 'Orta': 'Orta', 'Zor': 'Zor', 'Cok Zor': 'Çok Zor'}


class MemoryGame(ExerciseRun):
    def __init__(self, exercise, blueprint, title, look_heading, set_key, choices_key):
        super().__init__(exercise, blueprint, title, LEVELS, item_count=ROUNDS, number_name='round',
                         session_keys=[set_key, choices_key])
        self.set_key = set_key
        self.choices_key = choices_key
        self.look_heading = look_heading
        self.found_key = f'found_{exercise}'

    def choose_set_size(self):
        """Take the level from the address, or the patient's own. Returns how many cards to remember."""
        return SET_SIZES[self.choose_level()]

    def start_round(self, things, cards):
        """Remember the new round and show its set. things are what the game keeps of the cards."""
        self.open_item(', '.join(card['name'] for card in cards))
        session[self.set_key] = things
        session.pop(self.choices_key, None)
        return self.show_set(cards)

    def show_set(self, cards):
        return self._show('index', cards)

    def is_current_round(self):
        """False when the patient went back to a round whose set is gone"""
        if self.reopen():
            return True
        return self.asked_number() == session.get(self.number_key) and not self.is_over()

    def restart_round(self):
        return redirect(self.url('index', round=self.asked_number()))

    def show_choices(self, cards, choices):
        # Every card is back on screen, so none counts as found
        session[self.found_key] = []
        return self._show('play', cards, choices)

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

    def _show(self, page, cards, choices=None):
        return self.render(
            'memory_game.html', page=page, look_heading=self.look_heading, cards=cards, choices=choices,
            play_url=self.url('play', round=session[self.number_key]), check_url=self.url('check'))
