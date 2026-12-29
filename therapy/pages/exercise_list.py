"""The Egzersizler tab."""
from flask import Blueprint, render_template

from therapy.exercises.catalog import EXERCISES
from therapy.services.auth_service import login_required

exercise_list_bp = Blueprint('exercise_list', __name__)


@exercise_list_bp.route('/egzersizler')
@login_required
def index():
    return render_template('exercises.html', exercises=EXERCISES)
