from flask import Blueprint, render_template, request, session, send_file, jsonify
import random
from gtts import gTTS
from io import BytesIO
from answers import RIGHT, feedback, record_hint, record_text, start_item
from auth_service import login_required
from text_utils import turkish_lower
from data_services import get_random_entry, get_image_url

# Create blueprint
word_guessing_bp = Blueprint('word_guessing', __name__, url_prefix='/word-guessing')

@word_guessing_bp.route('/')
@login_required
def index():
    item = get_random_entry()
    if not item:
        return "No data found"
    s3_key = item.get('s3_key', '')
    image_url = get_image_url(s3_key)
    tr_word = item.get('tr_word', '')

    start_item('word_guessing', tr_word, asked_for_next='next' in request.args)

    # If session already has tr_word and image_url, use them
    if session.get('tr_word') == tr_word and session.get('image_url') == image_url:
        revealed_indices = session.get('revealed_indices', [])
    else:
        session['tr_word'] = tr_word
        session['image_url'] = image_url
        revealed_indices = []  # Reset explicitly
        session['revealed_indices'] = revealed_indices

    # Always rebuild censored string explicitly
    censored = ''
    for i in range(len(tr_word)):
        if i in session['revealed_indices'] or tr_word[i] == ' ':
            censored += tr_word[i]
        else:
            censored += '_'

    session['censored'] = censored
    
    print(f"tr_word: '{tr_word}', length: {len(tr_word)}")
    print(f"censored: '{censored}', length: {len(censored)}")
    print("Revealed indices at start of new word:", session.get('revealed_indices'))

    return render_template('word_guessing.html', image_url=image_url, censored=censored, revealed=len(session['revealed_indices']), tr_word=tr_word)

@word_guessing_bp.route('/hint', methods=['POST'])
@login_required
def hint():
    tr_word = session.get('tr_word', '')
    revealed_indices = session.get('revealed_indices', [])
    
    # Find unrevealed indices (ignore spaces)
    unrevealed = [i for i in range(len(tr_word)) if i not in revealed_indices and tr_word[i] != ' ']
    
    if unrevealed:
        idx = random.choice(unrevealed)
        revealed_indices.append(idx)
        session['revealed_indices'] = revealed_indices
        record_hint('word_guessing')
    
    # Build censored string with the updated revealed indices
    censored = ''
    for i in range(len(tr_word)):
        if i in revealed_indices or tr_word[i] == ' ':
            censored += tr_word[i]
        else:
            censored += '_'
    
    session['censored'] = censored
    
    return jsonify({'censored': censored, 'revealed': len(revealed_indices)})

@word_guessing_bp.route('/pronounce')
@login_required
def pronounce():
    tr_word = session.get('tr_word', '')
    if not tr_word:
        return ('', 404)
    
    # Cache-busting parameter is ignored but helps prevent browser caching
    _ = request.args.get('t')  # timestamp parameter for cache-busting
    
    tts = gTTS(text=tr_word, lang='tr', slow=True)
    mp3_fp = BytesIO()
    tts.write_to_fp(mp3_fp)
    mp3_fp.seek(0)
    return send_file(mp3_fp, mimetype='audio/mpeg')

@word_guessing_bp.route('/word-guess', methods=['POST'])
@login_required
def word_guess():
    """Check user's word guess using Levenshtein distance"""
    data = request.get_json()
    user_guess = data.get('guess', '').strip()
    tr_word = session.get('tr_word', '')
    
    if not user_guess:
        return jsonify({'error': 'Lütfen bir kelime girin!'}), 400
    
    if not tr_word:
        return jsonify({'error': 'Karşılaştırılacak kelime yok'}), 400
    
    score, result = record_text('word_guessing', tr_word, user_guess)
    is_correct = result == RIGHT
    
    # If right, reveal the word
    if is_correct:
        session['revealed_indices'] = list(range(len(tr_word)))
        session['censored'] = tr_word
    
    return jsonify({
        'guess': user_guess,
        'expected': tr_word,
        'score': score,
        'result': result,
        'message': feedback(score, result),
        'is_correct': is_correct,
        'censored': session.get('censored', tr_word) if is_correct else session.get('censored', '')
    })

@word_guessing_bp.route('/guess', methods=['POST'])
@login_required
def guess():
    data = request.get_json()
    idx = int(data.get('index'))
    letter = data.get('letter', '').strip()
    tr_word = session.get('tr_word', '')
    revealed_indices = session.get('revealed_indices', [])
    if idx < 0 or idx >= len(tr_word):
        return jsonify({'success': False})
    if turkish_lower(tr_word[idx]) == turkish_lower(letter):
        if idx not in revealed_indices:
            revealed_indices.append(idx)
            session['revealed_indices'] = revealed_indices
            
            # Build censored string with the updated revealed indices
            censored = ''
            for i in range(len(tr_word)):
                if i in revealed_indices or tr_word[i] == ' ':
                    censored += tr_word[i]
                else:
                    censored += '_'
            
            session['censored'] = censored
            session.modified = True
            if '_' not in censored:
                record_text('word_guessing', tr_word, tr_word)
        return jsonify({'success': True, 'censored': session['censored']})
    else:
        return jsonify({'success': False})
