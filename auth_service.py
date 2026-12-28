from supabase import create_client, Client, ClientOptions
from dotenv import load_dotenv
import os
from flask import redirect, request, session, url_for
from functools import wraps
from consent import CONSENT_VERSION

load_dotenv()

class AuthService:
    def __init__(self):
        self.url = os.getenv('SUPABASE_PROJECT_URL')
        self.key = os.getenv('SUPABASE_ANON_PUBLIC_KEY')

    def _client(self) -> Client:
        """Return a new client. Clients hold a login session, so users must never share one."""
        return create_client(
            self.url,
            self.key,
            options=ClientOptions(auto_refresh_token=False, persist_session=False)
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
        """Sign out the user who owns this access token"""
        try:
            response = self._client().auth.admin.sign_out(access_token)
            return {"success": True, "data": response}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_user(self, access_token: str) -> dict:
        """Get current user info"""
        try:
            user = self._client().auth.get_user(access_token)
            return {"success": True, "user": user.user}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def save_consent(self, access_token: str, consent: dict) -> dict:
        """Save the consent record on the account that owns this access token"""
        try:
            client = self._client()
            client.auth.set_session(access_token, '')
            response = client.auth.update_user({"data": consent})
            return {"success": True, "data": response}
        except Exception as e:
            print(f"Consent save error: {e}")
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

# Signed-in users can open these pages before they agree
CONSENT_EXEMPT_ENDPOINTS = {'consent', 'logout'}

def login_required(f):
    """Decorator to require login and consent for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or 'access_token' not in session:
            # Relative path, because login() rejects absolute URLs
            next_page = request.full_path if request.query_string else request.path
            return redirect(url_for('login', next=next_page))
        if (session.get('consent_version') != CONSENT_VERSION
                and request.endpoint not in CONSENT_EXEMPT_ENDPOINTS):
            # Only a GET page can be opened again after the user agrees
            next_page = request.full_path if request.query_string else request.path
            return redirect(url_for('consent', next=next_page if request.method == 'GET' else None))
        return f(*args, **kwargs)
    return decorated_function
