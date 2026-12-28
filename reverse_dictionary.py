from flask import Blueprint, render_template, request, session, jsonify, send_file
import random
from gtts import gTTS
from io import BytesIO
from answers import RIGHT, feedback, record_hint, record_text, start_item
from auth_service import login_required
from data_services import get_random_dictionary_entry
from text_utils import turkish_lower

# Create blueprint
reverse_dictionary_bp = Blueprint('reverse_dictionary', __name__, url_prefix='/reverse-dictionary')

@reverse_dictionary_bp.route('/')
@login_required
def index():
    """Main reverse dictionary page"""
    # Get mode from query parameters (default to 'kolay')
    mode = 'zor' if request.args.get('mode') == 'zor' else 'kolay'
    
    # Get random dictionary entry
    dict_entry = get_random_dictionary_entry()
    if dict_entry:
        description = dict_entry.get('description_formatted', '')
        word = dict_entry.get('word', '')
    else:
        description = 'Tanım bulunamadı'
        word = ''
    
    start_item('reverse_dictionary', word, mode)
    
    # If session already has this word, use existing revealed indices
    if session.get('reverse_dictionary_word') == word:
        revealed_indices = session.get('reverse_dictionary_revealed_indices', [])
    else:
        revealed_indices = []
        session['reverse_dictionary_revealed_indices'] = revealed_indices
    
    # Store in session
    session['reverse_dictionary_description'] = description
    session['reverse_dictionary_word'] = word
    session['reverse_dictionary_mode'] = mode
    
    # Build censored string
    censored = ''
    for i in range(len(word)):
        if i in revealed_indices or word[i] == ' ':
            censored += word[i]
        else:
            censored += '_'
    
    session['reverse_dictionary_censored'] = censored
    
    return render_template('reverse_dictionary.html', 
                         description=description,
                         word=word,
                         censored=censored,
                         mode=mode)

@reverse_dictionary_bp.route('/get-new-content', methods=['POST'])
@login_required
def get_new_content():
    """Get new random dictionary entry"""
    data = request.json or {}
    mode = 'zor' if data.get('mode') == 'zor' else 'kolay'
    
    # Get new dictionary entry
    dict_entry = get_random_dictionary_entry()
    if dict_entry:
        description = dict_entry.get('description_formatted', '')
        word = dict_entry.get('word', '')
    else:
        description = 'Tanım bulunamadı'
        word = ''
    
    start_item('reverse_dictionary', word, mode, asked_for_next=True)
    
    # Reset revealed indices for new word
    revealed_indices = []
    session['reverse_dictionary_revealed_indices'] = revealed_indices
    
    # Store in session
    session['reverse_dictionary_description'] = description
    session['reverse_dictionary_word'] = word
    session['reverse_dictionary_mode'] = mode
    
    # Build censored string
    censored = ''
    for i in range(len(word)):
        if i in revealed_indices or word[i] == ' ':
            censored += word[i]
        else:
            censored += '_'
    
    session['reverse_dictionary_censored'] = censored
    
    return jsonify({
        'description': description,
        'word': word,
        'censored': censored,
        'mode': mode
    })

@reverse_dictionary_bp.route('/pronounce')
@login_required
def pronounce():
    """Pronounce the current description using TTS"""
    description = session.get('reverse_dictionary_description', '')
    if not description:
        return ('', 404)
    
    # Cache-busting parameter is ignored but helps prevent browser caching
    _ = request.args.get('t')  # timestamp parameter for cache-busting
    
    tts = gTTS(text=description, lang='tr', slow=True)
    mp3_fp = BytesIO()
    tts.write_to_fp(mp3_fp)
    mp3_fp.seek(0)
    return send_file(mp3_fp, mimetype='audio/mpeg')

@reverse_dictionary_bp.route('/hint', methods=['POST'])
@login_required
def hint():
    """Reveal a random character in the word"""
    word = session.get('reverse_dictionary_word', '')
    revealed_indices = session.get('reverse_dictionary_revealed_indices', [])
    
    # Find unrevealed indices (ignore spaces)
    unrevealed = [i for i in range(len(word)) if i not in revealed_indices and word[i] != ' ']
    
    if unrevealed:
        idx = random.choice(unrevealed)
        revealed_indices.append(idx)
        session['reverse_dictionary_revealed_indices'] = revealed_indices
        record_hint('reverse_dictionary')
    
    # Build censored string with the updated revealed indices
    censored = ''
    for i in range(len(word)):
        if i in revealed_indices or word[i] == ' ':
            censored += word[i]
        else:
            censored += '_'
    
    session['reverse_dictionary_censored'] = censored
    
    return jsonify({'censored': censored, 'revealed': len(revealed_indices)})

@reverse_dictionary_bp.route('/character-guess', methods=['POST'])
@login_required
def character_guess():
    """Check single character guess"""
    data = request.get_json()
    idx = int(data.get('index'))
    letter = data.get('letter', '').strip()
    word = session.get('reverse_dictionary_word', '')
    revealed_indices = session.get('reverse_dictionary_revealed_indices', [])
    
    if idx < 0 or idx >= len(word):
        return jsonify({'success': False})
    
    if turkish_lower(word[idx]) == turkish_lower(letter):
        if idx not in revealed_indices:
            revealed_indices.append(idx)
            session['reverse_dictionary_revealed_indices'] = revealed_indices
            
            # Build censored string with the updated revealed indices
            censored = ''
            for i in range(len(word)):
                if i in revealed_indices or word[i] == ' ':
                    censored += word[i]
                else:
                    censored += '_'
            
            session['reverse_dictionary_censored'] = censored
            session.modified = True
            if '_' not in censored:
                record_text('reverse_dictionary', word, word)
        return jsonify({'success': True, 'censored': session['reverse_dictionary_censored']})
    else:
        return jsonify({'success': False})

@reverse_dictionary_bp.route('/guess', methods=['POST'])
@login_required
def guess():
    """Check user's guess against the correct word"""
    try:
        data = request.json or {}
        user_guess = data.get('guess', '').strip()
        
        # Get correct word from session
        correct_word = session.get('reverse_dictionary_word', '')
        
        if not correct_word:
            return jsonify({'error': 'Karşılaştırılacak kelime yok'}), 400
        
        if not user_guess:
            return jsonify({'error': 'Lütfen bir tahmin girin'}), 400
        
        score, result = record_text('reverse_dictionary', correct_word, user_guess)
        is_correct = result == RIGHT
        
        # If right, reveal the whole word
        if is_correct:
            session['reverse_dictionary_revealed_indices'] = list(range(len(correct_word)))
            session['reverse_dictionary_censored'] = correct_word
        
        return jsonify({
            'user_guess': user_guess,
            'correct_answer': correct_word,
            'score': score,
            'result': result,
            'message': feedback(score, result),
            'is_correct': is_correct,
            'censored': session.get('reverse_dictionary_censored', correct_word) if is_correct else session.get('reverse_dictionary_censored', '')
        })
        
    except Exception as e:
        print(f"Error in guess: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Tahmin kontrol hatası: {str(e)}'}), 500
