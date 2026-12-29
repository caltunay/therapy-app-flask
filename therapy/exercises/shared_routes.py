"""Addresses that many exercises have in the same form: the next hint, its sound, and the answer read aloud."""
from flask import abort

from therapy.practice.answers import current_item
from therapy.practice.tap_choices import is_over
from therapy.practice.word_hints import read_hint, show_hint
from therapy.services.auth_service import login_required
from therapy.services.read_aloud import read_aloud


def add_hint_routes(blueprint, exercise):
    @blueprint.route('/hint', methods=['POST'])
    @login_required
    def hint():
        return show_hint(exercise)

    @blueprint.route('/listen-hint')
    @login_required
    def listen_hint():
        return read_hint(exercise)


def add_listen_route(blueprint, exercise, gives_answer_away):
    """Read the expected answer aloud. If that gives it away, only once the item is over."""
    @blueprint.route('/listen')
    @login_required
    def listen():
        item = current_item(exercise)
        if not item or (gives_answer_away and not is_over(exercise)):
            abort(404)
        return read_aloud(item['expected'])
