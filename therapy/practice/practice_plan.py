"""One row per patient in Supabase: their picks, levels and today's session.

It is not in the login session, because that ends when the browser closes, and a family can
share one account on several devices. daily_session.py holds the rules.
"""
import requests
from flask import g, session

from therapy.services.supabase_rest import http, patient_headers, table_url

PLAN_TABLE = 'practice_plans'


def load_plan():
    """The patient's plan, read once per request. None if it cannot be loaded."""
    if 'plan' not in g:
        g.plan = _read_plan()
    return g.plan


def _read_plan():
    try:
        response = http.get(
            table_url(PLAN_TABLE),
            headers=patient_headers(),
            params={'select': 'picks,levels,strong_steps,daily_session',
                    'user_id': f"eq.{session['user_id']}"},
            timeout=5)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f'Plan not loaded: {type(e).__name__} {getattr(e.response, "status_code", "")}')
        return None
    rows = response.json()
    return rows[0] if rows else {
        'picks': [None, None, None], 'levels': {}, 'strong_steps': {}, 'daily_session': None}


def save_plan(plan):
    """Write the whole plan. Only for one that load_plan returned, or good data is replaced.

    Returns False if it was not saved. That never stops an exercise.
    """
    try:
        response = http.post(
            f'{table_url(PLAN_TABLE)}?on_conflict=user_id',
            headers={**patient_headers(), 'Prefer': 'resolution=merge-duplicates,return=minimal'},
            json={**plan, 'user_id': session['user_id']},
            timeout=5)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f'Plan not saved: {type(e).__name__} {getattr(e.response, "status_code", "")}')
        return False
    return True
