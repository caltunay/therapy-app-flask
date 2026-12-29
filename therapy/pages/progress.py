"""The İlerlemem tab, and the Aile için page behind it."""
from flask import Blueprint, render_template, session

from therapy.exercises.catalog import exercise_tile
from therapy.practice import daily_session
from therapy.practice.answer_history import (
    count_results, missed_answers, week_answers, words_found, words_won_back
)
from therapy.practice.practice_plan import load_plan
from therapy.practice.weekly_minutes import last_seven_days
from therapy.services.auth_service import login_required
from therapy.services.posthog import get_user_session_analytics
from therapy.shared import background

progress_bp = Blueprint('progress', __name__)


@progress_bp.route('/ilerlemem')
@login_required
def index():
    # PostHog is slow, so the answers are loaded in the meantime
    analytics = background.start(get_user_session_analytics, session['user_id'])
    week = week_answers()
    missed = missed_answers() if week else []
    analytics_data = analytics.result()
    # None means the minutes could not be loaded, which is not the same as 0 minutes
    days = None if analytics_data is None else last_seven_days(analytics_data)
    return render_template('progress.html', days=days, words_failed=week is None or missed is None,
                           found=words_found(week or []),
                           won_back=words_won_back(week or [], missed or []))


@progress_bp.route('/ilerlemem/aile')
@login_required
def family():
    """Aile için: the level and the answers of each exercise in the last 7 days"""
    week = week_answers()
    if week is None:
        return render_template('family.html', exercises=None)
    plan = load_plan()
    counts = count_results(week)
    exercises = [{'counts': counts[exercise], 'level': level_label(run, plan), **exercise_tile(exercise)}
                 for exercise, run in daily_session.RUNS.items()]
    return render_template('family.html', exercises=exercises)


def level_label(run, plan):
    """The patient's level in an exercise. None if it has no levels or the plan cannot be loaded."""
    if plan is None or not run.levels:
        return None
    # Without a saved level, the patient is at the first one
    return run.levels.get(plan['levels'].get(run.exercise), next(iter(run.levels.values())))
