import random

from flask import Blueprint, abort, redirect, request, session, url_for

from auth_service import login_required
from memory_rounds import MemoryGame

memory_bp = Blueprint('memory_bp', __name__, url_prefix='/memory')

NUMBERS = range(0, 101)
game = MemoryGame('memory', 'memory_bp', title='Hafıza Çalışması',
                  look_question='Sayıları aklında tut', level_key='difficulty')


def to_cards(numbers):
    return [{'key': number, 'name': str(number)} for number in numbers]


@memory_bp.route('/')
@login_required
def index():
    set_size = game.set_size()
    if game.is_over():
        return game.start_round([])
    session['original_numbers'] = random.sample(NUMBERS, set_size)
    return game.start_round(to_cards(session['original_numbers']))


@memory_bp.route('/play')
@login_required
def play():
    if 'original_numbers' not in session or 'difficulty' not in session:
        return redirect(url_for('memory_bp.index'))
    numbers = session['original_numbers']
    others = [number for number in NUMBERS if number not in numbers]
    choices = numbers + random.sample(others, len(numbers))
    random.shuffle(choices)
    return game.show_choices(to_cards(numbers), to_cards(choices))


@memory_bp.route('/check', methods=['POST'])
@login_required
def check():
    number = request.form.get('key', type=int)
    if number is None or 'original_numbers' not in session:
        abort(400)
    return game.check(number, number, session['original_numbers'])
