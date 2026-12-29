import random

from flask import Blueprint, abort, request, session

from therapy.exercises.memory_rounds import MemoryGame
from therapy.services.auth_service import login_required

memory_bp = Blueprint('memory_bp', __name__, url_prefix='/memory')

NUMBERS = range(0, 101)
game = MemoryGame('memory', 'memory_bp', title='Hafıza Çalışması',
                  look_heading='Sayıları aklında tut',
                  set_key='original_numbers', choices_key='number_choices')


def to_cards(numbers):
    return [{'key': number, 'name': str(number)} for number in numbers]


@memory_bp.route('/')
@login_required
def index():
    if game.reopen():
        return game.show_set(to_cards(session['original_numbers']))
    if instead := game.instead_of_item():
        return instead
    set_size = game.choose_set_size()
    numbers = random.sample(NUMBERS, set_size)
    return game.start_round(numbers, to_cards(numbers))


@memory_bp.route('/play')
@login_required
def play():
    if not game.is_current_round():
        return game.restart_round()
    numbers = session['original_numbers']
    if 'number_choices' not in session:
        others = [number for number in NUMBERS if number not in numbers]
        choices = numbers + random.sample(others, len(numbers))
        random.shuffle(choices)
        session['number_choices'] = choices
    return game.show_choices(to_cards(numbers), to_cards(session['number_choices']))


@memory_bp.route('/check', methods=['POST'])
@login_required
def check():
    number = request.form.get('key', type=int)
    if number is None or 'original_numbers' not in session:
        abort(400)
    return game.check(number, number, session['original_numbers'])
