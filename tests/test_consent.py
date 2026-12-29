from datetime import datetime
from types import SimpleNamespace

import pytest

from app import app
from therapy.pages import progress as progress_page
from therapy.services.auth_service import auth_service
from therapy.shared.consent import CONSENT_VERSION

SIGNUP_FORM = {'email': 'a@example.com', 'password': 'abcdef', 'confirm_password': 'abcdef'}


class FakeAuth:
    """Stands in for the Supabase auth client and keeps what is saved on the account"""
    def __init__(self):
        self.metadata = {}
        self.sign_ups = []
        self.fail_update = False

    def sign_up(self, credentials):
        self.sign_ups.append(credentials)
        self.metadata.update(credentials['options']['data'])

    def sign_in_with_password(self, credentials):
        return SimpleNamespace(
            user=SimpleNamespace(id='account-1', email=credentials['email'],
                                 user_metadata=dict(self.metadata)),
            session=SimpleNamespace(access_token='token-1', refresh_token='refresh-1'))

    def set_session(self, access_token, refresh_token):
        assert access_token == 'token-1'

    def update_user(self, attributes):
        if self.fail_update:
            raise RuntimeError('expired')
        self.metadata.update(attributes['data'])


@pytest.fixture
def auth(monkeypatch):
    fake = FakeAuth()
    monkeypatch.setattr(auth_service, '_client', lambda: SimpleNamespace(auth=fake))
    monkeypatch.setattr(progress_page, 'get_user_session_analytics', lambda account_id: None)
    monkeypatch.setenv('POSTHOG_PROJECT_KEY', 'phc_test')
    return fake


@pytest.fixture
def client(auth):
    return app.test_client()


def log_in(client, url='/login'):
    return client.post(url, data={'email': 'a@example.com', 'password': 'abcdef'})


def assert_consent_saved(metadata):
    assert metadata['consent_version'] == CONSENT_VERSION
    assert datetime.fromisoformat(metadata['consent_at']).tzinfo is not None


def test_signup_fails_without_the_tick(client, auth):
    page = client.post('/signup', data=SIGNUP_FORM).get_data(as_text=True)
    assert 'kutuyu işaretleyin' in page
    assert auth.sign_ups == []


def test_signup_with_the_tick_saves_date_and_version(client, auth):
    client.post('/signup', data={**SIGNUP_FORM, 'consent': '1'})
    assert_consent_saved(auth.metadata)
    log_in(client)
    assert client.get('/').status_code == 200


def test_signup_links_to_the_privacy_page(client):
    assert 'href="/privacy"' in client.get('/signup').get_data(as_text=True)
    assert client.get('/privacy').status_code == 200


@pytest.mark.parametrize('metadata', [{}, {'consent_version': '2000-01-01'}])
def test_existing_account_must_agree_before_going_on(client, auth, metadata):
    auth.metadata = metadata
    target = '/memory/?difficulty=zor&x=1'
    login_url = client.get(target).location
    assert log_in(client, login_url).location == target

    consent_url = client.get(target).location
    assert consent_url.startswith('/consent?next=')
    assert 'name="consent"' in client.get(consent_url).get_data(as_text=True)

    assert client.post(consent_url).status_code == 200
    assert client.get(target).location == consent_url

    assert client.post(consent_url, data={'consent': '1'}).location == target
    assert_consent_saved(auth.metadata)
    assert client.get('/').status_code == 200


def test_consent_that_was_not_saved_does_not_count(client, auth):
    auth.fail_update = True
    log_in(client)
    assert 'Kaydedemedik' in client.post('/consent', data={'consent': '1'}).get_data(as_text=True)
    assert client.get('/').location.startswith('/consent')


def test_consent_rejects_unsafe_next(client):
    log_in(client)
    assert client.post('/consent?next=//evil.com', data={'consent': '1'}).location == '/'


def test_can_log_out_without_agreeing(client):
    log_in(client)
    assert client.get('/logout').location == '/login'


def test_posthog_loads_only_after_consent_and_without_the_email(client):
    assert 'posthog.init' not in client.get('/login').get_data(as_text=True)
    log_in(client)
    assert 'posthog.init' not in client.get('/consent').get_data(as_text=True)

    client.post('/consent', data={'consent': '1'})
    page = client.get('/').get_data(as_text=True)
    assert 'const accountId = "account-1";' in page
    assert 'a@example.com' not in page
    assert 'autocapture: false' in page
    assert 'disable_session_recording: true' in page
