import re
import time

import requests

from app import app
from therapy.services import supabase_rest
from therapy.shared import background


def test_css_and_js_are_kept_for_a_year():
    client = app.test_client()
    html = client.get('/login').get_data(as_text=True)
    addresses = re.findall(r'(?:href|src)="(/static/[^"]+)"', html)
    assert len(addresses) >= 6
    for address in addresses:
        response = client.get(address)
        assert response.status_code == 200
        assert 'immutable' in response.headers['Cache-Control']
        assert 'no-cache' not in response.headers['Cache-Control']


def test_an_old_or_missing_version_is_not_kept():
    client = app.test_client()
    for address in ('/static/exercise.js', '/static/exercise.js?v=old'):
        assert 'immutable' not in client.get(address).headers['Cache-Control']
    assert client.get('/static/missing.js?v=old').status_code == 404


def test_the_reply_waits_for_every_save():
    saved = []

    def slow_save(number):
        time.sleep(0.05)
        saved.append(number)

    with app.test_request_context('/'):
        background.start_save(slow_save, 1)
        background.start_save(slow_save, 2)
        assert not saved
        background.wait_for_saves(None)
        assert sorted(saved) == [1, 2]


def test_the_shared_connection_keeps_no_cookies():
    """All patients share it, so a cookie from one must never go out with another's request"""
    jar = supabase_rest.http.cookies
    assert not jar.get_policy().set_ok(
        requests.cookies.create_cookie('a', 'b', domain='x.supabase.co'),
        requests.cookies.MockRequest(requests.Request('GET', 'https://x.supabase.co').prepare()))
