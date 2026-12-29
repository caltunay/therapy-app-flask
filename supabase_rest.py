"""What every request to the Supabase tables made as the logged-in patient shares."""
import os
from http.cookiejar import DefaultCookiePolicy

import requests
from dotenv import load_dotenv
from flask import session
from requests.adapters import HTTPAdapter
from urllib3 import Retry

load_dotenv()

SUPABASE_KEY = os.getenv('SUPABASE_PUBLISHABLE_KEY')
SUPABASE_PROJECT_URL = os.getenv('SUPABASE_PROJECT_URL')


def _open_session():
    """Keeps connections open between requests, because opening one takes longer than many queries.

    All patients share it, so it holds no cookies and no login. Every request brings its own headers.
    An open connection can close just as it is used, so a failed request is sent once more. Use it only
    for requests that may safely arrive twice.
    """
    http = requests.Session()
    http.cookies.set_policy(DefaultCookiePolicy(allowed_domains=[]))
    http.mount('https://', HTTPAdapter(pool_maxsize=32, max_retries=Retry(total=1, allowed_methods=None)))
    return http


http = _open_session()


def table_url(table):
    return f'{SUPABASE_PROJECT_URL}/rest/v1/{table}'


def patient_headers():
    """Supabase then treats the request as the logged-in user"""
    return {
        'apikey': SUPABASE_KEY,
        'Authorization': f"Bearer {session['access_token']}",
    }
