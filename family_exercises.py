"""Two exercises with the patient's own photos: name the person (Bu Kim?), and hear a name and
tap the photo (Yakınımı Bul). See family_photos.py for the photos.
"""
import random
from datetime import datetime, timedelta, timezone

from flask import Blueprint, abort, render_template, request, session, url_for

from answers import current_item, is_solved, reply_to_text, sent_text
from auth_service import login_required
from daily_session import close_step
from data_services import get_last_answers
from exercise_run import ExerciseRun
from family_photos import OTHER, load_photos, photo_url
from read_aloud import read_aloud
from tap_choices import reply_to_tap
from word_hints import hints_for, read_hint, show_hint
from word_pronunciation import reply_to_voice

family_naming_bp = Blueprint('family_naming', __name__, url_prefix='/bu-kim')
family_tap_bp = Blueprint('family_tap', __name__, url_prefix='/yakinimi-bul')

NAMING = 'family_naming'
TAP = 'family_tap'
# How many photos to choose from. With only 3 photos, zor shows all 3.
CHOICES = {'kolay': 2, 'zor': 4}


class FamilyRun(ExerciseRun):
    """A row with the patient's own photos. It opens once there are min_photos."""

    def __init__(self, *args, min_photos, **kwargs):
        super().__init__(*args, **kwargs)
        self.min_photos = min_photos

    def is_open(self):
        return len(load_photos() or []) >= self.min_photos

    def row_length(self):
        # Outside the daily session each photo comes once, so one photo is not asked 8 times
        if self.is_in_session() or not load_photos():
            return self.item_count
        return min(self.item_count, len(load_photos()))

    def instead_of_item(self):
        if load_photos() is None:
            return self.unavailable()
        if not self.is_open():
            return self._closed()
        return super().instead_of_item()

    def _closed(self):
        # The daily session goes on with the next step
        if self.is_in_session():
            close_step(self.exercise)
        count = len(load_photos())
        return render_template(
            'exercise_closed.html', title=self.title, heading='Önce fotoğraf ekle',
            text=f'Bu egzersiz {self.min_photos} fotoğrafla açılır. Şu an {count} fotoğraf var.',
            can_go_on=self.is_in_session(),
            action_url=url_for('family_photos.index'), action_name='Fotoğraf ekle')

    def next_photo(self):
        """Never seen first, then seen longest ago, as in the other exercises.

        Every second item may first be one the patient missed at least 3 days ago.
        """
        answers = get_last_answers(session['access_token'], self.exercise)
        three_days_ago = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()

        def place(photo):
            answer = answers.get(photo['name'])
            if not answer:
                return True, '', random.random()
            is_due = self.wants_missed() and answer['is_missed'] and answer['seen_at'] < three_days_ago
            return not is_due, answer['seen_at'], random.random()

        # The one on screen comes again only if it is the only one
        others = [photo for photo in load_photos() if photo['name'] != self.text_on_screen()]
        return min(others or load_photos(), key=place)


naming_run = FamilyRun(NAMING, 'family_naming', title='Bu Kim?', min_photos=1, has_word_items=True)
tap_run = FamilyRun(TAP, 'family_tap', title='Yakınımı Bul', min_photos=3, has_word_items=True,
                    levels={'kolay': 'Kolay', 'zor': 'Zor'})


@family_naming_bp.route('/')
@login_required
def index():
    if instead := naming_run.instead_of_item():
        return instead
    photo = naming_run.next_photo()
    # "Diğer" says nothing about who it is
    relation = photo['relation'] if photo['relation'] != OTHER else None
    naming_run.open_item(photo['name'], hints=hints_for(photo['name'], relation=relation))
    return naming_run.render('family_naming.html', image_url=photo_url(photo), can_speak=True)


@family_naming_bp.route('/answer', methods=['POST'])
@login_required
def answer():
    if 'audio' in request.files:
        return reply_to_voice(NAMING)
    return reply_to_text(NAMING, sent_text())


@family_naming_bp.route('/hint', methods=['POST'])
@login_required
def hint():
    return show_hint(NAMING)


@family_naming_bp.route('/listen-hint')
@login_required
def listen_hint():
    return read_hint(NAMING)


@family_naming_bp.route('/listen')
@login_required
def listen():
    # The sound gives the name away
    if not is_solved(NAMING):
        abort(404)
    return read_aloud(current_item(NAMING)['expected'])


@family_tap_bp.route('/', endpoint='index')
@login_required
def tap_index():
    if instead := tap_run.instead_of_item():
        return instead
    count = CHOICES[tap_run.choose_level()]
    photo = tap_run.next_photo()
    others = [other for other in load_photos() if other != photo]
    choices = [photo, *random.sample(others, min(count - 1, len(others)))]
    random.shuffle(choices)
    tap_run.open_item(photo['name'], data={'choices': [choice['name'] for choice in choices]})
    return tap_run.render('family_tap.html', image_urls=[photo_url(choice) for choice in choices])


@family_tap_bp.route('/answer', methods=['POST'], endpoint='answer')
@login_required
def tap_answer():
    return reply_to_tap(TAP)


@family_tap_bp.route('/listen', endpoint='listen')
@login_required
def tap_listen():
    return read_aloud((current_item(TAP) or abort(404))['expected'])
