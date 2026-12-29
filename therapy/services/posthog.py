"""What the app asks PostHog: the minutes a patient practised, and to delete a person."""
import os

import requests

from therapy.config import POSTHOG_PROJECT_ID, POSTHOG_QUERY_API_KEY

POSTHOG_URL = 'https://eu.posthog.com'


def get_user_session_analytics(account_id):
    """The minutes in the app per day, for the last days that have any. None if they cannot be loaded."""
    if not account_id or not POSTHOG_QUERY_API_KEY or not POSTHOG_PROJECT_ID:
        return None

    query_string = """
    SELECT
        formatDateTime(sessions.`$start_timestamp`, '%d-%m-%Y') AS day,
        round(sum(sessions.`$session_duration`)/60) AS total_session_time_minutes
    FROM
        sessions
    INNER JOIN (
        SELECT DISTINCT
            properties.`$session_id` AS session_id
        FROM events
        WHERE distinct_id = {account_id}
    ) AS distinct_sessions
    ON sessions.session_id = distinct_sessions.session_id
    WHERE sessions.`$start_timestamp` >= now() - INTERVAL 8 DAY
    GROUP BY
        day
    ORDER BY
        day ASC
    """

    try:
        response = requests.post(
            f'{POSTHOG_URL}/api/projects/{POSTHOG_PROJECT_ID}/query/',
            headers={'Authorization': f'Bearer {POSTHOG_QUERY_API_KEY}'},
            json={'query': {'kind': 'HogQLQuery', 'query': query_string, 'values': {'account_id': account_id}}},
            timeout=10)
        response.raise_for_status()
        data = response.json()
        return [dict(zip(data['columns'], row)) for row in data['results']]
    except (requests.RequestException, KeyError, TypeError) as e:
        print(f'Minutes not loaded: {type(e).__name__}')
        return None


def delete_posthog_people(distinct_ids, posthog_key):
    """Delete these people and all their events. PostHog clears the events some days later."""
    response = requests.post(
        f"{POSTHOG_URL}/api/projects/{os.environ['POSTHOG_PROJECT_ID']}/persons/bulk_delete/",
        headers={'Authorization': f'Bearer {posthog_key}'},
        json={'distinct_ids': distinct_ids, 'delete_events': True, 'delete_recordings': True},
        timeout=10)
    response.raise_for_status()
