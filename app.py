from flask import Flask, render_template, request, session, redirect, url_for, send_file, jsonify, Response, flash
import random
from dotenv import load_dotenv
import os 
from gtts import gTTS
from io import BytesIO
from Levenshtein import distance as levenshtein_distance

# Import the blueprints and services
from account_deletion import account_deletion_bp
from answers import answers_bp
from breathing import breathing_bp
from bosluk import bosluk_bp
from memory import memory_bp
from image_memory import image_memory_bp
from word_pronunciation import word_pronunciation_bp
from pronunciation_game import pronunciation_game_bp
from word_guessing import word_guessing_bp
from reverse_dictionary import reverse_dictionary_bp
from data_services import get_random_entry, get_image_url
from auth_service import auth_service, login_required
from consent import CONSENT_VERSION, new_consent
from analytics_session_duration import get_user_session_analytics
from weekly_minutes import last_seven_days

# load env variables
load_dotenv()

# start app
app = Flask(__name__)
app.secret_key = os.getenv('SESSION_SECRET_KEY')

# Register the blueprints
app.register_blueprint(account_deletion_bp)
app.register_blueprint(answers_bp)
app.register_blueprint(breathing_bp)
app.register_blueprint(bosluk_bp)
app.register_blueprint(memory_bp)
app.register_blueprint(image_memory_bp)
app.register_blueprint(word_pronunciation_bp)
app.register_blueprint(pronunciation_game_bp)
app.register_blueprint(word_guessing_bp)
app.register_blueprint(reverse_dictionary_bp)

# Context processor to make environment variables available to all templates
@app.context_processor
def inject_config():
    has_consent = session.get('consent_version') == CONSENT_VERSION
    return {
        'POSTHOG_PROJECT_KEY': os.getenv('POSTHOG_PROJECT_KEY'),
        'posthog_account_id': session.get('user_id') if has_consent else None
    }

CONSENT_MISSING_ERROR = 'Devam etmek için kutuyu işaretleyin.'

def is_safe_redirect(target):
    """Allow only paths on this site. Browsers read '\\' as '/' and drop control characters."""
    return (
        target.startswith('/')
        and not target.startswith('//')
        and '\\' not in target
        and target.isprintable()
    )

@app.route('/login', methods=['GET', 'POST'])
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
            session['consent_version'] = (user_data.user.user_metadata or {}).get('consent_version')
            
            # Redirect to original page or home
            next_page = request.args.get('next', '')
            return redirect(next_page if is_safe_redirect(next_page) else url_for('index'))
        else:
            error_msg = result['error']
            if 'Invalid login credentials' in error_msg:
                error_msg = 'Geçersiz e-posta veya şifre.'
            return render_template('login.html', error=error_msg)
    
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not email or not password or not confirm_password:
            return render_template('signup.html', error='Tüm alanlar gereklidir.')
        
        if password != confirm_password:
            return render_template('signup.html', error='Şifreler eşleşmiyor.')
        
        if len(password) < 6:
            return render_template('signup.html', error='Şifre en az 6 karakter olmalıdır.')
        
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
                error_msg = 'Şifre en az 6 karakter olmalıdır.'
            return render_template('signup.html', error=error_msg)
    
    return render_template('signup.html')

@app.route('/privacy')
def privacy():
    return render_template('privacy.html')

@app.route('/consent', methods=['GET', 'POST'])
@login_required
def consent():
    """Ask signed-in users who have not agreed to the current privacy page"""
    if request.method == 'POST':
        if not request.form.get('consent'):
            return render_template('consent.html', error=CONSENT_MISSING_ERROR)
        
        result = auth_service.save_consent(session['access_token'], new_consent())
        if not result['success']:
            return render_template('consent.html',
                                error='Kaydedemedik. Lütfen çıkış yapıp tekrar giriş yapın.')
        session['consent_version'] = CONSENT_VERSION
    
    if session.get('consent_version') == CONSENT_VERSION:
        next_page = request.args.get('next', '')
        return redirect(next_page if is_safe_redirect(next_page) else url_for('index'))
    return render_template('consent.html')

@app.route('/logout')
@login_required
def logout():
    auth_service.sign_out(session['access_token'])
    session.clear()
    flash('Başarıyla çıkış yaptınız.', 'success')
    return redirect(url_for('login'))

@app.route('/forgot-password', methods=['GET', 'POST'])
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

@app.route('/reset-password', methods=['GET', 'POST'])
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
        
        if len(new_password) < 6:
            return render_template('reset_password.html', error='Şifre en az 6 karakter olmalıdır.', access_token=access_token, refresh_token=refresh_token)
        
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

@app.route('/breathing')
@login_required
def breathing_redirect():
    return redirect(url_for('breathing_bp.index'))

@app.route('/breathing/start')
@login_required
def breathing_start_redirect():
    # Forward any query parameters
    return redirect(url_for('breathing_bp.start') + '?' + request.query_string.decode())

# (page, emoji, name) for each tile on the Egzersizler tab
EXERCISES = [
    ('word_guessing.index', '📖', 'Kelime Çalışması'),
    ('pronunciation_game.index', '👂', 'Dinleme Egzersizi'),
    ('bosluk_bp.index', '📝', 'Boşluk Doldurma'),
    ('word_pronunciation.index', '🎤', 'Telaffuz Çalışması'),
    ('memory_bp.index', '🧠', 'Hafıza Çalışması'),
    ('image_memory_bp.index', '🖼️', 'Resim Hafızası'),
    ('reverse_dictionary.index', '📚', 'Ters Sözlük'),
    ('breathing_bp.index', '🫁', 'Nefes Egzersizi'),
]

@app.route('/', methods=['GET'])
@login_required
def index():
    """Bugün tab"""
    return render_template('index.html')

@app.route('/egzersizler')
@login_required
def exercises():
    """Egzersizler tab"""
    return render_template('exercises.html', exercises=EXERCISES)

@app.route('/ilerlemem')
@login_required
def progress():
    """İlerlemem tab"""
    analytics_data = get_user_session_analytics(session['user_id'])
    # None means the minutes could not be loaded, which is not the same as 0 minutes
    days = None if analytics_data is None else last_seven_days(analytics_data)
    return render_template('progress.html', days=days)

if __name__ == "__main__":
    app.run(debug=True, port=5001)