from flask import Blueprint, render_template, request, url_for

from therapy.services.auth_service import login_required

breathing_bp = Blueprint('breathing_bp', __name__, url_prefix='/breathing')

# Seconds for each part of a breath: in, hold, out
SPEEDS = {3: 'Kısa, 3 sn', 5: 'Uzun, 5 sn'}
DEFAULT_SPEED = 3


@breathing_bp.route('/')
@login_required
def index():
    seconds = request.args.get('seconds', type=int)
    if seconds not in SPEEDS:
        seconds = DEFAULT_SPEED
    options = [{'label': label, 'url': url_for('breathing_bp.index', seconds=speed),
                'is_current': speed == seconds}
               for speed, label in SPEEDS.items()]
    return render_template('breathing.html', seconds=seconds, options=options)
