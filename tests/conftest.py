import copy
import os
import sys

import pytest

os.environ['LOCAL'] = 'local'
os.environ['SESSION_SECRET_KEY'] = 'test'
os.environ['SUPABASE_PROJECT_URL'] = 'https://example.supabase.co'
os.environ['SUPABASE_PUBLISHABLE_KEY'] = 'sb_publishable_test'
os.environ['POSTHOG_QUERY_API_KEY'] = ''

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import session

from therapy.practice import daily_session, practice_plan


@pytest.fixture(autouse=True)
def plans(monkeypatch):
    """Stand in for the practice_plans table: the saved plan by account"""
    rows = {}

    def read():
        return copy.deepcopy(rows.get(session['user_id'])) or {
            'picks': [None, None, None], 'levels': {}, 'strong_steps': {}, 'daily_session': None}

    def save(plan):
        rows[session['user_id']] = copy.deepcopy(plan)
        return True

    monkeypatch.setattr(practice_plan, '_read_plan', read)
    monkeypatch.setattr(daily_session, 'save_plan', save)
    return rows
