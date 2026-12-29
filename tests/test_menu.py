from types import SimpleNamespace

import pytest

from app import app
from therapy.pages import menu
from therapy.services.auth_service import auth_service
from therapy.shared.consent import CONSENT_VERSION

PASSWORD_FORM = {'password': 'old-pass', 'new_password': 'new-pass', 'confirm_password': 'new-pass'}


class FakeAuth:
    """Stands in for the Supabase auth client of one account"""
    def __init__(self):
        self.metadata = {'consent_version': CONSENT_VERSION}
        self.password = 'old-pass'
        self.token = None
        self.update_error = None

    def sign_in_with_password(self, credentials):
        if credentials['password'] != self.password:
            raise RuntimeError('Invalid login credentials')
        return SimpleNamespace(
            user=SimpleNamespace(id='u1', email='a@example.com', user_metadata=dict(self.metadata)),
            session=SimpleNamespace(access_token='token-2', refresh_token='refresh-2'))

    def set_session(self, access_token, refresh_token):
        self.token = access_token

    def update_user(self, attributes):
        if self.update_error:
            raise RuntimeError(self.update_error)
        self.metadata.update(attributes.get('data', {}))
        self.password = attributes.get('password', self.password)


@pytest.fixture
def auth(monkeypatch):
    fake = FakeAuth()
    monkeypatch.setattr(auth_service, '_client', lambda: SimpleNamespace(auth=fake))
    return fake


@pytest.fixture
def client(auth):
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(user_id='u1', access_token='token-1', refresh_token='refresh-1',
                       user_email='a@example.com', consent_version=CONSENT_VERSION)
    return client


def text(response):
    return response.get_data(as_text=True)


@pytest.mark.parametrize('page', ['/menu/', '/menu/hesabim'])
def test_menu_needs_a_login(page):
    assert app.test_client().get(page).location.startswith('/login')


@pytest.mark.parametrize('page', ['/', '/egzersizler', '/ailem/', '/menu/hesabim', '/hesabimi-sil'])
def test_menu_button_is_on_every_page_outside_exercises(client, page):
    assert 'href="/menu/"' in text(client.get(page))


def test_menu_links_to_everything_in_it(client):
    html = text(client.get('/menu/'))
    for page in ['/menu/hesabim', '/ailem/', '/privacy', '/logout']:
        assert f'href="{page}"' in html
    assert 'href="/hesabimi-sil"' in text(client.get('/menu/hesabim'))


def test_menu_pages_light_up_no_tab(client):
    for page in ['/menu/', '/menu/hesabim', '/ailem/']:
        html = text(client.get(page))
        assert 'aria-current' not in html[html.index('<nav class="tabs"'):]


def test_text_size_is_remembered_on_this_device(client):
    assert 'large-text' not in text(client.get('/'))
    client.post('/menu/yazi-boyu', data={'size': 'large'})
    assert 'class="large-text"' in text(client.get('/'))
    client.post('/menu/yazi-boyu', data={'size': 'huge'})
    assert 'class="large-text"' in text(client.get('/'))
    client.post('/menu/yazi-boyu', data={'size': 'normal'})
    assert 'large-text' not in text(client.get('/'))


def test_name_is_saved_on_the_account_and_comes_back_at_login(client, auth):
    assert 'Kaydedildi' in text(client.post('/menu/hesabim/ad', data={'name': '  Ayşe   Nur '}))
    assert auth.metadata == {'consent_version': CONSENT_VERSION, 'name': 'Ayşe Nur'}

    other_device = app.test_client()
    other_device.post('/login', data={'email': 'a@example.com', 'password': 'old-pass'})
    assert 'Merhaba, Ayşe Nur' in text(other_device.get('/'))


def test_name_is_escaped_shortened_and_can_be_removed(client, auth):
    client.post('/menu/hesabim/ad', data={'name': '<b>' + 'a' * 100})
    assert len(auth.metadata['name']) == menu.MAX_NAME_LENGTH
    assert '<b>a' not in text(client.get('/'))
    client.post('/menu/hesabim/ad', data={'name': ' '})
    assert 'Merhaba' not in text(client.get('/'))


def test_name_that_was_not_saved_is_not_shown(client, auth):
    auth.update_error = 'offline'
    assert menu.NAME_FAILED_ERROR in text(client.post('/menu/hesabim/ad', data={'name': 'Ayşe'}))
    assert 'Ayşe' not in text(client.get('/'))


def test_password_change_keeps_this_device_logged_in(client, auth):
    assert 'Şifreniz değişti' in text(client.post('/menu/hesabim/sifre', data=PASSWORD_FORM))
    assert auth.password == 'new-pass'
    assert auth.token == 'token-2'
    with client.session_transaction() as session:
        assert (session['access_token'], session['refresh_token']) == ('token-2', 'refresh-2')


@pytest.mark.parametrize('change, error', [
    ({'password': 'guess'}, menu.WRONG_PASSWORD_ERROR),
    ({'new_password': 'abc', 'confirm_password': 'abc'}, menu.SHORT_PASSWORD_ERROR),
    ({'confirm_password': 'other-pass'}, menu.DIFFERENT_PASSWORDS_ERROR),
])
def test_password_stays_when_the_form_is_wrong(client, auth, change, error):
    assert error in text(client.post('/menu/hesabim/sifre', data={**PASSWORD_FORM, **change}))
    assert auth.password == 'old-pass'


@pytest.mark.parametrize('failure, error', [
    ('New password should be different from the old password.', menu.SAME_PASSWORD_ERROR),
    ('offline', menu.PASSWORD_FAILED_ERROR),
])
def test_password_failure_is_explained(client, auth, failure, error):
    auth.update_error = failure
    assert error in text(client.post('/menu/hesabim/sifre', data=PASSWORD_FORM))
