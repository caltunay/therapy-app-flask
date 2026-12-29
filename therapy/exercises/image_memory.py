import random

from flask import Blueprint, abort, request, session

from therapy.exercises.memory_rounds import MemoryGame
from therapy.services.auth_service import login_required
from therapy.services.data_services import get_random_entry
from therapy.services.storage import get_image_url
from therapy.shared.background import start

image_memory_bp = Blueprint('image_memory_bp', __name__, url_prefix='/image_memory')

NO_PICTURES = ('Resimler yüklenemedi. Lütfen tekrar deneyin.', 503)
game = MemoryGame('image_memory', 'image_memory_bp', title='Resim Hafızası',
                  look_heading='Resimleri aklında tut',
                  set_key='original_images', choices_key='picture_choices')


def add_pictures(pictures, count):
    """Return the pictures plus random new ones, count in total. None if one cannot be loaded."""
    pictures = list(pictures)
    while len(pictures) < count:
        # All at once. A picture that came twice is replaced in the next turn.
        asked = [start(get_random_entry) for _ in range(count - len(pictures))]
        for entry in [future.result() for future in asked]:
            if not entry:
                return None
            if all(entry['s3_key'] != picture['s3_key'] for picture in pictures):
                pictures.append({'s3_key': entry['s3_key'], 'tr_word': entry['tr_word']})
    return pictures


def to_cards(pictures):
    return [{'key': picture['s3_key'], 'name': picture['tr_word'],
             'image_url': get_image_url(picture['s3_key'])} for picture in pictures]


@image_memory_bp.route('/')
@login_required
def index():
    if game.reopen():
        return game.show_set(to_cards(session['original_images']))
    if instead := game.instead_of_item():
        return instead
    set_size = game.choose_set_size()
    pictures = add_pictures([], set_size)
    if pictures is None:
        return NO_PICTURES
    return game.start_round(pictures, to_cards(pictures))


@image_memory_bp.route('/play')
@login_required
def play():
    if not game.is_current_round():
        return game.restart_round()
    pictures = session['original_images']
    if 'picture_choices' not in session:
        choices = add_pictures(pictures, len(pictures) * 2)
        if choices is None:
            return NO_PICTURES
        random.shuffle(choices)
        session['picture_choices'] = choices
    return game.show_choices(to_cards(pictures), to_cards(session['picture_choices']))


@image_memory_bp.route('/check', methods=['POST'])
@login_required
def check():
    key = request.form.get('key')
    word = next((picture['tr_word'] for picture in session.get('picture_choices', [])
                 if picture['s3_key'] == key), None)
    if word is None or 'original_images' not in session:
        abort(400)
    return game.check(key, word, [picture['s3_key'] for picture in session['original_images']])
