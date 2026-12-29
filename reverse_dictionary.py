from flask import Blueprint, abort, session

from answers import current_item, is_solved, reply_to_text, sent_text
from auth_service import login_required
from data_services import get_clue_word
from exercise_run import ExerciseRun
from read_aloud import read_aloud
from word_hints import hints_for, read_hint, show_hint

reverse_dictionary_bp = Blueprint('reverse_dictionary', __name__, url_prefix='/reverse-dictionary')

EXERCISE = 'reverse_dictionary'
# kolay shows the clue, zor reads it aloud
run = ExerciseRun(EXERCISE, 'reverse_dictionary', title='Ters Sözlük',
                  levels={'kolay': 'Yazılı', 'zor': 'Sesli'}, has_word_items=True,
                  session_keys=['reverse_dictionary_clue'])


@reverse_dictionary_bp.route('/')
@login_required
def index():
    if run.reopen():
        return _page()
    if instead := run.instead_of_item():
        return instead
    run.choose_level()
    entry = get_clue_word(session['access_token'], wants_missed=run.wants_missed(),
                          current_word=run.text_on_screen())
    if not entry:
        return run.unavailable()
    # The clue already gives the meaning, so the hints start at the first syllable
    run.open_item(entry['word'], hints=hints_for(entry['word']), accepted=entry['accepted'])
    session['reverse_dictionary_clue'] = entry['clue']
    return _page()


def _page():
    return run.render('reverse_dictionary.html', clue=session['reverse_dictionary_clue'],
                      is_spoken=current_item(EXERCISE)['level'] == 'zor')


@reverse_dictionary_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    return reply_to_text(EXERCISE, sent_text())


@reverse_dictionary_bp.route('/hint', methods=['POST'])
@login_required
def hint():
    return show_hint(EXERCISE)


@reverse_dictionary_bp.route('/listen-hint')
@login_required
def listen_hint():
    return read_hint(EXERCISE)


@reverse_dictionary_bp.route('/listen-clue')
@login_required
def listen_clue():
    return read_aloud(session.get('reverse_dictionary_clue') or abort(404))


@reverse_dictionary_bp.route('/listen')
@login_required
def listen():
    # The sound gives the word away
    if not is_solved(EXERCISE):
        abort(404)
    return read_aloud(current_item(EXERCISE)['expected'])
