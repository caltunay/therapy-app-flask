from supabase import create_client, Client, ClientOptions
from dotenv import load_dotenv
import base64
import json
import os
import time
from flask import redirect, request, session, url_for
from functools import wraps
from consent import CONSENT_VERSION
from supabase_rest import SUPABASE_KEY, SUPABASE_PROJECT_URL

load_dotenv()

# Renew the access token this long before it ends, so it cannot end in the middle of a request
TOKEN_MARGIN_SECONDS = 60

def token_expiry(access_token):
    """Return when an access token ends, in seconds since 1970, or None if it does not say"""
    try:
        payload = access_token.split('.')[1]
        return json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))['exp']
    except (IndexError, KeyError, TypeError, ValueError):
        return None

class AuthService:
    def __init__(self):
        self.url = SUPABASE_PROJECT_URL
        self.key = SUPABASE_KEY

    def _client(self) -> Client:
        """Return a new client. Clients hold a login session, so users must never share one."""
        return create_client(
            self.url,
            self.key,
            # 'implicit' keeps the tokens in the password reset link, where reset_password.html
            # reads them. The library's default sends a code the page cannot use.
            options=ClientOptions(auto_refresh_token=False, persist_session=False,
                                  flow_type='implicit')
        )
    
    def sign_up(self, email: str, password: str, consent: dict) -> dict:
        """Sign up a new user. The consent record is saved on the account."""
        try:
            response = self._client().auth.sign_up({
                "email": email,
                "password": password,
                "options": {"data": consent}
            })
            return {"success": True, "data": response}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def sign_in(self, email: str, password: str) -> dict:
        """Sign in an existing user"""
        try:
            response = self._client().auth.sign_in_with_password({
                "email": email,
                "password": password
            })
            return {"success": True, "data": response}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def sign_out(self, access_token: str) -> dict:
        """Sign out this device only. A family can share one account on several devices."""
        try:
            response = self._client().auth.admin.sign_out(access_token, 'local')
            return {"success": True, "data": response}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def renew_login(self) -> bool:
        """Swap an old access token for a new one. Tokens end after about an hour.

        Returns False only when the login is really over, so a network fault logs nobody out.
        """
        expiry = token_expiry(session['access_token'])
        if expiry is None or expiry - time.time() > TOKEN_MARGIN_SECONDS:
            return True
        refresh_token = session.get('refresh_token')
        if not refresh_token:
            return False
        try:
            new_session = self._client().auth.refresh_session(refresh_token).session
        except Exception as e:
            print(f"Login renewal failed: {type(e).__name__}")
            return getattr(e, 'status', None) not in (400, 401, 403)
        session['access_token'] = new_session.access_token
        session['refresh_token'] = new_session.refresh_token
        return True
    
    def get_user(self, access_token: str) -> dict:
        """Get current user info"""
        try:
            user = self._client().auth.get_user(access_token)
            return {"success": True, "user": user.user}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def save_metadata(self, access_token: str, metadata: dict) -> dict:
        """Save these fields, such as the consent record, on the account that owns this access token"""
        try:
            client = self._client()
            client.auth.set_session(access_token, '')
            response = client.auth.update_user({"data": metadata})
            return {"success": True, "data": response}
        except Exception as e:
            print(f"Account save error: {type(e).__name__}")
            return {"success": False, "error": str(e)}
    
    def reset_password_for_email(self, email: str) -> dict:
        """Send password reset email"""
        try:
            # Get base URL from environment or default to 127.0.0.1
            base_url = os.getenv('BASE_URL', 'http://127.0.0.1:5000')
            response = self._client().auth.reset_password_for_email(
                email,
                {
                    "redirect_to": f"{base_url}/reset-password"
                }
            )
            return {"success": True, "data": response}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def update_password(self, access_token: str, refresh_token: str, new_password: str) -> dict:
        """Update user password"""
        try:
            # For password reset, we need to use both access token and refresh token
            client = self._client()
            client.auth.set_session(access_token, refresh_token)
            
            # Update the user's password
            response = client.auth.update_user({
                "password": new_password
            })
            
            return {"success": True, "data": response}
        except Exception as e:
            print(f"Password update error: {e}")
            return {"success": False, "error": str(e)}

# Initialize auth service
auth_service = AuthService()

def this_page():
    """The address of this page as a relative path, because login() rejects absolute URLs"""
    return request.full_path if request.query_string else request.path

def redirect_to_login():
    return redirect(url_for('login', next=this_page()))

# Signed-in users can open these pages before they agree
CONSENT_EXEMPT_ENDPOINTS = {'consent', 'logout', 'account_deletion.delete_account'}

def login_required(f):
    """Decorator to require login and consent for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or 'access_token' not in session:
            return redirect_to_login()
        # The sound of a hint is loaded while the hint is counted. Only one of the two may renew
        # the login, because a late reply with a new session cookie would undo the other.
        may_renew = not request.path.endswith('/listen-hint')
        # Only a page can send the patient to the login screen. Requests made by a page carry on.
        if may_renew and not auth_service.renew_login() and request.method == 'GET':
            session.clear()
            return redirect_to_login()
        if (session.get('consent_version') != CONSENT_VERSION
                and request.endpoint not in CONSENT_EXEMPT_ENDPOINTS):
            # Only a GET page can be opened again after the user agrees
            next_page = this_page() if request.method == 'GET' else None
            return redirect(url_for('consent', next=next_page))
        return f(*args, **kwargs)
    return decorated_function
