"""The Ailem page: photos of people and pets the patient knows, each with a name and a relation."""
from flask import Blueprint, redirect, render_template, request, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from therapy.services.auth_service import login_required
from therapy.services.family_photo_store import (
    MAX_SIDE, OTHER, STORAGE_ERRORS, clean_photo, delete_photo, load_photos, log_failure, photo_url,
    save_photo
)
from therapy.shared.text_utils import normalize

family_photos_bp = Blueprint('family_photos', __name__, url_prefix='/ailem')

MAX_PHOTOS = 20
MAX_NAME_LENGTH = 30
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
RELATIONS = [
    'Eşim', 'Kızım', 'Oğlum', 'Torunum', 'Annem', 'Babam', 'Ablam', 'Abim', 'Kardeşim', 'Gelinim',
    'Damadım', 'Yeğenim', 'Kuzenim', 'Teyzem', 'Halam', 'Amcam', 'Dayım', 'Arkadaşım', 'Komşum',
    'Bakıcım', 'Kedim', 'Köpeğim', 'Kuşum', OTHER,
]

NOT_SAVED_ERROR = 'Fotoğraf kaydedilemedi. Biraz sonra bir daha deneyin.'
NOT_DELETED_ERROR = 'Fotoğraf silinemedi. Biraz sonra bir daha deneyin.'


@family_photos_bp.route('/')
@login_required
def index():
    return show_page()


@family_photos_bp.route('/', methods=['POST'])
@login_required
def add():
    request.max_content_length = MAX_UPLOAD_BYTES
    try:
        upload = request.files.get('photo')
    except RequestEntityTooLarge:
        return show_page('Bu fotoğraf çok büyük. Başka bir fotoğraf seçin.')
    name = ' '.join(request.form.get('name', '').split())
    relation = request.form.get('relation')
    photos = load_photos()
    if photos is None:
        return show_page(NOT_SAVED_ERROR, request.form)
    if len(photos) >= MAX_PHOTOS:
        return show_page()
    if not normalize(name) or len(name) > MAX_NAME_LENGTH:
        return show_page('İsmi yazın.', request.form)
    # Two photos with one name would both be right in Yakınımı Bul
    if normalize(name) in [normalize(photo['name']) for photo in photos]:
        return show_page(f'{name} zaten var. İki kişinin adı aynıysa "Ali Dede" gibi yazın.', request.form)
    if relation not in RELATIONS:
        return show_page('Yakınlığını seçin.', request.form)
    picture = clean_photo(upload) if upload else None
    if not picture:
        return show_page('Bu fotoğraf açılamadı. Başka bir fotoğraf seçin.', request.form)
    try:
        save_photo(name, relation, picture)
    except STORAGE_ERRORS as e:
        log_failure('saved', e)
        return show_page(NOT_SAVED_ERROR, request.form)
    return redirect(url_for('family_photos.index'))


@family_photos_bp.route('/sil/<uuid:photo_id>', methods=['GET', 'POST'])
@login_required
def delete(photo_id):
    """Ask once, then delete the photo for good"""
    # Only the patient's own photos are in this list
    photo = next((photo for photo in load_photos() or [] if photo['id'] == str(photo_id)), None)
    if not photo:
        return redirect(url_for('family_photos.index'))
    error = None
    if request.method == 'POST':
        try:
            delete_photo(photo['id'])
            return redirect(url_for('family_photos.index'))
        except STORAGE_ERRORS as e:
            log_failure('deleted', e)
            error = NOT_DELETED_ERROR
    return render_template('family_photo_delete.html', photo=photo, image_url=photo_url(photo), error=error)


def show_page(error=None, form=None):
    """form is what was typed, so it is not lost after an error"""
    photos = load_photos()
    return render_template(
        'family_photos.html', error=error, form=form or {}, relations=RELATIONS, max_photos=MAX_PHOTOS,
        max_name_length=MAX_NAME_LENGTH, max_side=MAX_SIDE,
        photos=photos and [{**photo, 'image_url': photo_url(photo)} for photo in photos],
        load_failed=photos is None)
