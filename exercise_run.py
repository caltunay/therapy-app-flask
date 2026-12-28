"""What every exercise made of items shares: levels, progress, skipping and the end screen."""
from flask import make_response, render_template, request, session, url_for

from answers import current_item, start_item
from word_hints import next_hint

# The same number as one step of a daily session
ITEMS = 8


class ExerciseRun:
    """A row of items, one page each. The item number is in the address.

    levels maps each level to its label behind Ayar. The first one is the default.
    """

    def __init__(self, exercise, blueprint, title, levels=None, item_count=ITEMS, number_name='item'):
        self.exercise = exercise
        self.blueprint = blueprint
        self.title = title
        self.levels = levels or {}
        self.item_count = item_count
        self.number_name = number_name
        self.level_key = f'level_{exercise}'
        self.number_key = f'number_{exercise}'

    def choose_level(self):
        """Take the level from the address, or keep the last one. None if the exercise has no levels."""
        if not self.levels:
            return None
        level = request.args.get('level', session.get(self.level_key))
        session[self.level_key] = level if level in self.levels else next(iter(self.levels))
        return session[self.level_key]

    def is_over(self):
        return self.asked_number() > self.item_count

    def finish(self):
        self.open_item('')
        return render_template('exercise_done.html', title=self.title, again_url=self.url('index'),
                               item_number=self.item_count + 1, item_count=self.item_count)

    def open_item(self, expected, data=None, steps=None, accepted=None):
        """Remember the item now on screen, with its hint steps if it has any.

        The item before it counts as skipped if nobody tried it.
        """
        number = self.asked_number()
        # Loading the same item again is not a skip
        asked_for_next = number == session.get(self.number_key, 0) + 1 and number > 1
        session[self.number_key] = number
        start_item(self.exercise, expected, session.get(self.level_key),
                   asked_for_next=asked_for_next, data=data, steps=steps,
                   accepted=accepted)

    def render(self, template, **context):
        """Show the open item on the exercise screen"""
        number = session[self.number_key]
        options = [{'label': label, 'url': self.url('index', level=level),
                    'is_current': level == session[self.level_key]}
                   for level, label in self.levels.items()]
        response = make_response(render_template(
            template, title=self.title, options=options,
            item_id=current_item(self.exercise)['id'], next_hint=next_hint(self.exercise),
            item_number=number, item_count=self.item_count,
            next_url=self.url('index', **{self.number_name: number + 1}), **context))
        # Going back must load a new item. An old page no longer matches the login session.
        response.headers['Cache-Control'] = 'no-store'
        return response

    def unavailable(self):
        """Shown when the words cannot be loaded"""
        return render_template('exercise_closed.html', title=self.title, heading='Şu an açılamadı',
                               text='Biraz sonra bir daha dene.'), 503

    def asked_number(self):
        return max(request.args.get(self.number_name, 1, type=int), 1)

    def url(self, page, **params):
        return url_for(f'{self.blueprint}.{page}', **params)
