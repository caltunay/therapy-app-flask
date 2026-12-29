import re
import uuid
from io import BytesIO

import pytest
import requests
from botocore.exceptions import EndpointConnectionError
from PIL import Image

from app import app
from therapy.exercises import shared_routes, word_pronunciation
from therapy.pages import family_photos
from therapy.practice import answers, item_picker, voice
from therapy.services import family_photo_store
from therapy.shared.consent import CONSENT_VERSION

GPS = 34853
ORIENTATION = 274
NAMING = '/bu-kim/'
TAP = '/yakinimi-bul/'


class FakeS3:
    """One bucket that keeps old versions, by key"""
    def __init__(self):
        self.files = {}
        self.is_broken = False

    def _check(self):
        if self.is_broken:
            raise EndpointConnectionError(endpoint_url='https://s3')

    def put_object(self, Bucket, Key, Body, ContentType, CacheControl):
        self._check()
        self.files.setdefault(Key, []).append(Body)

    def get_paginator(self, name):
        assert name == 'list_object_versions'
        return self

    def paginate(self, Bucket, Prefix):
        self._check()
        for key, versions in self.files.items():
            if key.startswith(Prefix):
                yield {'Versions': [{'Key': key, 'VersionId': str(place)} for place in range(len(versions))]}
        yield {}

    def delete_objects(self, Bucket, Delete):
        for file in Delete['Objects']:
            self.files.pop(file['Key'], None)
        return {}


class FakeTable:
    """The family_photos table of one account"""
    def __init__(self):
        self.rows = []
        self.is_broken = False

    def reply(self, status):
        response = requests.Response()
        response.status_code = 500 if self.is_broken else status
        return response

    def post(self, url, headers, json, timeout):
        response = self.reply(201)
        if response.ok:
            self.rows.append(json)
        return response

    def delete(self, url, headers, params, timeout):
        assert params['user_id'] == 'eq.u1'
        self.rows = [row for row in self.rows if f"eq.{row['id']}" != params['id']]
        return self.reply(204)


@pytest.fixture
def s3(monkeypatch):
    fake = FakeS3()
    monkeypatch.setattr(family_photo_store, 's3_client', lambda: fake)
    monkeypatch.setattr(family_photo_store, 'get_image_url', lambda key: f'https://example.com/{key}')
    return fake


@pytest.fixture
def table(monkeypatch):
    fake = FakeTable()
    monkeypatch.setattr(family_photo_store, '_read_photos', lambda: list(fake.rows))
    monkeypatch.setattr(family_photo_store.requests, 'post', fake.post)
    monkeypatch.setattr(family_photo_store.requests, 'delete', fake.delete)
    return fake


@pytest.fixture
def saved(monkeypatch):
    rows = []
    monkeypatch.setattr(answers, '_save', lambda exercise, item: rows.append(
        (exercise, item['expected'], item['result'], item['hints'])))
    return rows


@pytest.fixture
def last(monkeypatch):
    """The last answer to each name"""
    answers_by_name = {}
    monkeypatch.setattr(item_picker, 'get_last_answers', lambda token, exercise: [
        {'item': name, **answer} for name, answer in answers_by_name.items()])
    return answers_by_name


@pytest.fixture
def client(s3, table, saved, last):
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(user_id='u1', access_token='token-1', consent_version=CONSENT_VERSION)
    return client


def photo_file(size=(3000, 2000), kind='JPEG', mode='RGB', **extra):
    file = BytesIO()
    Image.new(mode, size, 'red').save(file, kind, **extra)
    file.seek(0)
    return file


def add(client, name='Ayşe', relation='Kızım', file=None):
    return client.post('/ailem/', data={
        'photo': (file or photo_file(), 'x.jpg'), 'name': name, 'relation': relation})


def text_of(response):
    return response.get_data(as_text=True)


def have(table, *names, relation='Arkadaşım'):
    table.rows = [{'id': str(uuid.uuid4()), 'name': name, 'relation': relation} for name in names]


def item_of(client, exercise):
    with client.session_transaction() as session:
        return session[f'item_{exercise}']


def test_adding_a_photo(client, s3, table):
    assert add(client, '  Ayşe   Nur ').location == '/ailem/'
    row = table.rows[0]
    assert (row['user_id'], row['name'], row['relation']) == ('u1', 'Ayşe Nur', 'Kızım')
    assert list(s3.files) == [f"family/u1/{row['id']}.jpg"]
    html = text_of(client.get('/ailem/'))
    assert 'Ayşe Nur' in html and 'Kızım' in html and '1 / 20 fotoğraf' in html
    assert f"https://example.com/family/u1/{row['id']}.jpg" in html
    assert 'Sadece kişi ve evcil hayvan fotoğrafı ekleyin.' in html


def test_a_saved_photo_is_small_upright_and_has_no_hidden_data(client, s3):
    exif = Image.Exif()
    exif[ORIENTATION] = 6
    exif.get_ifd(GPS)[1] = 'N'
    exif.get_ifd(GPS)[2] = (41.0, 0.0, 28.9)
    file = photo_file(exif=exif, xmp=b'<gps>41.0</gps>', comment=b'41.0')
    assert GPS in Image.open(file).getexif()
    file.seek(0)
    add(client, file=file)
    [[body]] = s3.files.values()
    picture = Image.open(BytesIO(body))
    # The phone held it sideways, so the wide photo is a tall one
    assert picture.size == (667, 1000)
    assert not picture.getexif()
    assert not {'exif', 'xmp', 'comment'} & set(picture.info)
    assert b'41.0' not in body and len(body) < 200_000


@pytest.mark.parametrize('kind, mode', [('PNG', 'RGBA'), ('PNG', 'P'), ('WEBP', 'RGB'), ('JPEG', 'L')])
def test_other_kinds_of_photos_are_saved_as_jpeg(client, s3, kind, mode):
    add(client, file=photo_file((50, 40), kind, mode))
    [[body]] = s3.files.values()
    assert Image.open(BytesIO(body)).format == 'JPEG'


@pytest.mark.parametrize('name, relation, message', [
    ('', 'Kızım', 'İsmi yazın.'), (' .! ', 'Kızım', 'İsmi yazın.'), ('a' * 31, 'Kızım', 'İsmi yazın.'),
    ('Ali', '', 'Yakınlığını seçin.'), ('Ali', 'Patronum', 'Yakınlığını seçin.')])
def test_a_name_and_a_relation_are_needed(client, s3, table, name, relation, message):
    assert message in text_of(add(client, name, relation))
    assert not s3.files and not table.rows


@pytest.mark.parametrize('content', [b'not a photo', b'', b'\xff\xd8\xff\xe0 broken', b'GIF89a'])
def test_a_file_that_is_not_a_photo_is_refused(client, s3, content):
    html = text_of(add(client, 'Ali Can', file=BytesIO(content)))
    assert 'Bu fotoğraf açılamadı' in html
    # What was typed is still there
    assert 'value="Ali Can"' in html and '<option selected>Kızım' in html
    assert not s3.files


def test_a_file_that_is_too_big_is_refused(client, monkeypatch):
    monkeypatch.setattr(family_photos, 'MAX_UPLOAD_BYTES', 1000)
    assert 'çok büyük' in text_of(add(client))


def test_two_people_cannot_have_the_same_name(client, table):
    have(table, 'İnci')
    assert 'inci zaten var' in text_of(add(client, 'inci'))
    assert len(table.rows) == 1


def test_twenty_photos_are_the_limit(client, table, s3):
    have(table, *[f'Ad{number}' for number in range(20)])
    html = text_of(add(client))
    assert '20 fotoğraf var' in html and 'id="family-form"' not in html
    assert len(table.rows) == 20 and not s3.files


def test_a_photo_without_a_row_does_not_stay_behind(client, s3, table):
    table.is_broken = True
    assert 'kaydedilemedi' in text_of(add(client))
    assert not s3.files


def test_nothing_is_saved_when_the_storage_fails(client, s3, table):
    s3.is_broken = True
    assert 'kaydedilemedi' in text_of(add(client))
    assert not table.rows


def test_sil_asks_once_and_then_the_photo_is_gone(client, s3, table):
    add(client)
    add(client, 'Ali', 'Oğlum')
    # An older version of the same file
    key = f"family/u1/{table.rows[0]['id']}.jpg"
    s3.files[key].append(b'old')
    page = f"/ailem/sil/{table.rows[0]['id']}"
    assert page in text_of(client.get('/ailem/'))
    html = text_of(client.get(page))
    assert 'Emin misiniz?' in html and 'Ayşe' in html
    assert len(s3.files) == 2
    assert client.post(page).location == '/ailem/'
    assert [row['name'] for row in table.rows] == ['Ali']
    assert key not in s3.files and len(s3.files) == 1


def test_when_the_file_cannot_be_deleted_sil_can_be_tried_again(client, s3, table):
    add(client)
    page = f"/ailem/sil/{table.rows[0]['id']}"
    s3.is_broken = True
    assert 'silinemedi' in text_of(client.post(page))
    assert len(table.rows) == 1
    s3.is_broken = False
    client.post(page)
    assert not table.rows and not s3.files


def test_nobody_can_delete_the_photo_of_another_account(client, s3):
    photo_id = str(uuid.uuid4())
    s3.files[f'family/u2/{photo_id}.jpg'] = [b'x']
    assert client.post(f'/ailem/sil/{photo_id}').location == '/ailem/'
    assert s3.files


def test_deleting_an_account_finds_only_its_own_files(s3):
    s3.files = {'family/u1/a.jpg': [b'1', b'2'], 'family/u1/b.jpg': [b'1'], 'family/u12/c.jpg': [b'1']}
    with app.app_context():
        files = family_photo_store.find_files('u1')
        assert len(files) == 3
        family_photo_store.delete_files(files)
    assert list(s3.files) == ['family/u12/c.jpg']


def test_a_file_s3_refuses_to_delete_is_an_error(monkeypatch, s3):
    monkeypatch.setattr(s3, 'delete_objects', lambda **kwargs: {'Errors': [{'Code': 'AccessDenied'}]})
    with pytest.raises(family_photo_store.ClientError):
        family_photo_store.delete_files([{'Key': 'a', 'VersionId': 'null'}])


def test_the_page_says_so_when_the_photos_cannot_be_loaded(client, monkeypatch):
    monkeypatch.setattr(family_photo_store, '_read_photos', lambda: None)
    assert 'gösterilemiyor' in text_of(client.get('/ailem/'))
    assert client.get(NAMING).status_code == 503


@pytest.mark.parametrize('page, count, is_open', [
    (NAMING, 0, False), (NAMING, 1, True), (TAP, 2, False), (TAP, 3, True)])
def test_when_the_exercises_open(client, table, page, count, is_open):
    have(table, *['Ali', 'Ayşe', 'Boncuk'][:count])
    html = text_of(client.get(page))
    assert ('Önce fotoğraf ekle' in html) != is_open
    assert ('href="/ailem/"' in html) != is_open


def test_the_relation_is_the_first_hint(client, table, saved):
    have(table, 'Ayşe', relation='Kızım')
    html = text_of(client.get(NAMING))
    assert 'İpucu: Yakınlığı' in html
    assert 'Ayşe' not in html
    hints = [client.post(f'{NAMING}hint?number={number}').get_json() for number in (1, 2, 3)]
    assert [(hint['name'], hint['text']) for hint in hints] == [
        ('Yakınlığı', 'Kızım'), ('İlk hecesi', 'Ay...'), ('Kelime', 'Ayşe')]
    assert client.post(f'{NAMING}answer', json={'text': 'ayşe'}).get_json()['is_right']
    assert saved == [('family_naming', 'Ayşe', 'right', 3)]


def test_diger_is_not_a_hint(client, table):
    have(table, 'Ayşe', relation='Diğer')
    assert 'İpucu: İlk hecesi' in text_of(client.get(NAMING))


def test_the_name_can_be_spoken(client, table, monkeypatch):
    have(table, 'Ayşe')
    monkeypatch.setattr(voice, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(word_pronunciation, 'tries_today', lambda exercise: 0)
    monkeypatch.setattr(voice, 'transcribe_audio', lambda audio: 'Ayşe')
    assert 'id="speak-button"' in text_of(client.get(NAMING))
    assert client.get(f'{NAMING}listen').status_code == 404
    reply = client.post(f'{NAMING}answer', data={'audio': (BytesIO(b'x'), 'ses')}).get_json()
    assert reply['is_right'] and reply['answer'] == 'Ayşe'


@pytest.mark.parametrize('count, items', [(1, 1), (5, 5), (12, 8)])
def test_a_row_shows_each_photo_once(client, table, last, count, items):
    have(table, *[f'Ad{number}' for number in range(count)])
    names = set()
    for number in range(1, items + 1):
        html = text_of(client.get(f'{NAMING}?item={number}'))
        assert f'/ {items}"' in html
        name = item_of(client, 'family_naming')['expected']
        last[name] = {'seen_at': f'2026-12-29T10:0{number}+00:00', 'is_missed': False}
        names.add(name)
    assert len(names) == items
    assert 'Tebrikler' in text_of(client.get(f'{NAMING}?item={items + 1}'))


def test_a_name_missed_some_days_ago_comes_first_on_every_second_item(client, table, last):
    have(table, 'Ali', 'Can', 'Ece')
    last.update({'Ali': {'seen_at': '2026-01-01T10:00+00:00', 'is_missed': False},
                 'Can': {'seen_at': '2026-01-02T10:00+00:00', 'is_missed': True}})
    client.get(f'{NAMING}?item=1')
    assert item_of(client, 'family_naming')['expected'] == 'Ece'
    client.get(f'{NAMING}?item=2')
    assert item_of(client, 'family_naming')['expected'] == 'Can'


@pytest.mark.parametrize('level, people, shown', [('kolay', 3, 2), ('zor', 3, 3), ('zor', 9, 4)])
def test_choices_are_different_people_from_the_page(client, table, level, people, shown):
    have(table, *[f'Ad{number}' for number in range(people)])
    html = text_of(client.get(f'{TAP}?level={level}'))
    item = item_of(client, 'family_tap')
    assert len(set(item['data']['choices'])) == shown == html.count('data-place=')
    assert item['expected'] in item['data']['choices']
    # The page never says who is on a photo
    assert not re.search(r'Ad\d', html)


def test_tapping_the_right_photo(client, table, saved, monkeypatch):
    monkeypatch.setattr(shared_routes, 'read_aloud', lambda text: text)
    have(table, 'Ali', 'Ayşe', 'Boncuk')
    client.get(TAP)
    item = item_of(client, 'family_tap')
    assert text_of(client.get(f'{TAP}listen')) == item['expected']
    place = item['data']['choices'].index(item['expected'])
    assert client.post(f'{TAP}answer', json={'text': str(place)}).get_json()['is_right']
    assert saved == [('family_tap', item['expected'], 'right', 0)]


def test_the_daily_session_offers_them_only_when_open(client, table, plans):
    have(table, 'Ali')
    html = text_of(client.get('/bugun/degistir/1'))
    assert 'value="family_naming"' in html and 'value="family_tap"' not in html
    assert client.post('/bugun/degistir/1', data={'exercise': 'family_tap'}).status_code == 400
    assert client.post('/bugun/degistir/1', data={'exercise': 'family_naming'}).status_code == 302
    # A step has 8 items, so one photo comes back
    page = client.get('/bugun').location
    assert '/ 8"' in text_of(client.get(page))
    # The last photo was deleted: the session goes on without this step
    have(table)
    html = text_of(client.get(page))
    assert 'Önce fotoğraf ekle' in html and 'Devam et' in html
    assert plans['u1']['daily_session']['steps'][0]['done'] == 8


def test_pages_need_a_login():
    for page in ('/ailem/', NAMING, TAP, f'/ailem/sil/{uuid.uuid4()}'):
        assert app.test_client().get(page).location.startswith('/login')
