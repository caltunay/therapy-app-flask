from flask import Flask, abort, render_template, request, session, redirect, url_for, send_file, jsonify, Response, flash
import random
from dotenv import load_dotenv
import os 
from gtts import gTTS
from io import BytesIO
from Levenshtein import distance as levenshtein_distance

# Import the blueprints and services
from account_deletion import account_deletion_bp
from breathing import breathing_bp
from bosluk import bosluk_bp
from memory import memory_bp
from image_memory import image_memory_bp
from word_pronunciation import word_pronunciation_bp
from pronunciation_game import pronunciation_game_bp
from word_guessing import word_guessing_bp
from hear_and_tap import hear_and_tap_bp
from phrases import phrases_bp
from family_photos import family_photos_bp
from family_exercises import family_naming_bp, family_tap_bp
from reverse_dictionary import reverse_dictionary_bp
from opposites import opposites_bp
import background
from menu import menu_bp, text_size
import daily_session
import past_items
import static_files
from answer_history import count_results, missed_answers, week_answers, words_found, words_won_back
from data_services import get_random_entry, get_image_url
from auth_service import auth_service, login_required
from consent import CONSENT_VERSION, new_consent
from practice_plan import load_plan
from analytics_session_duration import get_user_session_analytics
from weekly_minutes import last_seven_days

# load env variables
load_dotenv()

# start app
app = Flask(__name__)
app.secret_key = os.getenv('SESSION_SECRET_KEY')

# Register the blueprints
app.register_blueprint(account_deletion_bp)
app.register_blueprint(breathing_bp)
app.register_blueprint(bosluk_bp)
app.register_blueprint(memory_bp)
app.register_blueprint(image_memory_bp)
app.register_blueprint(word_pronunciation_bp)
app.register_blueprint(pronunciation_game_bp)
app.register_blueprint(word_guessing_bp)
app.register_blueprint(hear_and_tap_bp)
app.register_blueprint(phrases_bp)
app.register_blueprint(family_photos_bp)
app.register_blueprint(family_naming_bp)
app.register_blueprint(family_tap_bp)
app.register_blueprint(reverse_dictionary_bp)
app.register_blueprint(opposites_bp)
app.register_blueprint(menu_bp)

app.after_request(background.wait_for_saves)
app.url_defaults(static_files.add_version)
app.after_request(static_files.keep_versioned)

# Context processor to make environment variables available to all templates
@app.context_processor
def inject_config():
    has_consent = session.get('consent_version') == CONSENT_VERSION
    return {
        'POSTHOG_PROJECT_KEY': os.getenv('POSTHOG_PROJECT_KEY'),
        'posthog_account_id': session.get('user_id') if has_consent else None,
        'is_in_session': 'bugun' in request.args,
        'text_size': text_size(),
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
            metadata = user_data.user.user_metadata or {}
            session['consent_version'] = metadata.get('consent_version')
            session['name'] = metadata.get('name')
            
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
        
        result = auth_service.save_metadata(session['access_token'], new_consent())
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
    return past_items.forget(redirect(url_for('login')), daily_session.RUNS.values())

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

# (page, emoji, name) for each tile on the Egzersizler tab
EXERCISES = [
    ('word_guessing.index', '📖', 'Kelime Çalışması'),
    ('hear_and_tap.index', '👆', 'Resmi Bul'),
    ('pronunciation_game.index', '👂', 'Dinleme Egzersizi'),
    ('phrases.index', '💬', 'Günlük Sözler'),
    ('bosluk_bp.index', '📝', 'Boşluk Doldurma'),
    ('word_pronunciation.index', '🎤', 'Telaffuz Çalışması'),
    ('memory_bp.index', '🧠', 'Hafıza Çalışması'),
    ('image_memory_bp.index', '🖼️', 'Resim Hafızası'),
    ('reverse_dictionary.index', '📚', 'Ters Sözlük'),
    ('family_naming.index', '👪', 'Bu Kim?'),
    ('family_tap.index', '🔎', 'Yakınımı Bul'),
    ('opposites.index', '↔️', 'Zıt Kelimeler'),
    ('breathing_bp.index', '🫁', 'Nefes Egzersizi'),
]

@app.route('/', methods=['GET'])
@login_required
def index():
    """Bugün tab"""
    plan = load_plan()
    if plan is None:
        return render_template('index.html', steps=None)
    daily = daily_session.todays_session(plan)
    next_step = daily_session.next_step(daily)
    steps = [{'exercise': step['exercise'], 'done': step['done'], 'is_next': step is next_step,
              'count': daily_session.RUNS[step['exercise']].item_count,
              'is_finished': daily_session.is_finished(step), **exercise_tile(step['exercise'])}
             for step in daily['steps']]
    return render_template('index.html', steps=steps, easy_place=daily_session.swap_suggestion(plan))

def exercise_tile(exercise):
    """The emoji and name of an exercise that can be part of the daily session"""
    blueprint = daily_session.RUNS[exercise].blueprint
    return next({'emoji': emoji, 'name': name} for endpoint, emoji, name in EXERCISES
                if endpoint == f'{blueprint}.index')

@app.route('/bugun')
@login_required
def go_on():
    """Open the daily session where the patient stopped, or at the exercise they tapped"""
    url = daily_session.start_url(request.args.get('egzersiz'))
    return redirect(url) if url else render_template('index.html', steps=None)

@app.route('/bugun/bir-daha', methods=['POST'])
@login_required
def repeat_session():
    daily_session.start_again()
    return redirect(url_for('go_on'))

@app.route('/bugun/degistir/<int:number>', methods=['GET', 'POST'])
@login_required
def swap_step(number):
    """Pick another exercise for step 1, 2 or 3"""
    if number not in (1, 2, 3):
        abort(404)
    place = number - 1
    plan = load_plan()
    if plan is None:
        return redirect(url_for('index'))
    if request.method == 'POST':
        # Empty means that the app chooses
        exercise = request.form.get('exercise') or None
        if exercise and (exercise not in daily_session.RUNS or not daily_session.RUNS[exercise].is_open()):
            abort(400)
        daily_session.swap(place, exercise)
        return redirect(url_for('index'))
    tiles = [{'exercise': exercise, 'is_recommended': exercise in daily_session.RECOMMENDED,
              **exercise_tile(exercise)} for exercise, run in daily_session.RUNS.items() if run.is_open()]
    return render_template('swap_step.html', number=number, tiles=tiles, picked=plan['picks'][place],
                           current=daily_session.todays_session(plan)['steps'][place]['exercise'])

@app.route('/bugun/kalsin', methods=['POST'])
@login_required
def keep_exercise():
    daily_session.refuse_swap(request.form.get('exercise'))
    return redirect(url_for('index'))

@app.route('/egzersizler')
@login_required
def exercises():
    """Egzersizler tab"""
    return render_template('exercises.html', exercises=EXERCISES)

@app.route('/ilerlemem')
@login_required
def progress():
    """İlerlemem tab"""
    # PostHog is slow, so the answers are loaded in the meantime
    analytics = background.start(get_user_session_analytics, session['user_id'])
    week = week_answers()
    missed = missed_answers() if week else []
    analytics_data = analytics.result()
    # None means the minutes could not be loaded, which is not the same as 0 minutes
    days = None if analytics_data is None else last_seven_days(analytics_data)
    return render_template('progress.html', days=days, words_failed=week is None or missed is None,
                           found=words_found(week or []),
                           won_back=words_won_back(week or [], missed or []))

@app.route('/ilerlemem/aile')
@login_required
def family():
    """Aile için: the level and the answers of each exercise in the last 7 days"""
    week = week_answers()
    if week is None:
        return render_template('family.html', exercises=None)
    plan = load_plan()
    counts = count_results(week)
    exercises = [{'counts': counts[exercise], 'level': level_label(run, plan), **exercise_tile(exercise)}
                 for exercise, run in daily_session.RUNS.items()]
    return render_template('family.html', exercises=exercises)

def level_label(run, plan):
    """The patient's level in an exercise. None if it has no levels or the plan cannot be loaded."""
    if plan is None or not run.levels:
        return None
    # Without a saved level, the patient is at the first one
    return run.levels.get(plan['levels'].get(run.exercise), next(iter(run.levels.values())))

if __name__ == "__main__":
    app.run(debug=True, port=5001)