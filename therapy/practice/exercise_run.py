"""What every exercise made of items shares: levels, progress, skipping and the end screen."""
from flask import make_response, redirect, render_template, request, session, url_for

from therapy.practice import daily_session, past_items
from therapy.practice.answers import current_item, is_solved, right_reply, start_item
from therapy.practice.practice_plan import load_plan
from therapy.practice.tap_choices import is_over, over_reply, wrong_places
from therapy.practice.word_hints import hints_so_far, next_hint

# The same number as one step of a daily session
ITEMS = 8


class ExerciseRun:
    """A row of items, one page each. The item number is in the address.

    In the daily session the address also has bugun=1, and the run is one step of the session.
    levels maps each level to its label behind Ayar, easiest first. Everyone starts at the first.
    has_word_items says the items are single words, which İlerlemem lists. The level 'cumle' is left out there.
    session_keys name what else the exercise keeps in the login session about the item on screen.

    Every item has its own address, with its id. Going back or loading the page again opens that
    address, and reopen brings the item back as the patient left it. See past_items.py.
    """

    def __init__(self, exercise, blueprint, title, levels=None, item_count=ITEMS, number_name='item',
                 has_word_items=False, session_keys=()):
        self.exercise = exercise
        self.blueprint = blueprint
        self.title = title
        self.levels = levels or {}
        self.item_count = item_count
        self.number_name = number_name
        self.has_word_items = has_word_items
        self.session_keys = session_keys
        self.level_key = f'level_{exercise}'
        self.number_key = f'number_{exercise}'
        daily_session.RUNS[exercise] = self

    def reopen(self):
        """Put the item named in the address back on screen. False if it names none or it is gone."""
        asked = request.args.get('id')
        past = past_items.load(self.exercise)
        entry = next((entry for entry in past if entry['id'] == asked), None)
        if not entry:
            return False
        item = current_item(self.exercise)
        if not item or item['id'] != asked:
            if not entry['item']:
                return False
            self._put_away()
            item = entry['item']
            # Only the newest item can still count for the daily session
            if entry is not past[-1]:
                item['step_item'] = None
            session[f'item_{self.exercise}'] = item
            session.update(entry['more'])
        session[self.number_key] = entry['number']
        if self.levels:
            session[self.level_key] = entry['level']
        return True

    def _put_away(self):
        """Keep the open item as it is now, for when the patient comes back to it"""
        item = current_item(self.exercise)
        for entry in past_items.load(self.exercise):
            if item and entry['id'] == item['id']:
                entry['item'] = item
                entry['more'] = {key: session[key] for key in self.session_keys if key in session}
        past_items.save(self.exercise, self.blueprint)

    def _next_url(self, item_id, number):
        """The next item. After going back, that is the one the patient has already seen there."""
        params = {self.number_name: number + 1}
        past = past_items.load(self.exercise)
        place = next((place for place, entry in enumerate(past) if entry['id'] == item_id), len(past))
        for entry in past[place + 1:]:
            # The row was started again
            if entry['number'] < number:
                break
            if entry['number'] == number + 1:
                params['id'] = entry['id']
        return self.url('index', **params)

    def instead_of_item(self):
        """What to show if the asked item does not exist or is not the next one. None to go on."""
        if self.is_in_session():
            if load_plan() is None:
                return self.unavailable()
            self._finish_item_left_behind()
            step = daily_session.find_step(self.exercise)
            # An old page or another device. The step knows the right place.
            if not step or self.asked_number() != step['done'] + 1:
                return redirect(url_for('today.go_on', egzersiz=self.exercise))
        return self.finish() if self.is_over() else None

    def _finish_item_left_behind(self):
        """Geç leaves an item without a right answer. It still counts as done."""
        item = current_item(self.exercise)
        if item and item.get('step_item') == self.asked_number() - 1:
            daily_session.finish_item(self.exercise, item)

    def choose_level(self):
        """Take the level from the address, or the patient's own. None if the exercise has no levels."""
        if not self.levels:
            return None
        plan = load_plan()
        asked = request.args.get('level')
        if asked in self.levels:
            daily_session.change_level(self.exercise, asked)
            level = asked
        elif plan is not None:
            level = plan['levels'].get(self.exercise)
        else:
            level = session.get(self.level_key)
        session[self.level_key] = level if level in self.levels else next(iter(self.levels))
        return session[self.level_key]

    def wants_missed(self):
        """Every second item may be one the patient missed before, so at most half of them are"""
        return self.asked_number() % 2 == 0

    def text_on_screen(self):
        """The word or sentence of the open item, which may not be saved yet. None if there is none."""
        item = current_item(self.exercise)
        return item['expected'] if item else None

    def is_open(self):
        """If the patient can do this exercise now"""
        return True

    def row_length(self):
        """How many items this row has. A step of the daily session always has item_count."""
        return self.item_count

    def is_in_session(self):
        return 'bugun' in request.args

    def is_over(self):
        return self.asked_number() > self.row_length()

    def finish(self):
        self.open_item('')
        return render_template('exercise_done.html', title=self.title, again_url=self.url('index'),
                               item_number=self.row_length() + 1, item_count=self.row_length(),
                               next_title=self._next_title(), new_level=self._new_level())

    def _new_level(self):
        """The label of the level this step of the daily session just moved up to, or None"""
        step = daily_session.find_step(self.exercise) if self.is_in_session() else None
        return self.levels.get(step.get('new_level')) if step else None

    def _next_title(self):
        """The name of the next exercise in the daily session, or None"""
        if not self.is_in_session():
            return None
        step = daily_session.next_step(daily_session.todays_session(load_plan()))
        return daily_session.RUNS[step['exercise']].title if step else None

    def open_item(self, expected, data=None, hints=None, accepted=None):
        """Remember the item now on screen, with its hints if it has any.

        The item before it counts as skipped if nobody tried it.
        """
        self._put_away()
        number = self.asked_number()
        # Loading the same item again is not a skip
        asked_for_next = number == session.get(self.number_key, 0) + 1 and number > 1
        session[self.number_key] = number
        start_item(self.exercise, expected, session.get(self.level_key),
                   asked_for_next=asked_for_next, data=data, hints=hints,
                   accepted=accepted, step_item=number if self.is_in_session() else None)

    def so_far(self):
        """What the page needs to show an item the patient already worked on"""
        item = current_item(self.exercise)
        if 'choices' in (item['data'] or {}):
            reply = over_reply(self.exercise) if is_over(self.exercise) else None
        else:
            reply = right_reply(self.exercise) if is_solved(self.exercise) else None
        return {'reply': reply, 'wrong_places': wrong_places(self.exercise),
                'hints': hints_so_far(self.exercise)}

    def render(self, template, page='index', **context):
        """Show the open item on the exercise screen, with what the patient already did"""
        number = session[self.number_key]
        item = current_item(self.exercise)
        past = past_items.load(self.exercise)
        if all(entry['id'] != item['id'] for entry in past):
            past.append({'id': item['id'], 'number': number, 'level': session.get(self.level_key),
                         'item': None, 'more': {}})
            past_items.save(self.exercise, self.blueprint)
        # A new level starts the row again, but a step of the daily session goes on
        place = {self.number_name: number} if self.is_in_session() else {}
        options = [{'label': label, 'url': self.url('index', level=level, **place),
                    'is_current': level == session[self.level_key]}
                   for level, label in self.levels.items()]
        response = make_response(render_template(
            template, title=self.title, options=options,
            item_id=item['id'], so_far=self.so_far(), next_hint=next_hint(self.exercise),
            item_number=number, item_count=self.row_length(),
            next_url=self._next_url(item['id'], number),
            address=self.url(page, **{self.number_name: number, 'id': item['id']}), **context))
        # Going back must ask the server. An old page no longer matches the login session.
        response.headers['Cache-Control'] = 'no-store'
        return response

    def unavailable(self):
        """Shown when the words cannot be loaded"""
        return render_template('exercise_closed.html', title=self.title, heading='Şu an açılamadı',
                               text='Biraz sonra bir daha dene.'), 503

    def asked_number(self):
        return max(request.args.get(self.number_name, 1, type=int), 1)

    def url(self, page, **params):
        """The address of a page of this exercise. It stays in the daily session."""
        if self.is_in_session():
            params['bugun'] = 1
        return url_for(f'{self.blueprint}.{page}', **params)
