from types import SimpleNamespace

import pytest

import analytics_session_duration
from app import app
from auth_service import auth_service


@pytest.fixture
def client(monkeypatch):
    user_data = SimpleNamespace(
        user=SimpleNamespace(id='u1', email='a@example.com'),
        session=SimpleNamespace(access_token='token-1', refresh_token='refresh-1'))
    monkeypatch.setattr(auth_service, 'sign_in',
                        lambda *args: {'success': True, 'data': user_data})
    monkeypatch.setattr(auth_service, 'sign_out', lambda *args: {'success': True})
    return app.test_client()


def log_in(client, url='/login', **kwargs):
    return client.post(url, data={'email': 'a@example.com', 'password': 'abcdef'}, **kwargs)


@pytest.mark.parametrize('target', [
    'https://evil.com', '//evil.com', '///evil.com', '/\\evil.com', '\\\\evil.com',
    '/\t/evil.com', '\n//evil.com', ' //evil.com', 'javascript:alert(1)', 'evil.com',
    'http://localhost@evil.com', '',
])
def test_login_rejects_unsafe_next(client, target):
    response = log_in(client, query_string={'next': target})
    assert response.status_code == 302
    assert response.location == '/'


def test_login_without_next_goes_home(client):
    assert log_in(client).location == '/'


@pytest.mark.parametrize('page', ['/breathing', '/bosluk/?difficulty=zor&x=1'])
def test_login_returns_to_the_page_that_required_it(client, page):
    login_url = client.get(page).location
    assert login_url.startswith('/login?next=')
    assert log_in(client, login_url).location == page


def test_email_is_sent_as_a_query_value(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {'results': [], 'columns': []}

    monkeypatch.setattr(analytics_session_duration, 'POSTHOG_QUERY_API_KEY', 'key')
    monkeypatch.setattr(analytics_session_duration, 'POSTHOG_PROJECT_ID', '1')
    monkeypatch.setattr(analytics_session_duration.requests, 'post',
                        lambda url, headers, data: calls.append(data) or Response())
    email = "x' OR 1=1 --@example.com"
    assert analytics_session_duration.get_user_session_analytics(email) == []

    query = analytics_session_duration.json.loads(calls[0])['query']
    assert query['values'] == {'user_email': email}
    assert 'person.properties.email = {user_email}\n' in query['query']
    assert email not in query['query']


def test_logout_resets_posthog_once(client):
    log_in(client)
    response = client.get('/logout')
    with client.session_transaction() as session:
        assert 'user_id' not in session
        assert 'access_token' not in session
    assert 'posthog.reset()' in client.get(response.location).get_data(as_text=True)
    assert 'posthog.reset()' not in client.get('/login').get_data(as_text=True)
