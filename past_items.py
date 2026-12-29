"""The items the patient has just seen in one exercise, so that going back shows the same ones.

They are in a cookie of their own, because the login session has no room for them. The browser sends
it only to the pages of that exercise. It is signed, holds the newest items that fit, and ends when
the browser closes. exercise_run.py decides what goes in.
"""
from flask import after_this_request, current_app, g, request, session, url_for
from itsdangerous import BadSignature, URLSafeSerializer

# Together with the login session (up to 4096) this must stay under 8190, the longest header
# the server takes
MAX_COOKIE_LENGTH = 3000


def load(exercise):
    """The items seen, oldest first. Changes to the list need save."""
    if 'past_items' not in g:
        g.past_items = {}
    if exercise not in g.past_items:
        g.past_items[exercise] = _read(exercise)
    return g.past_items[exercise]


def _read(exercise):
    try:
        return _signer(exercise).loads(request.cookies.get(_name(exercise), ''))
    except BadSignature:
        return []


def save(exercise, blueprint):
    """Send the list to the browser with the reply, as it is then"""
    if g.get('will_send_past_items'):
        return
    g.will_send_past_items = True
    path = _path(blueprint)

    @after_this_request
    def add_cookie(response):
        response.set_cookie(_name(exercise), _pack(exercise), path=path, httponly=True, samesite='Lax')
        return response


def _pack(exercise):
    """The oldest items go if the list is too long"""
    past = load(exercise)
    text = _signer(exercise).dumps(past)
    while len(text) > MAX_COOKIE_LENGTH:
        del past[0]
        text = _signer(exercise).dumps(past)
    return text


def forget(response, runs):
    """Remove the items of every exercise from this browser"""
    for run in runs:
        response.delete_cookie(_name(run.exercise), path=_path(run.blueprint), httponly=True, samesite='Lax')
    return response


def _name(exercise):
    return f'past_{exercise}'


def _path(blueprint):
    return url_for(f'{blueprint}.index').rstrip('/')


def _signer(exercise):
    # The account is part of it, so another account on this browser cannot read the items
    return URLSafeSerializer(current_app.secret_key, salt=f"past-items-{exercise}-{session.get('user_id')}")
