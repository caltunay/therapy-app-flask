import random

from flask import Blueprint, abort, redirect, request, session, url_for

from auth_service import login_required
from data_services import get_image_url, get_random_entry
from memory_rounds import MemoryGame

image_memory_bp = Blueprint('image_memory_bp', __name__, url_prefix='/image_memory')

NO_PICTURES = ('Resimler yüklenemedi. Lütfen tekrar deneyin.', 503)
game = MemoryGame('image_memory', 'image_memory_bp', title='Resim Hafızası',
                  look_question='Resimleri aklında tut', level_key='image_difficulty')


def add_pictures(pictures, count):
    """Return the pictures plus random new ones, count in total. None if one cannot be loaded."""
    pictures = list(pictures)
    while len(pictures) < count:
        entry = get_random_entry()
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
    set_size = game.set_size()
    if game.is_over():
        return game.start_round([])
    pictures = add_pictures([], set_size)
    if pictures is None:
        return NO_PICTURES
    session['original_images'] = pictures
    return game.start_round(to_cards(pictures))


@image_memory_bp.route('/play')
@login_required
def play():
    if 'original_images' not in session or 'image_difficulty' not in session:
        return redirect(url_for('image_memory_bp.index'))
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
