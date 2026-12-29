import os
from functools import lru_cache

import requests
import boto3

from supabase_rest import SUPABASE_KEY, SUPABASE_PROJECT_URL, http

# Get environment variables
AWS_ACCESS_KEY = os.getenv('AWS_ACCESS_KEY')
AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
AWS_REGION = os.getenv('AWS_REGION')
AWS_BUCKET = 'therapy-app-s3'

def call_function(function, access_token=None, **params):
    """Call a Supabase function. Returns its rows, or None if it failed.

    With an access token, the function runs as that patient and can read their answers.
    """
    headers = {"apikey": SUPABASE_KEY}
    if access_token:
        # Only a patient's token goes here. The app's own key is not a token.
        headers["Authorization"] = f"Bearer {access_token}"
    try:
        response = http.post(
            f"{SUPABASE_PROJECT_URL}/rest/v1/rpc/{function}",
            headers=headers,
            json=params,
            timeout=10
        )
    except requests.RequestException as e:
        print(f"{function} failed: {type(e).__name__}")
        return None

    if response.status_code != 200:
        print(f"{function} failed: {response.status_code}")
        return None

    return response.json()

def call_random_picker(function, access_token=None, **params):
    """Call a Supabase function that picks one row. Returns None if there is none."""
    rows = call_function(function, access_token, **params)
    return rows[0] if rows else None

def get_random_entry():
    """Get one random picture word"""
    return call_random_picker('random_word')

def get_word(access_token, exercise, wants_missed, current_word, needs_hints=False):
    """Get the patient's next picture word in an exercise.

    wants_missed asks for one they missed some days ago, if there is one.
    """
    return call_random_picker('next_word', access_token, exercise=exercise, needs_hints=needs_hints,
                              wants_missed=wants_missed, current_word=current_word)

# Sentence ease_degree runs from 1 (easiest) to 4 (hardest)
EASE_DEGREES = {
    'kolay': [1, 2],
    'zor': [3, 4]
}

def get_random_sentence(difficulty=None):
    """Get a random sentence from the sentence-list table

    Args:
        difficulty (str, optional): 'kolay' or 'zor'. Any other value draws from all sentences.
    """
    if difficulty in EASE_DEGREES:
        return call_random_picker('random_sentence', ease_degrees=EASE_DEGREES[difficulty])
    return call_random_picker('random_sentence')

def get_sentence(access_token, exercise, difficulty, wants_missed, current_sentence):
    """Get the patient's next sentence in an exercise, with the word they last had to find in it"""
    return call_random_picker('next_sentence', access_token, exercise=exercise,
                              ease_degrees=EASE_DEGREES.get(difficulty),
                              wants_missed=wants_missed, current_sentence=current_sentence)

def get_word_or_sentence(access_token, exercise, level, wants_missed, current):
    """Get the text of the next sentence for the level 'cumle', and of the next word for any other"""
    if level == 'cumle':
        entry = get_sentence(access_token, exercise, None, wants_missed, current)
        return entry['sentence'] if entry else None
    entry = get_word(access_token, exercise, wants_missed, current)
    return entry['tr_word'] if entry else None

def get_clue_word(access_token, wants_missed, current_word):
    """Get the patient's next Ters Sözlük word, with its clue and the other words that are right"""
    return call_random_picker('next_clue_word', access_token,
                              wants_missed=wants_missed, current_word=current_word)

def get_picture_choices(access_token, count, is_same_kind, wants_missed, current_word):
    """Get the patient's next word to find, and the pictures to choose from. The right one is among them."""
    return call_random_picker('next_picture_choices', access_token, choice_count=count,
                              is_same_kind=is_same_kind, wants_missed=wants_missed,
                              current_word=current_word)

def get_last_answers(access_token, exercise):
    """Get the patient's last answer to each item of an exercise. None if they cannot be loaded."""
    return call_function('last_answers', access_token, exercise=exercise)

@lru_cache(maxsize=1)
def s3_client():
    return boto3.client('s3',
                    region_name=AWS_REGION,
                    aws_access_key_id=AWS_ACCESS_KEY,
                    aws_secret_access_key=AWS_SECRET_ACCESS_KEY
    )

def get_image_url(s3_key):
    """Generate a presigned URL for the S3 object"""
    url = s3_client().generate_presigned_url('get_object',
                                    Params={'Bucket': AWS_BUCKET, 'Key':s3_key},
                                    ExpiresIn=3600
    )

    return url