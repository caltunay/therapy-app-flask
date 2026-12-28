from functools import lru_cache
from io import BytesIO

from flask import send_file
from gtts import gTTS


# Some browsers ask for the same sound twice, and patients replay it often
@lru_cache(maxsize=100)
def _speech(text):
    sound = BytesIO()
    gTTS(text=text, lang='tr', slow=True).write_to_fp(sound)
    return sound.getvalue()


def read_aloud(text):
    """Reply with the text spoken slowly in Turkish"""
    return send_file(BytesIO(_speech(text)), mimetype='audio/mpeg')
