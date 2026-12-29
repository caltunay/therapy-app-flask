"""Sign up, log in, log out, agree to the privacy page, and reset a forgotten password."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from therapy.practice import daily_session, past_items
from therapy.services.auth_service import MIN_PASSWORD_LENGTH, auth_service, login_required
from therapy.shared.consent import CONSENT_VERSION, new_consent

auth_bp = Blueprint('auth', __name__)

SHORT_PASSWORD_ERROR = f'Şifre en az {MIN_PASSWORD_LENGTH} karakter olmalıdır.'
CONSENT_MISSING_ERROR = 'Devam etmek için kutuyu işaretleyin.'


def is_safe_redirect(target):
    """Allow only paths on this site. Browsers read '\\' as '/' and drop control characters."""
    return (
        target.startswith('/')
        and not target.startswith('//')
        and '\\' not in target
        and target.isprintable()
    )


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        if not email or not password:
            flash('E-posta ve şifre gereklidir.', 'error')
            return render_template('login.html', error='E-posta ve şifre gereklidir.')

        result = auth_service.sign_in(email, password)

        if result['success']:
            # Store user info in session
            user_data = result['data']
            session['user_id'] = user_data.user.id
            session['access_token'] = user_data.session.access_token
            session['refresh_token'] = user_data.session.refresh_token
            session['user_email'] = user_data.user.email
            metadata = user_data.user.user_metadata or {}
            session['consent_version'] = metadata.get('consent_version')
            session['name'] = metadata.get('name')

            # Redirect to original page or home
            next_page = request.args.get('next', '')
            return redirect(next_page if is_safe_redirect(next_page) else url_for('today.index'))
        else:
            error_msg = result['error']
            if 'Invalid login credentials' in error_msg:
                error_msg = 'Geçersiz e-posta veya şifre.'
            return render_template('login.html', error=error_msg)

    return render_template('login.html')


@auth_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not email or not password or not confirm_password:
            return render_template('signup.html', error='Tüm alanlar gereklidir.')

        if password != confirm_password:
            return render_template('signup.html', error='Şifreler eşleşmiyor.')

        if len(password) < MIN_PASSWORD_LENGTH:
            return render_template('signup.html', error=SHORT_PASSWORD_ERROR)

        if not request.form.get('consent'):
            return render_template('signup.html', error=CONSENT_MISSING_ERROR)

        result = auth_service.sign_up(email, password, new_consent())

        if result['success']:
            return render_template('signup.html',
                                success='Kayıt başarılı! E-postanızı kontrol ederek hesabınızı onaylayın, sonra giriş yapabilirsiniz.')
        else:
            error_msg = result['error']
            if 'User already registered' in error_msg:
                error_msg = 'Bu e-posta adresi zaten kayıtlı.'
            elif 'Password should be at least 6 characters' in error_msg:
                error_msg = SHORT_PASSWORD_ERROR
            return render_template('signup.html', error=error_msg)

    return render_template('signup.html')


@auth_bp.route('/privacy')
def privacy():
    return render_template('privacy.html')


@auth_bp.route('/consent', methods=['GET', 'POST'])
@login_required
def consent():
    """Ask signed-in users who have not agreed to the current privacy page"""
    if request.method == 'POST':
        if not request.form.get('consent'):
            return render_template('consent.html', error=CONSENT_MISSING_ERROR)

        result = auth_service.save_metadata(session['access_token'], new_consent())
        if not result['success']:
            return render_template('consent.html',
                                error='Kaydedemedik. Lütfen çıkış yapıp tekrar giriş yapın.')
        session['consent_version'] = CONSENT_VERSION

    if session.get('consent_version') == CONSENT_VERSION:
        next_page = request.args.get('next', '')
        return redirect(next_page if is_safe_redirect(next_page) else url_for('today.index'))
    return render_template('consent.html')


@auth_bp.route('/logout')
@login_required
def logout():
    auth_service.sign_out(session['access_token'])
    session.clear()
    flash('Başarıyla çıkış yaptınız.', 'success')
    return past_items.forget(redirect(url_for('auth.login')), daily_session.RUNS.values())


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')

        if not email:
            return render_template('forgot_password.html', error='E-posta adresi gereklidir.')

        result = auth_service.reset_password_for_email(email)

        if result['success']:
            return render_template('forgot_password.html',
                                success='Şifre sıfırlama e-postası gönderildi! E-postanızı kontrol edin.')
        else:
            return render_template('forgot_password.html',
                                error='E-posta gönderilirken bir hata oluştu.')

    return render_template('forgot_password.html')


@auth_bp.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    if request.method == 'POST':
        access_token = request.form.get('access_token')
        refresh_token = request.form.get('refresh_token')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        if not access_token or not new_password or not confirm_password:
            error_msg = 'Tüm alanlar gereklidir.'
            if not access_token:
                error_msg = 'Geçersiz erişim bağlantısı. Lütfen e-postanızdaki bağlantıyı tekrar kullanın.'
            return render_template('reset_password.html', error=error_msg, access_token=access_token, refresh_token=refresh_token)

        if new_password != confirm_password:
            return render_template('reset_password.html', error='Şifreler eşleşmiyor.', access_token=access_token, refresh_token=refresh_token)

        if len(new_password) < MIN_PASSWORD_LENGTH:
            return render_template('reset_password.html', error=SHORT_PASSWORD_ERROR, access_token=access_token, refresh_token=refresh_token)

        result = auth_service.update_password(access_token, refresh_token or '', new_password)

        if result['success']:
            return render_template('reset_password.html',
                                success='Şifreniz başarıyla güncellendi! Giriş yapabilirsiniz.')
        else:
            return render_template('reset_password.html',
                                error='Şifre güncellenirken bir hata oluştu.', access_token=access_token, refresh_token=refresh_token)

    # Get tokens from URL query parameters
    access_token = request.args.get('access_token', '')
    refresh_token = request.args.get('refresh_token', '')

    return render_template('reset_password.html',
                         access_token=access_token,
                         refresh_token=refresh_token)
