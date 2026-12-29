"""What every request to the Supabase tables made as the logged-in patient shares."""
import os

from dotenv import load_dotenv
from flask import session

load_dotenv()

# The old key is only used until SUPABASE_PUBLISHABLE_KEY is set. Supabase retires it in 2027.
SUPABASE_KEY = os.getenv('SUPABASE_PUBLISHABLE_KEY') or os.getenv('SUPABASE_ANON_PUBLIC_KEY')
SUPABASE_PROJECT_URL = os.getenv('SUPABASE_PROJECT_URL')


def table_url(table):
    return f'{SUPABASE_PROJECT_URL}/rest/v1/{table}'


def patient_headers():
    """Supabase then treats the request as the logged-in user"""
    return {
        'apikey': SUPABASE_KEY,
        'Authorization': f"Bearer {session['access_token']}",
    }
