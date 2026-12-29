"""Delete one account: its PostHog data, its family photos, then its login. Saved answers go with the login.

The login goes last. If anything before it fails, the account still exists and the patient can try again.
The other way round, nobody could log in again to finish the job.
"""
import os

import requests
from botocore.exceptions import BotoCoreError, ClientError
from flask import Blueprint, render_template, request, session

from therapy.services.auth_service import auth_service, login_required
from therapy.services.family_photo_store import delete_files, find_files
from therapy.services.posthog import delete_posthog_people

account_deletion_bp = Blueprint('account_deletion', __name__)

WRONG_PASSWORD_ERROR = 'Şifre yanlış. Hesabınız silinmedi.'
NOT_DELETED_ERROR = 'Hesabınız şu an silinemedi. Lütfen daha sonra tekrar deneyin.'


@account_deletion_bp.route('/hesabimi-sil', methods=['GET', 'POST'])
@login_required
def delete_account():
    if request.method == 'GET':
        return render_template('delete_account.html')

    result = auth_service.sign_in(session['user_email'], request.form.get('password', ''))
    if not result['success']:
        wrong_password = 'Invalid login credentials' in result['error']
        return render_template('delete_account.html',
                               error=WRONG_PASSWORD_ERROR if wrong_password else NOT_DELETED_ERROR)
    # The account the password belongs to, not the one the browser says it is
    account_id = result['data'].user.id

    try:
        # Both keys are read before anything is deleted, so a missing one deletes nothing
        service_key = os.environ['SUPABASE_SERVICE_KEY']
        posthog_key = os.environ['POSTHOG_PERSON_API_KEY']
        check_service_key(account_id, service_key)
        photo_files = find_files(account_id)
        delete_posthog_people([account_id], posthog_key)
        delete_files(photo_files)
        delete_login(account_id, service_key)
    except (KeyError, requests.RequestException, BotoCoreError, ClientError) as e:
        # Only the error type: the full message can hold personal data
        print(f'Account not deleted: {type(e).__name__} '
              f'{getattr(getattr(e, "response", None), "status_code", "")}')
        return render_template('delete_account.html', error=NOT_DELETED_ERROR)

    session.clear()
    return render_template('delete_account.html', deleted=True)


def call_login_admin(method, account_id, service_key):
    return requests.request(
        method,
        f"{os.environ['SUPABASE_PROJECT_URL']}/auth/v1/admin/users/{account_id}",
        # A new-style secret key (sb_secret_...) is not a token, so it goes on this header only
        headers={'apikey': service_key},
        timeout=10)


def check_service_key(account_id, service_key):
    """Fail now if the key does not work, before any data is deleted"""
    call_login_admin('GET', account_id, service_key).raise_for_status()


def delete_login(account_id, service_key):
    """Delete the login. The database deletes the saved answers with it."""
    try:
        response = call_login_admin('DELETE', account_id, service_key)
    except requests.RequestException:
        # The reply was lost, but the login may be gone. Asking again gives a clear answer.
        response = call_login_admin('DELETE', account_id, service_key)
    if response.status_code != 404:
        response.raise_for_status()
