"""The menu behind the Menü button: the account, the text size, and links to pages used now and then."""
from flask import Blueprint, redirect, render_template, request, session, url_for

from therapy.services.auth_service import MIN_PASSWORD_LENGTH, auth_service, login_required

menu_bp = Blueprint('menu', __name__, url_prefix='/menu')

TEXT_SIZE_COOKIE = 'text_size'
TEXT_SIZES = {'normal': 'Normal', 'large': 'Büyük'}
YEAR_IN_SECONDS = 365 * 24 * 60 * 60

MAX_NAME_LENGTH = 30

NAME_FAILED_ERROR = 'Adınız şu an kaydedilemedi. Biraz sonra bir daha deneyin.'
PASSWORD_FAILED_ERROR = 'Şifreniz şu an değiştirilemedi. Biraz sonra bir daha deneyin.'
WRONG_PASSWORD_ERROR = 'Eski şifre yanlış. Şifreniz değişmedi.'
SAME_PASSWORD_ERROR = 'Yeni şifre eskisiyle aynı. Başka bir şifre yazın.'
SHORT_PASSWORD_ERROR = f'Yeni şifre en az {MIN_PASSWORD_LENGTH} karakter olmalıdır.'
DIFFERENT_PASSWORDS_ERROR = 'Yeni şifreler aynı değil.'


def text_size():
    """The size picked on this device. It is a cookie, so a phone and a tablet can differ."""
    size = request.cookies.get(TEXT_SIZE_COOKIE)
    return size if size in TEXT_SIZES else 'normal'


@menu_bp.route('/')
@login_required
def index():
    return render_template('menu.html', text_sizes=TEXT_SIZES)


@menu_bp.route('/yazi-boyu', methods=['POST'])
@login_required
def change_text_size():
    response = redirect(url_for('menu.index'))
    size = request.form.get('size')
    if size in TEXT_SIZES:
        response.set_cookie(TEXT_SIZE_COOKIE, size, max_age=YEAR_IN_SECONDS, httponly=True, samesite='Lax')
    return response


@menu_bp.route('/hesabim')
@login_required
def account():
    return show_account()


def show_account(**messages):
    return render_template('account.html', max_name_length=MAX_NAME_LENGTH,
                           min_password_length=MIN_PASSWORD_LENGTH, **messages)


@menu_bp.route('/hesabim/ad', methods=['POST'])
@login_required
def change_name():
    """Save the name on the account. An empty one removes it."""
    name = ' '.join(request.form.get('name', '').split())[:MAX_NAME_LENGTH].strip()
    if not auth_service.save_metadata(session['access_token'], {'name': name})['success']:
        return show_account(name_error=NAME_FAILED_ERROR)
    session['name'] = name
    return show_account(name_saved=True)


@menu_bp.route('/hesabim/sifre', methods=['POST'])
@login_required
def change_password():
    error = replace_password(request.form.get('password', ''), request.form.get('new_password', ''),
                             request.form.get('confirm_password', ''))
    return show_account(password_error=error, password_saved=error is None)


def replace_password(old, new, confirmed):
    """Set a new password after checking the old one. Returns an error message, or None if it worked."""
    if len(new) < MIN_PASSWORD_LENGTH:
        return SHORT_PASSWORD_ERROR
    if new != confirmed:
        return DIFFERENT_PASSWORDS_ERROR

    result = auth_service.sign_in(session['user_email'], old)
    if not result['success']:
        is_wrong = 'Invalid login credentials' in result['error']
        return WRONG_PASSWORD_ERROR if is_wrong else PASSWORD_FAILED_ERROR

    # Supabase ends every other login when the password changes, so this device keeps the new one
    login = result['data'].session
    session['access_token'] = login.access_token
    session['refresh_token'] = login.refresh_token
    result = auth_service.update_password(login.access_token, login.refresh_token, new)
    if not result['success']:
        is_same = 'different from the old password' in result['error']
        return SAME_PASSWORD_ERROR if is_same else PASSWORD_FAILED_ERROR
    return None
