"""The daily session: which three exercises, how far the patient is, and when a level moves.

A step is saved as {'exercise', 'done', 'good', 'missed_item', 'level_was_changed'}, and 'new_level'
if it moved the level up. done counts finished items. good counts the ones that were right on the first try without hints. missed_item is
the number of the last item with a wrong try or a hint, so opening it again does not wipe that out.
"""
from datetime import datetime, timedelta, timezone

from flask import url_for

from therapy.practice.practice_plan import load_plan, save_plan

TURKISH_TIME = timezone(timedelta(hours=3))

# The app's own choice for each step. It takes the next one in the row each session.
DEFAULTS = [
    ['word_guessing', 'reverse_dictionary'],
    ['hear_and_tap', 'pronunciation_game'],
    ['bosluk', 'word_pronunciation', 'phrases', 'memory',
     'bosluk', 'word_pronunciation', 'phrases', 'image_memory', 'opposites'],
]
RECOMMENDED = DEFAULTS[0] + DEFAULTS[1]

# How many good items move the level up, and how many or fewer move it down, by number of items
UP_AND_DOWN = {8: (7, 3), 3: (3, 0)}
STRONG_STEPS_FOR_A_SWAP = 3

# Every exercise a step can hold, by name. exercises/catalog.py fills it.
RUNS = {}


def today():
    return datetime.now(TURKISH_TIME).date().isoformat()


def is_finished(step):
    return step['done'] >= RUNS[step['exercise']].item_count


def todays_session(plan):
    """Today's session, or a new one if the patient has not started yet. It is not saved here."""
    last = plan['daily_session']
    if last and last['date'] == today():
        return last
    number = last['number'] + 1 if last else 0
    exercises = list(plan['picks'])
    for place in range(3):
        if not exercises[place]:
            exercises[place] = _app_choice(place, number, exercises)
    return {'date': today(), 'number': number, 'opened': None,
            'steps': [_new_step(exercise) for exercise in exercises]}


def next_step(daily):
    """The step to go on with: the one opened last, or else the first not finished. None if all are."""
    left = [step for step in daily['steps'] if not is_finished(step)]
    # Sessions saved before steps could be picked have no opened exercise
    opened = [step for step in left if step['exercise'] == daily.get('opened')]
    return next(iter(opened + left), None)


def start_url(exercise=None):
    """The address of the first item not done yet, in this exercise if its step is not finished.

    None if the plan cannot be loaded or saved. When all steps are finished, this is the Bugün tab.
    """
    plan = load_plan()
    if plan is None:
        return None
    daily = todays_session(plan)
    picked = [step for step in daily['steps'] if step['exercise'] == exercise and not is_finished(step)]
    step = next(iter(picked), None) or next_step(daily)
    if not step:
        return url_for('today.index')
    # Without a saved session, the exercise would send the patient back here
    if daily.get('opened') != step['exercise']:
        daily['opened'] = step['exercise']
        if not _save_session(plan, daily):
            return None
    run = RUNS[step['exercise']]
    return url_for(f'{run.blueprint}.index', bugun=1, **{run.number_name: step['done'] + 1})


def start_again():
    """Do the same three exercises once more today, if all are finished"""
    plan = load_plan()
    if plan is None:
        return
    daily = todays_session(plan)
    if all(is_finished(step) for step in daily['steps']):
        daily['steps'] = [_new_step(step['exercise']) for step in daily['steps']]
        daily['opened'] = None
        _save_session(plan, daily)


def swap(place, exercise):
    """Put another exercise in a step, today and from now on. None lets the app choose again.

    One that is already in another step trades places with this one.
    """
    plan = load_plan()
    if plan is None:
        return
    daily = todays_session(plan)
    steps = daily['steps']
    old = steps[place]['exercise']
    plan['picks'][place] = exercise
    plan['strong_steps'].pop(old, None)
    new = exercise or _app_choice(place, daily['number'], _others(daily, place))
    other = next((number for number, step in enumerate(steps) if step['exercise'] == new), None)
    if other is None:
        steps[place] = _new_step(new)
    elif other != place:
        steps[place], steps[other] = steps[other], steps[place]
        if plan['picks'][other]:
            plan['picks'][other] = old
    _save_session(plan, daily)


def swap_suggestion(plan):
    """The place of a step that has become easy for the patient, or None"""
    for place, step in enumerate(todays_session(plan)['steps']):
        if plan['strong_steps'].get(step['exercise'], 0) >= STRONG_STEPS_FOR_A_SWAP:
            return place
    return None


def refuse_swap(exercise):
    """Suggest it again only after three more strong sessions"""
    plan = load_plan()
    if plan and plan['strong_steps'].pop(exercise, None):
        save_plan(plan)


def find_step(exercise):
    """The step of today's saved session that holds this exercise, or None"""
    plan = load_plan()
    daily = plan and plan['daily_session']
    if not daily or daily['date'] != today():
        return None
    return next((step for step in daily['steps'] if step['exercise'] == exercise), None)


def finish_item(exercise, item):
    """Count an item of the daily session once. After the last one the level may move."""
    if not item.get('step_item'):
        return
    step = find_step(exercise)
    if not step or item.get('step_item') != step['done'] + 1:
        return
    step['done'] += 1
    is_good = item['result'] == 'right' and step['missed_item'] != step['done']
    step['good'] += int(is_good)
    plan = load_plan()
    if is_finished(step):
        _judge(plan, step)
    save_plan(plan)


def miss_item(exercise, item):
    """Remember that the open item had a wrong try or a hint"""
    number = item.get('step_item')
    # Outside the daily session there is no need to load the plan
    if not number:
        return
    step = find_step(exercise)
    if step and number == step['done'] + 1 and step['missed_item'] != number:
        step['missed_item'] = number
        save_plan(load_plan())


def close_step(exercise):
    """End a step the patient cannot go on with today. Its level stays."""
    step = find_step(exercise)
    if step and not is_finished(step):
        step['done'] = RUNS[exercise].item_count
        save_plan(load_plan())


def change_level(exercise, level):
    """The patient chose a level behind Ayar"""
    plan = load_plan()
    # Without a saved level, the patient is at the first one
    if plan is None or plan['levels'].get(exercise, next(iter(RUNS[exercise].levels))) == level:
        return
    plan['levels'][exercise] = level
    step = find_step(exercise)
    if step and step['done'] and not is_finished(step):
        step['level_was_changed'] = True
    save_plan(plan)


def _new_step(exercise):
    return {'exercise': exercise, 'done': 0, 'good': 0, 'missed_item': 0, 'level_was_changed': False}


def _others(daily, place):
    return [step['exercise'] for number, step in enumerate(daily['steps']) if number != place]


def _app_choice(place, number, taken):
    """The next exercise in the row for this step that is not in another step"""
    row = DEFAULTS[place]
    choices = row[number % len(row):] + row + list(RUNS)
    return next(exercise for exercise in choices if exercise not in taken)


def _save_session(plan, daily):
    plan['daily_session'] = daily
    return save_plan(plan)


def _judge(plan, step):
    """Move the level after a finished step, and count strong sessions at the top level"""
    # The items were not all at one level, so they say little about it
    if step['level_was_changed']:
        return
    exercise = step['exercise']
    levels = list(RUNS[exercise].levels)
    level = plan['levels'].get(exercise)
    place = levels.index(level) if level in levels else 0
    up, down = UP_AND_DOWN[RUNS[exercise].item_count]
    # An exercise without levels is always at the top
    is_top = place >= len(levels) - 1
    if step['good'] >= up and is_top:
        plan['strong_steps'][exercise] = plan['strong_steps'].get(exercise, 0) + 1
        return
    plan['strong_steps'].pop(exercise, None)
    if step['good'] >= up:
        plan['levels'][exercise] = levels[place + 1]
        # The end screen celebrates it. A lower level gets no message.
        step['new_level'] = levels[place + 1]
    elif step['good'] <= down and place > 0:
        plan['levels'][exercise] = levels[place - 1]
