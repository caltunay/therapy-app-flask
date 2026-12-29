"""What the patient's saved answers say about the last 7 days.

The İlerlemem tab shows only the good side: words found and words won back. The Aile için page
shows how many answers of each kind every exercise has.
"""
from collections import Counter
from datetime import datetime, timedelta

import requests
from flask import session

from therapy.practice.answers import ANSWER_TABLE, CLOSE, RIGHT, SKIPPED, WRONG
from therapy.practice.daily_session import RUNS, TURKISH_TIME
from therapy.services.supabase_rest import http, patient_headers, table_url
from therapy.shared.text_utils import normalize

RESULTS = [RIGHT, CLOSE, WRONG, SKIPPED]
MISSED = [WRONG, SKIPPED]
# Supabase sends at most 1000 rows at a time
PAGE_SIZE = 1000


def week_answers():
    """The patient's answers from the last 7 days, oldest first. None if they cannot be loaded."""
    midnight = datetime.now(TURKISH_TIME).replace(hour=0, minute=0, second=0, microsecond=0)
    return _load({'timestamp': f'gte.{(midnight - timedelta(days=6)).isoformat()}'})


def missed_answers():
    """Every wrong or skipped answer the patient ever gave to a single word. None if they cannot be loaded."""
    exercises = ','.join(name for name, run in RUNS.items() if run.has_word_items)
    return _load({'result': f"in.({','.join(MISSED)})", 'exercise_name': f'in.({exercises})'})


def words_found(week):
    """Different words answered right, newest first"""
    words = {}
    for answer in reversed(week):
        if answer['result'] == RIGHT and _is_word(answer):
            words.setdefault(normalize(answer['to_be_guessed']), answer['to_be_guessed'])
    return list(words.values())


def words_won_back(week, missed):
    """Words the patient missed before and now gets right, newest first.

    Both answers are from the same exercise: saying a word you see is easier than finding it.
    """
    first_miss = {}
    for answer in missed:
        first_miss.setdefault(_exercise_and_word(answer), answer['timestamp'])
    # Later answers replace earlier ones, so only the last one counts
    last_answers = {_exercise_and_word(answer): answer for answer in week if _is_word(answer)}
    return words_found([
        answer for key, answer in sorted(last_answers.items(), key=lambda item: item[1]['timestamp'])
        if key in first_miss and first_miss[key] < answer['timestamp']])


def count_results(week):
    """How many answers of each kind every exercise has, by exercise name"""
    counts = {exercise: Counter({result: 0 for result in RESULTS}) for exercise in RUNS}
    for answer in week:
        if answer['exercise_name'] in counts:
            counts[answer['exercise_name']][answer['result']] += 1
    return counts


def _is_word(answer):
    run = RUNS.get(answer['exercise_name'])
    return bool(run) and run.has_word_items and answer['level'] != 'cumle'


def _exercise_and_word(answer):
    return answer['exercise_name'], normalize(answer['to_be_guessed'])


def _load(filters):
    rows = []
    try:
        while True:
            response = http.get(
                table_url(ANSWER_TABLE),
                headers=patient_headers(),
                params={
                    'select': 'exercise_name,to_be_guessed,level,result,timestamp',
                    'user_id': f"eq.{session['user_id']}",
                    'order': 'timestamp,id',
                    'limit': PAGE_SIZE,
                    'offset': len(rows),
                    **filters,
                },
                timeout=5)
            response.raise_for_status()
            page = response.json()
            rows += page
            if len(page) < PAGE_SIZE:
                return rows
    except requests.RequestException as e:
        print(f'Answers not loaded: {type(e).__name__} {getattr(e.response, "status_code", "")}')
        return None
