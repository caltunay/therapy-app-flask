from flask import Blueprint, render_template, session

from therapy.exercises.shared_routes import add_listen_route
from therapy.practice.answers import current_item, is_solved, tries_today
from therapy.practice.daily_session import close_step
from therapy.practice.exercise_run import ExerciseRun
from therapy.practice.voice import VOICE_TRIES_A_DAY, reply_to_voice
from therapy.services.auth_service import login_required
from therapy.services.data_services import get_word_or_sentence

word_pronunciation_bp = Blueprint('word_pronunciation', __name__, url_prefix='/word-pronunciation')

EXERCISE = 'word_pronunciation'
run = ExerciseRun(EXERCISE, 'word_pronunciation', title='Telaffuz Çalışması',
                  levels={'kelime': 'Kelime', 'cumle': 'Cümle'}, has_word_items=True)


@word_pronunciation_bp.route('/')
@login_required
def index():
    is_again = run.reopen()
    if is_again and is_solved(EXERCISE):
        return _page()
    if not is_again and (instead := run.instead_of_item()):
        return instead
    if tries_today(EXERCISE) >= VOICE_TRIES_A_DAY:
        # The daily session goes on with the next step
        if run.is_in_session():
            close_step(EXERCISE)
        return render_template('exercise_closed.html', title=run.title, heading='Bugünlük bu kadar',
                               can_go_on=run.is_in_session(),
                               text='Bugün çok konuştun. Telaffuz yarın yine açılacak. '
                                    'Yazarak çalışmaya devam edebilirsin.')
    if is_again:
        return _page()
    level = run.choose_level()
    text = get_word_or_sentence(session['access_token'], EXERCISE, level, wants_missed=run.wants_missed(),
                                current=run.text_on_screen())
    if not text:
        return run.unavailable()
    run.open_item(text)
    return _page()


def _page():
    return run.render('word_pronunciation.html', text=current_item(EXERCISE)['expected'])


@word_pronunciation_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    return reply_to_voice(EXERCISE)


add_listen_route(word_pronunciation_bp, EXERCISE, gives_answer_away=False)
