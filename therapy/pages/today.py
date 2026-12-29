"""The Bugün tab: today's session, and picking another exercise for a step."""
from flask import Blueprint, abort, redirect, render_template, request, url_for

from therapy.exercises.catalog import exercise_tile
from therapy.practice import daily_session
from therapy.practice.practice_plan import load_plan
from therapy.services.auth_service import login_required

today_bp = Blueprint('today', __name__)


@today_bp.route('/', methods=['GET'])
@login_required
def index():
    plan = load_plan()
    if plan is None:
        return render_template('index.html', steps=None)
    daily = daily_session.todays_session(plan)
    next_step = daily_session.next_step(daily)
    steps = [{'exercise': step['exercise'], 'done': step['done'], 'is_next': step is next_step,
              'count': daily_session.RUNS[step['exercise']].item_count,
              'is_finished': daily_session.is_finished(step), **exercise_tile(step['exercise'])}
             for step in daily['steps']]
    return render_template('index.html', steps=steps, easy_place=daily_session.swap_suggestion(plan))


@today_bp.route('/bugun')
@login_required
def go_on():
    """Open the daily session where the patient stopped, or at the exercise they tapped"""
    url = daily_session.start_url(request.args.get('egzersiz'))
    return redirect(url) if url else render_template('index.html', steps=None)


@today_bp.route('/bugun/bir-daha', methods=['POST'])
@login_required
def repeat_session():
    daily_session.start_again()
    return redirect(url_for('today.go_on'))


@today_bp.route('/bugun/degistir/<int:number>', methods=['GET', 'POST'])
@login_required
def swap_step(number):
    """Pick another exercise for step 1, 2 or 3"""
    if number not in (1, 2, 3):
        abort(404)
    place = number - 1
    plan = load_plan()
    if plan is None:
        return redirect(url_for('today.index'))
    if request.method == 'POST':
        # Empty means that the app chooses
        exercise = request.form.get('exercise') or None
        if exercise and (exercise not in daily_session.RUNS or not daily_session.RUNS[exercise].is_open()):
            abort(400)
        daily_session.swap(place, exercise)
        return redirect(url_for('today.index'))
    tiles = [{'exercise': exercise, 'is_recommended': exercise in daily_session.RECOMMENDED,
              **exercise_tile(exercise)} for exercise, run in daily_session.RUNS.items() if run.is_open()]
    return render_template('swap_step.html', number=number, tiles=tiles, picked=plan['picks'][place],
                           current=daily_session.todays_session(plan)['steps'][place]['exercise'])


@today_bp.route('/bugun/kalsin', methods=['POST'])
@login_required
def keep_exercise():
    daily_session.refuse_swap(request.form.get('exercise'))
    return redirect(url_for('today.index'))
