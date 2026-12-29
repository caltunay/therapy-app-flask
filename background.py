"""Do slow network work beside the request, so that one page does not wait for each piece in turn."""
from concurrent.futures import ThreadPoolExecutor

from flask import g

_pool = ThreadPoolExecutor(max_workers=16)


def start(function, *args):
    """Run it in another thread and return its future. It cannot use session, request or g."""
    return _pool.submit(function, *args)


def start_save(function, *args):
    """Like start, but the reply waits for it. The next request must find the saved data."""
    if 'saves' not in g:
        g.saves = []
    g.saves.append(start(function, *args))


def wait_for_saves(response):
    """An after_request function"""
    for save in g.pop('saves', []):
        save.result()
    return response
