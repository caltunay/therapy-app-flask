from flask import Blueprint, render_template, request, session, jsonify, send_file
import random
from data_services import get_random_sentence
from gtts import gTTS
from io import BytesIO
from auth_service import login_required
from text_utils import turkish_lower

bosluk_bp = Blueprint('bosluk_bp', __name__, url_prefix='/bosluk')

PUNCTUATION = '.,;:!?"\'()[]…“”‘’«»-–—'

def pick_word(sentence):
    """Pick a random word to hide.

    Returns the word without its punctuation, and its position in sentence.split().
    """
    candidates = []
    for position, token in enumerate(sentence.split()):
        word = token.strip(PUNCTUATION)
        if word.isalpha() and len(word) > 1:
            candidates.append((word, position))
    return random.choice(candidates) if candidates else ('', 0)

def blank_word(token, censored):
    """Swap the word inside a token for its censored form, keeping the punctuation"""
    return token.replace(token.strip(PUNCTUATION), censored, 1)

@bosluk_bp.route('/')
@login_required
def index():
    difficulty = request.args.get('difficulty', 'kolay')
    items = [get_random_sentence(difficulty) for _ in range(5)]
    sentences = [item.get('sentence', '') if item else '' for item in items]
    words = []
    hide_indices = []
    for s in sentences:
        word, position = pick_word(s)
        words.append(turkish_lower(word))
        hide_indices.append(position)
    main_sentence = sentences[0]
    main_words = main_sentence.split()
    main_idx = hide_indices[0]
    hidden_word = words[0] if words else ''
    original_sentence = main_sentence  # Save the original, uncensored sentence

    if difficulty == 'zor':
        # Zor: hide the whole word in the sentence and show whole words in boxes
        if hidden_word:
            main_words[main_idx] = blank_word(main_words[main_idx], '_' * len(hidden_word))
        censored_sentence = ' '.join(main_words)
        # Shuffle the word boxes so the correct answer is not always first
        word_boxes = words.copy()
        random.shuffle(word_boxes)
        return render_template('bosluk.html', sentence=censored_sentence, difficulty=difficulty, word_boxes=word_boxes, hidden_word=hidden_word, original_word=hidden_word, original_sentence=original_sentence, hide_first_half=True)
    else:
        # Kolay: randomly hide either first or second half of the word
        hide_first_half = random.choice([True, False])
        if hidden_word:
            word = main_words[main_idx].strip(PUNCTUATION)
            half = len(word) // 2
            if hide_first_half:
                censored = '_' * half + word[half:]
            else:
                censored = word[:half] + '_' * (len(word) - half)
            main_words[main_idx] = blank_word(main_words[main_idx], censored)
        censored_sentence = ' '.join(main_words)
        # Prepare word halves for word boxes based on what was hidden
        word_halves = []
        for w in words:
            if w:
                half = len(w) // 2
                if hide_first_half:
                    word_halves.append(w[:half])
                else:
                    word_halves.append(w[half:])
            else:
                word_halves.append('')
        # Shuffle the word boxes so the correct answer is not always first
        word_boxes = word_halves.copy()
        random.shuffle(word_boxes)
        return render_template('bosluk.html', sentence=censored_sentence, difficulty=difficulty, word_boxes=word_boxes, hidden_word=hidden_word, original_word=hidden_word, original_sentence=original_sentence, hide_first_half=hide_first_half)

@bosluk_bp.route('/guess', methods=['POST'])
@login_required
def guess():
    data = request.get_json()
    idx = int(data.get('index'))
    letter = data.get('letter', '').strip()
    hide_word = session.get('bosluk_hide_word', '')
    revealed_indices = session.get('bosluk_revealed_indices', [])
    if idx < 0 or idx >= len(hide_word):
        return jsonify({'success': False})
    if turkish_lower(hide_word[idx]) == turkish_lower(letter):
        if idx not in revealed_indices:
            revealed_indices.append(idx)
            session['bosluk_revealed_indices'] = revealed_indices
            # Build censored word
            censored_word = ''.join(
                hide_word[i] if i in revealed_indices else '_' for i in range(len(hide_word))
            )
            # Replace in sentence
            char_idx = session.get('bosluk_hide_word_start', 0)
            sentence = session.get('bosluk_sentence', '')
            censored_sentence = sentence[:char_idx] + censored_word + sentence[char_idx+len(hide_word):]
            session['bosluk_censored'] = censored_sentence
            session.modified = True
        return jsonify({'success': True, 'censored': session['bosluk_censored']})
    else:
        return jsonify({'success': False})

@bosluk_bp.route('/multi')
@login_required
def multi():
    difficulty = request.args.get('difficulty', 'kolay')
    # Get the main sentence and 4 more
    items = [get_random_sentence(difficulty) for _ in range(5)]
    sentences = [item.get('sentence', '') if item else '' for item in items]
    words = []
    hide_indices = []
    for s in sentences:
        word, position = pick_word(s)
        words.append(turkish_lower(word))
        hide_indices.append(position)
    # For the first sentence, hide the word
    main_sentence = sentences[0]
    main_words = main_sentence.split()
    main_idx = hide_indices[0]
    if words[0]:
        main_words[main_idx] = blank_word(main_words[main_idx], '_' * len(words[0]))
    censored_sentence = ' '.join(main_words)
    # Pass all words to template
    return render_template('bosluk.html', sentence=censored_sentence, difficulty=difficulty, word_boxes=words)

@bosluk_bp.route('/pronounce_sentence')
@login_required
def pronounce_sentence():
    # Get the current sentence from the query or session (here, from the request args for simplicity)
    sentence = request.args.get('sentence')
    if not sentence:
        # Try to get from referrer or fallback to a default
        sentence = request.args.get('sentence') or ''
    # If not provided, try to get from the rendered template context (not available here), so fallback to empty
    if not sentence:
        return ('', 404)
    tts = gTTS(text=sentence, lang='tr', slow=True)
    mp3_fp = BytesIO()
    tts.write_to_fp(mp3_fp)
    mp3_fp.seek(0)
    return send_file(mp3_fp, mimetype='audio/mpeg')