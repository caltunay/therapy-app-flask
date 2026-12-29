"""Pick the patient's next item for an exercise that keeps its items in a Python file.

The exercises with their items in Supabase pick there instead, in the same order. See next_word
in supabase/migrations.
"""
import random
from datetime import datetime, timedelta, timezone

from flask import session

from therapy.services.data_services import get_last_answers

# A missed item comes back once this much time has passed
MISSED_COMES_BACK_AFTER = timedelta(days=3)


def pick_next(exercise, items, wants_missed, current):
    """Pick one of the items, which are the texts saved as the expected answer.

    Never seen ones come first, then the one seen longest ago. wants_missed puts one the patient
    missed some days ago before them. current is the item on screen, which may not be saved yet.
    Without the patient's answers, the pick is random.
    """
    answers = get_last_answers(session['access_token'], exercise) or []
    last_answers = {answer['item']: answer for answer in answers}
    missed_before = datetime.now(timezone.utc) - MISSED_COMES_BACK_AFTER

    def order(item):
        answer = last_answers.get(item)
        if not answer:
            return 1, 0, random.random()
        seen_at = datetime.fromisoformat(answer['seen_at'])
        comes_back = wants_missed and answer['is_missed'] and seen_at < missed_before
        return 0 if comes_back else 2, seen_at.timestamp(), random.random()

    return min((item for item in items if item != current), key=order)
