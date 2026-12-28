import os
import requests
import boto3

# Get environment variables
SUPABASE_ANON_PUBLIC_KEY = os.getenv('SUPABASE_ANON_PUBLIC_KEY')
SUPABASE_PROJECT_URL = os.getenv('SUPABASE_PROJECT_URL')

AWS_ACCESS_KEY = os.getenv('AWS_ACCESS_KEY')
AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
AWS_REGION = os.getenv('AWS_REGION')
AWS_BUCKET = 'therapy-app-s3'

def call_random_picker(function, access_token=None, **params):
    """Call a Supabase function that returns one random row. Returns None if there is none.

    With an access token, the function runs as that patient and can read their answers.
    """
    headers = {
        "apikey": SUPABASE_ANON_PUBLIC_KEY,
        "Authorization": f"Bearer {access_token or SUPABASE_ANON_PUBLIC_KEY}"
    }
    try:
        response = requests.post(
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

    rows = response.json()
    return rows[0] if rows else None

def get_random_entry():
    """Get one random picture word"""
    return call_random_picker('random_word')

def get_random_hinted_entry():
    """Get one random picture word that has a meaning hint"""
    return call_random_picker('random_hinted_word')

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

def get_word_or_sentence(level):
    """Get the text of a random sentence for the level 'cumle', and of a random word for any other"""
    if level == 'cumle':
        entry = get_random_sentence()
        return entry['sentence'] if entry else None
    entry = get_random_entry()
    return entry['tr_word'] if entry else None

def get_clue_word(access_token, wants_missed, current_word):
    """Get the patient's next Ters Sözlük word, with its clue and the other words that are right"""
    return call_random_picker('next_clue_word', access_token,
                              wants_missed=wants_missed, current_word=current_word)

def get_image_url(s3_key):
    """Generate a presigned URL for the S3 object"""
    s3 = boto3.client('s3',
                    region_name=AWS_REGION,
                    aws_access_key_id=AWS_ACCESS_KEY,
                    aws_secret_access_key=AWS_SECRET_ACCESS_KEY
    )
     
    url = s3.generate_presigned_url('get_object',
                                    Params={'Bucket': AWS_BUCKET, 'Key':s3_key},
                                    ExpiresIn=3600
    )

    return url