"""Delete one account: its PostHog data, its family photos, then its login. Saved answers go with the login.

The login goes last. If anything before it fails, the account still exists and the patient can try again.
The other way round, nobody could log in again to finish the job.
"""
import os

import click
import requests
from botocore.exceptions import BotoCoreError, ClientError
from flask import Blueprint, render_template, request, session
from flask.cli import with_appcontext

from auth_service import auth_service, login_required
from family_photos import delete_files, find_files

account_deletion_bp = Blueprint('account_deletion', __name__, cli_group=None)

POSTHOG_URL = 'https://eu.posthog.com'
# PostHog's own limit for one bulk delete
POSTHOG_BATCH = 1000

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


def delete_posthog_people(distinct_ids, posthog_key):
    """Delete these people and all their events. PostHog clears the events some days later."""
    response = requests.post(
        f"{POSTHOG_URL}/api/projects/{os.environ['POSTHOG_PROJECT_ID']}/persons/bulk_delete/",
        headers={'Authorization': f'Bearer {posthog_key}'},
        json={'distinct_ids': distinct_ids, 'delete_events': True, 'delete_recordings': True},
        timeout=10)
    response.raise_for_status()


def find_email_profiles():
    """Return (email, sites) for each old profile that used an email as its ID"""
    response = requests.post(
        f"{POSTHOG_URL}/api/projects/{os.environ['POSTHOG_PROJECT_ID']}/query/",
        headers={'Authorization': f"Bearer {os.environ['POSTHOG_QUERY_API_KEY']}"},
        json={'query': {'kind': 'HogQLQuery', 'query': f"""
            select
                distinct_id
              , groupUniqArray(properties.$host) as sites
            from
                events
            where true
                and distinct_id like '%@%'
            group by distinct_id
            limit {POSTHOG_BATCH}
        """}},
        timeout=60)
    response.raise_for_status()
    return response.json()['results']


@account_deletion_bp.cli.command('delete-email-profiles')
@click.option('--delete', is_flag=True, help='Really delete. Without this it only counts.')
@with_appcontext
def delete_email_profiles(delete):
    """One-time job: delete the PostHog profiles from when the app sent emails (issue #39)."""
    profiles = find_email_profiles()
    sites = sorted({site for _, profile_sites in profiles for site in profile_sites if site})
    # Never print the emails: this output lands in the server logs
    click.echo(f"{len(profiles)} email profiles, seen on: {', '.join(sites) or 'no site'}")
    if len(profiles) == POSTHOG_BATCH:
        click.echo('There may be more. Run this again after PostHog has cleared these.')
    if delete and profiles:
        delete_posthog_people([email for email, _ in profiles],
                              os.environ['POSTHOG_PERSON_API_KEY'])
        click.echo('Deleted. PostHog clears their events some days later.')
