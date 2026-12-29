"""Let browsers keep CSS and JS for a year. The address holds a hash, so a changed file has a new one."""
import hashlib
import os
from functools import lru_cache

from flask import current_app, request

YEAR_SECONDS = 365 * 24 * 60 * 60


@lru_cache(maxsize=200)
def _hash(path, changed_at):
    with open(path, 'rb') as file:
        return hashlib.sha256(file.read()).hexdigest()[:12]


def _version(filename):
    path = os.path.join(current_app.static_folder, filename)
    try:
        return _hash(path, os.path.getmtime(path))
    except OSError:
        return None


def add_version(endpoint, values):
    """A url_defaults function"""
    if endpoint == 'static' and (version := _version(values['filename'])):
        values.setdefault('v', version)


def keep_versioned(response):
    """An after_request function. An old or made-up version must not be kept under the new content."""
    if (request.endpoint == 'static' and response.status_code in (200, 304)
            and request.args.get('v') == _version(request.view_args['filename'])):
        response.cache_control.no_cache = None
        response.cache_control.public = True
        response.cache_control.max_age = YEAR_SECONDS
        response.cache_control.immutable = True
    return response
