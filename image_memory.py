from flask import Blueprint, render_template, session, request, jsonify, redirect, url_for
import random
from data_services import get_random_entry, get_image_url
from answers import record_round_tap, start_item
from auth_service import login_required

image_memory_bp = Blueprint('image_memory_bp', __name__, url_prefix='/image_memory')

DIFFICULTY_SETTINGS = {
    'Kolay': {'num_images': 2, 'num_choices_multiplier': 2},
    'Orta': {'num_images': 3, 'num_choices_multiplier': 2},
    'Zor': {'num_images': 4, 'num_choices_multiplier': 2},
    'Cok Zor': {'num_images': 5, 'num_choices_multiplier': 2}
}
DEFAULT_DIFFICULTY = 'Kolay'
NO_PICTURES = ('Resimler yüklenemedi. Lütfen tekrar deneyin.', 503)

@image_memory_bp.route('/')
@login_required
def index():
    # Reset game state
    session['image_game_state'] = 'setup'
    
    difficulty = request.args.get('difficulty', session.get('image_difficulty', DEFAULT_DIFFICULTY))
    if difficulty not in DIFFICULTY_SETTINGS:
        difficulty = DEFAULT_DIFFICULTY
    session['image_difficulty'] = difficulty

    settings = DIFFICULTY_SETTINGS[difficulty]
    num_images = settings['num_images']
    
    # Get unique random entries for images (without replacement)
    original_images = []
    used_s3_keys = set()  # Track used s3_keys to avoid duplicates
    
    while len(original_images) < num_images:
        item = get_random_entry()
        if not item:
            return NO_PICTURES
        if item.get('s3_key', '') not in used_s3_keys:
            s3_key = item.get('s3_key', '')
            image_data = {
                's3_key': s3_key,
                'tr_word': item.get('tr_word', ''),
                'image_url': get_image_url(s3_key)
            }
            original_images.append(image_data)
            used_s3_keys.add(s3_key)
    
    # Store original images in session
    session['original_images'] = original_images
    start_item('image_memory', ', '.join(image['tr_word'] for image in original_images), difficulty,
               asked_for_next='next' in request.args)
    
    return render_template('image_memory.html', 
                          images=original_images, 
                          game_state='setup',
                          countdown=5,
                          current_difficulty=difficulty,
                          difficulties=list(DIFFICULTY_SETTINGS.keys()))

@image_memory_bp.route('/play')
@login_required
def play():
    # Move to the play phase
    if 'original_images' not in session or 'image_difficulty' not in session:
        return redirect(url_for('image_memory_bp.index'))
    
    original_images = session['original_images']
    difficulty = session['image_difficulty']
    settings = DIFFICULTY_SETTINGS[difficulty]
    session['image_game_state'] = 'play'
    
    # Generate choice images (original + decoys)
    all_images = original_images.copy()
    
    num_choices = settings['num_images'] * settings['num_choices_multiplier']

    # Add decoy images
    while len(all_images) < num_choices:
        item = get_random_entry()
        if not item:
            return NO_PICTURES
        decoy_image = {
            's3_key': item.get('s3_key', ''),
            'tr_word': item.get('tr_word', ''),
            'image_url': get_image_url(item.get('s3_key', ''))
        }
        # Check if this image is not already in the list (avoid duplicates)
        if not any(img['s3_key'] == decoy_image['s3_key'] for img in all_images):
            all_images.append(decoy_image)
    
    # Shuffle the images
    random.shuffle(all_images)
    
    session['image_choices'] = {image['s3_key']: image['tr_word'] for image in all_images}
    
    # Reset found images for this session
    session['found_images'] = []
    
    return render_template('image_memory.html',
                          images=original_images, # These are the ones to be guessed, shown as '?'
                          choice_images=all_images,
                          game_state='play',
                          current_difficulty=difficulty,
                          difficulties=list(DIFFICULTY_SETTINGS.keys()))

@image_memory_bp.route('/check', methods=['POST'])
@login_required
def check():
    if 'original_images' not in session:
        return jsonify({'valid': False, 'message': 'No active game'})
    
    selected_s3_key = request.form.get('s3_key')
    original_images = session['original_images']
    
    # Check if selected image is in original images
    is_correct = any(img['s3_key'] == selected_s3_key for img in original_images)
    
    # Initialize found_images if not present
    if 'found_images' not in session:
        session['found_images'] = []
    
    # Make a copy to avoid modification issues with session objects
    found_images = session['found_images'].copy()
    
    if is_correct and selected_s3_key not in found_images:
        found_images.append(selected_s3_key)
        session['found_images'] = found_images
        # Force the session to update
        session.modified = True
    
    # Check if all images have been found
    original_s3_keys = [img['s3_key'] for img in original_images]
    all_found = set(session['found_images']) == set(original_s3_keys)
    tapped_word = session.get('image_choices', {}).get(selected_s3_key)
    if tapped_word:
        record_round_tap('image_memory', tapped_word, is_correct, all_found,
                         set_size=len(original_images))
    
    return jsonify({
        'valid': True,
        'correct': is_correct,
        'allFound': all_found,
        'selected_image': next((img for img in original_images if img['s3_key'] == selected_s3_key), None) if is_correct else None,
        'debugInfo': {
            'found': session['found_images'],
            'original_keys': original_s3_keys,
            'allFound': all_found
        }
    })
