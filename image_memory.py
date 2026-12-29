import random

from flask import Blueprint, abort, request, session

from background import start
from auth_service import login_required
from data_services import get_image_url, get_random_entry
from memory_rounds import MemoryGame

image_memory_bp = Blueprint('image_memory_bp', __name__, url_prefix='/image_memory')

NO_PICTURES = ('Resimler yüklenemedi. Lütfen tekrar deneyin.', 503)
game = MemoryGame('image_memory', 'image_memory_bp', title='Resim Hafızası',
                  look_heading='Resimleri aklında tut')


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
    if instead := game.instead_of_item():
        return instead
    set_size = game.choose_set_size()
    pictures = add_pictures([], set_size)
    if pictures is None:
        return NO_PICTURES
    session['original_images'] = pictures
    return game.start_round(to_cards(pictures))


@image_memory_bp.route('/play')
@login_required
def play():
    if not game.is_current_round():
        return game.restart_round()
    pictures = session['original_images']
    choices = add_pictures(pictures, len(pictures) * 2)
    if choices is None:
        return NO_PICTURES
    random.shuffle(choices)
    session['image_choices'] = {picture['s3_key']: picture['tr_word'] for picture in choices}
    return game.show_choices(to_cards(pictures), to_cards(choices))


@image_memory_bp.route('/check', methods=['POST'])
@login_required
def check():
    key = request.form.get('key')
    word = session.get('image_choices', {}).get(key)
    if word is None or 'original_images' not in session:
        abort(400)
    return game.check(key, word, [picture['s3_key'] for picture in session['original_images']])
