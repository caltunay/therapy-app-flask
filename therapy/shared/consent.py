from datetime import datetime, timezone

# Date of the current text in templates/privacy.html, with a number for a second change on one day.
# Change it with the text: everyone is then asked to agree again at their next page.
CONSENT_VERSION = '2026-12-29.3'


def new_consent():
    """Return the record to save when someone agrees now"""
    return {
        'consent_version': CONSENT_VERSION,
        'consent_at': datetime.now(timezone.utc).isoformat(timespec='seconds')
    }
