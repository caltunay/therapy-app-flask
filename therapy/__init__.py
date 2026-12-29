"""The Turkish aphasia practice app. See README.md for what each folder holds."""
import os

from flask import Flask, request, session

from therapy import config
from therapy.exercises.catalog import EXERCISE_BLUEPRINTS
from therapy.pages import PAGE_BLUEPRINTS
from therapy.pages.menu import text_size
from therapy.shared import background, static_files
from therapy.shared.consent import CONSENT_VERSION


def create_app():
    app = Flask(__name__)
    app.secret_key = config.SESSION_SECRET_KEY
    for blueprint in [*PAGE_BLUEPRINTS, *EXERCISE_BLUEPRINTS]:
        app.register_blueprint(blueprint)
    app.after_request(background.wait_for_saves)
    app.url_defaults(static_files.add_version)
    app.after_request(static_files.keep_versioned)
    app.context_processor(shared_values)
    return app


def shared_values():
    """What every template can use"""
    has_consent = session.get('consent_version') == CONSENT_VERSION
    return {
        'POSTHOG_PROJECT_KEY': os.getenv('POSTHOG_PROJECT_KEY'),
        'posthog_account_id': session.get('user_id') if has_consent else None,
        'is_in_session': 'bugun' in request.args,
        'text_size': text_size(),
    }
