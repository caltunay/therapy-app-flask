"""What every request to the Supabase tables made as the logged-in patient shares."""
import os

from dotenv import load_dotenv
from flask import session

load_dotenv()

SUPABASE_KEY = os.getenv('SUPABASE_PUBLISHABLE_KEY')
SUPABASE_PROJECT_URL = os.getenv('SUPABASE_PROJECT_URL')


def table_url(table):
    return f'{SUPABASE_PROJECT_URL}/rest/v1/{table}'


def patient_headers():
    """Supabase then treats the request as the logged-in user"""
    return {
        'apikey': SUPABASE_KEY,
        'Authorization': f"Bearer {session['access_token']}",
    }
