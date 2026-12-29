from types import SimpleNamespace

import pytest
import requests
from botocore.exceptions import EndpointConnectionError

import account_deletion
import app as app_module
from app import app
from auth_service import auth_service
from consent import CONSENT_VERSION

PASSWORD = 'abcdef'
SERVICE_KEY = 'service-key-secret'
POSTHOG_KEY = 'posthog-key-secret'
LOGIN_URL = 'https://example.supabase.co/auth/v1/admin/users/account-1'
POSTHOG_DELETE_URL = 'https://eu.posthog.com/api/projects/7/persons/bulk_delete/'


class FakeServices:
    """Stands in for Supabase, PostHog and S3. Records each delete, and fails for URLs in `broken`."""
    def __init__(self):
        self.deletes = []
        self.broken = set()
        self.sign_in_error = None
        self.email_profiles = []
        self.login_exists = True
        self.lose_next_reply = False
        self.photo_error = None

    def find_files(self, account_id):
        if self.photo_error:
            raise self.photo_error
        return [f'files of {account_id}']

    def sign_in(self, email, password):
        if self.sign_in_error:
            return {'success': False, 'error': self.sign_in_error}
        if (email, password) != ('a@example.com', PASSWORD):
            return {'success': False, 'error': 'Invalid login credentials'}
        return {'success': True, 'data': SimpleNamespace(user=SimpleNamespace(id='account-1'))}

    def request(self, method, url, headers, timeout):
        """Supabase login admin"""
        response = requests.Response()
        response.status_code = 200 if self.login_exists else 404
        if headers['apikey'] != SERVICE_KEY:
            response.status_code = 401
        elif url in self.broken and method == 'DELETE':
            response.status_code = 500
        elif method == 'DELETE' and self.login_exists:
            self.deletes.append((url, headers, None))
            self.login_exists = False
            if self.lose_next_reply:
                raise requests.ReadTimeout()
        return response

    def respond(self, url, headers, json=None, timeout=None):
        """PostHog"""
        response = requests.Response()
        response.status_code = 500 if url in self.broken else 200
        if url.endswith('/query/'):
            response.json = lambda: {'results': self.email_profiles}
        elif response.ok:
            self.deletes.append((url, headers, json))
        return response


@pytest.fixture
def services(monkeypatch):
    fake = FakeServices()
    monkeypatch.setattr(auth_service, 'sign_in', fake.sign_in)
    monkeypatch.setattr(account_deletion.requests, 'post', fake.respond)
    monkeypatch.setattr(account_deletion.requests, 'request', fake.request)
    monkeypatch.setattr(account_deletion, 'find_files', fake.find_files)
    monkeypatch.setattr(account_deletion, 'delete_files', lambda files: fake.deletes.append(files))
    monkeypatch.setattr(app_module, 'get_user_session_analytics', lambda account_id: None)
    monkeypatch.setenv('SUPABASE_SERVICE_KEY', SERVICE_KEY)
    monkeypatch.setenv('POSTHOG_PERSON_API_KEY', POSTHOG_KEY)
    monkeypatch.setenv('POSTHOG_QUERY_API_KEY', 'query-key')
    monkeypatch.setenv('POSTHOG_PROJECT_ID', '7')
    monkeypatch.setenv('POSTHOG_PROJECT_KEY', 'phc_test')
    return fake


@pytest.fixture
def client(services):
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(user_id='account-1', user_email='a@example.com',
                       access_token='token-1', consent_version=CONSENT_VERSION)
    return client


def delete_account(client, password=PASSWORD):
    return client.post('/hesabimi-sil', data={'password': password}).get_data(as_text=True)


def is_logged_in(client):
    with client.session_transaction() as session:
        return 'user_id' in session


def test_right_password_deletes_posthog_data_and_photos_then_the_login(client, services):
    assert 'Hesabınız silindi' in delete_account(client)
    assert services.deletes == [
        (POSTHOG_DELETE_URL, {'Authorization': f'Bearer {POSTHOG_KEY}'},
         {'distinct_ids': ['account-1'], 'delete_events': True, 'delete_recordings': True}),
        ['files of account-1'],
        (LOGIN_URL, {'apikey': SERVICE_KEY}, None),
    ]
    assert not is_logged_in(client)


@pytest.mark.parametrize('password', ['wrong', ''])
def test_wrong_password_deletes_nothing(client, services, password):
    assert 'Şifre yanlış' in delete_account(client, password)
    assert services.deletes == []
    assert is_logged_in(client)


def test_a_failed_password_check_is_not_called_a_wrong_password(client, services):
    services.sign_in_error = 'Request rate limit reached'
    page = delete_account(client)
    assert 'Şifre yanlış' not in page
    assert 'silinemedi' in page
    assert services.deletes == []


@pytest.mark.parametrize('key', ['SUPABASE_SERVICE_KEY', 'POSTHOG_PERSON_API_KEY'])
def test_missing_key_deletes_nothing(client, services, monkeypatch, key):
    monkeypatch.delenv(key)
    assert 'silinemedi' in delete_account(client)
    assert services.deletes == []
    assert is_logged_in(client)


def test_a_service_key_that_does_not_work_deletes_nothing(client, services, monkeypatch):
    monkeypatch.setenv('SUPABASE_SERVICE_KEY', 'old-key')
    assert 'silinemedi' in delete_account(client)
    assert services.deletes == []


def test_when_the_photos_cannot_be_reached_nothing_is_deleted(client, services):
    services.photo_error = EndpointConnectionError(endpoint_url='https://s3')
    assert 'silinemedi' in delete_account(client)
    assert services.deletes == []
    assert is_logged_in(client)


def test_a_lost_reply_is_not_called_a_failure_when_the_login_is_gone(client, services):
    services.lose_next_reply = True
    assert 'Hesabınız silindi' in delete_account(client)


def test_login_stays_when_posthog_fails_so_the_patient_can_try_again(client, services):
    services.broken = {POSTHOG_DELETE_URL}
    assert 'silinemedi' in delete_account(client)
    assert services.deletes == []

    services.broken = set()
    assert 'Hesabınız silindi' in delete_account(client)


def test_failed_login_delete_is_reported(client, services):
    services.broken = {LOGIN_URL}
    assert 'silinemedi' in delete_account(client)
    assert is_logged_in(client)


def test_keys_never_reach_the_browser_and_posthog_stays_off(client):
    pages = [client.get(url).get_data(as_text=True) for url in ('/', '/ilerlemem', '/hesabimi-sil')]
    assert 'posthog.init' in pages[0]
    assert 'posthog.init' not in pages[2]
    pages += [delete_account(client, 'wrong'), delete_account(client)]
    for page in pages:
        assert SERVICE_KEY not in page
        assert POSTHOG_KEY not in page


def test_button_is_on_the_account_and_consent_pages(client):
    assert 'href="/hesabimi-sil"' in client.get('/menu/hesabim').get_data(as_text=True)
    with client.session_transaction() as session:
        session['consent_version'] = None
    assert 'href="/hesabimi-sil"' in client.get('/consent').get_data(as_text=True)
    assert 'Hesabınız silindi' in delete_account(client)


def test_deleting_needs_a_login(services):
    assert app.test_client().post('/hesabimi-sil').location.startswith('/login')


def test_email_profiles_are_only_counted_unless_told_to_delete(services):
    services.email_profiles = [['a@example.com', ['site.com']], ['b@example.com', ['site.com', None]]]
    runner = app.test_cli_runner()

    result = runner.invoke(args=['delete-email-profiles'])
    assert result.output == '2 email profiles, seen on: site.com\n'
    assert services.deletes == []

    result = runner.invoke(args=['delete-email-profiles', '--delete'])
    assert result.exit_code == 0
    assert '@' not in result.output
    assert services.deletes[0][2]['distinct_ids'] == ['a@example.com', 'b@example.com']
