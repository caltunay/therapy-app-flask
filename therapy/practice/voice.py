"""Answers the patient says out loud, in any exercise that takes recordings."""
from flask import abort, jsonify, request

from therapy.practice.answers import current_item, is_solved, reply_to_text, tries_today
from therapy.services.speech import transcribe_audio

# Google charges for each recording. One with no speech in it does not count.
VOICE_TRIES_A_DAY = 40


def reply_to_voice(exercise, simplify=str):
    """Check and save one recording. Only its text is saved, never the audio.

    The patient can often type the answer instead. Every try of the
    exercise today counts toward its limit, also the typed ones. simplify is for reply_to_text.
    """
    if 'audio' not in request.files or not current_item(exercise) or is_solved(exercise):
        abort(400)
    used = tries_today(exercise)
    if used >= VOICE_TRIES_A_DAY:
        return jsonify({'is_right': False, 'is_closed': True})
    transcript = transcribe_audio(request.files['audio'].read())
    if not transcript:
        return jsonify({'is_right': False, 'message': 'Seni duyamadım. Bir daha dene.'})
    return reply_to_text(exercise, transcript, simplify, is_closed=used + 1 >= VOICE_TRIES_A_DAY)
