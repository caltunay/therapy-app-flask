"""Where family photos are kept: load, save, delete and show them.

The names are rows in Supabase. The files are private in S3, under the patient's account ID, so
one photo is always at family/<account ID>/<photo ID>.jpg.
"""
import uuid
from io import BytesIO

import requests
from botocore.exceptions import BotoCoreError, ClientError
from flask import g, session
from PIL import Image, ImageOps

from therapy.services.storage import AWS_BUCKET, get_image_url, s3_client
from therapy.services.supabase_rest import patient_headers, table_url

# The relation that says nothing about who it is
OTHER = 'Diğer'
PHOTO_TABLE = 'family_photos'
# The longest side of a saved photo, in pixels
MAX_SIDE = 1000
STORAGE_ERRORS = (requests.RequestException, BotoCoreError, ClientError)


def load_photos():
    """The patient's photos, oldest first, read once per request. None if they cannot be loaded."""
    if 'family_photos' not in g:
        g.family_photos = _read_photos()
    return g.family_photos


def _read_photos():
    try:
        response = requests.get(
            table_url(PHOTO_TABLE),
            headers=patient_headers(),
            params={'select': 'id,name,relation', 'user_id': f"eq.{session['user_id']}",
                    'order': 'created_at,id'},
            timeout=5)
        response.raise_for_status()
    except requests.RequestException as e:
        log_failure('loaded', e)
        return None
    return response.json()


def clean_photo(upload):
    """The upload as a small JPEG without location or other hidden data. None if it is not a photo."""
    try:
        with Image.open(upload, formats=['JPEG', 'PNG', 'WEBP']) as original:
            original.thumbnail((MAX_SIDE, MAX_SIDE))
            # Phones save the turn of the photo next to it, and that is about to be left out
            turned = ImageOps.exif_transpose(original).convert('RGBA')
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    # Only the pixels move to the new picture, on white where the old one is see-through
    clean = Image.new('RGB', turned.size, 'white')
    clean.paste(turned, mask=turned.getchannel('A'))
    picture = BytesIO()
    clean.save(picture, 'JPEG', quality=80, optimize=True)
    return picture.getvalue()


def save_photo(name, relation, picture):
    photo_id = str(uuid.uuid4())
    s3_client().put_object(Bucket=AWS_BUCKET, Key=photo_key(session['user_id'], photo_id), Body=picture,
                           ContentType='image/jpeg', CacheControl='private, max-age=3600')
    try:
        response = requests.post(
            table_url(PHOTO_TABLE),
            headers={**patient_headers(), 'Prefer': 'return=minimal'},
            json={'id': photo_id, 'user_id': session['user_id'], 'name': name, 'relation': relation},
            timeout=5)
        response.raise_for_status()
    except requests.RequestException:
        # Nobody could see or delete a file without a row
        delete_files(find_files(session['user_id'], photo_id))
        raise


def delete_photo(photo_id):
    """Delete the file, then its row. If the file stays, the row stays too, so Sil still works."""
    delete_files(find_files(session['user_id'], photo_id))
    response = requests.delete(
        table_url(PHOTO_TABLE),
        headers=patient_headers(),
        params={'id': f'eq.{photo_id}', 'user_id': f"eq.{session['user_id']}"},
        timeout=5)
    response.raise_for_status()


def find_files(account_id, photo_id=None):
    """Every stored version of one photo, or of all photos of an account.

    If the bucket keeps old versions, a plain delete would only hide the file.
    """
    prefix = photo_key(account_id, photo_id) if photo_id else f'family/{account_id}/'
    pages = s3_client().get_paginator('list_object_versions').paginate(Bucket=AWS_BUCKET, Prefix=prefix)
    return [{'Key': file['Key'], 'VersionId': file['VersionId']}
            for page in pages for file in page.get('Versions', []) + page.get('DeleteMarkers', [])]


def delete_files(files):
    # S3 takes at most 1000 at a time
    for start in range(0, len(files), 1000):
        reply = s3_client().delete_objects(
            Bucket=AWS_BUCKET, Delete={'Objects': files[start:start + 1000], 'Quiet': True})
        if reply.get('Errors'):
            raise ClientError({'Error': {'Code': reply['Errors'][0].get('Code', '')}}, 'DeleteObjects')


def photo_key(account_id, photo_id):
    return f'family/{account_id}/{photo_id}.jpg'


def photo_url(photo):
    """An address that shows the photo for one hour"""
    return get_image_url(photo_key(session['user_id'], photo['id']))


def log_failure(what, error):
    # Only the error type: the full message can hold personal data
    print(f'Family photo not {what}: {type(error).__name__}')
