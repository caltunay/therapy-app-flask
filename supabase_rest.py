"""What every request to the Supabase tables made as the logged-in patient shares."""
import os

from flask import session

SUPABASE_ANON_PUBLIC_KEY = os.getenv('SUPABASE_ANON_PUBLIC_KEY')
SUPABASE_PROJECT_URL = os.getenv('SUPABASE_PROJECT_URL')


def table_url(table):
    return f'{SUPABASE_PROJECT_URL}/rest/v1/{table}'


def patient_headers():
    """Supabase then treats the request as the logged-in user"""
    return {
        'apikey': SUPABASE_ANON_PUBLIC_KEY,
        'Authorization': f"Bearer {session['access_token']}",
    }
