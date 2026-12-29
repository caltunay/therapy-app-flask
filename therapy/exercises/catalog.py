"""Every exercise in the app. A new one goes in the lists here, and nowhere else outside its own file."""
from therapy.exercises import (
    bosluk, breathing, family_exercises, hear_and_tap, image_memory, memory, opposites, phrases,
    pronunciation_game, reverse_dictionary, word_guessing, word_pronunciation
)
from therapy.practice import daily_session

EXERCISE_BLUEPRINTS = [
    bosluk.bosluk_bp, breathing.breathing_bp, family_exercises.family_naming_bp,
    family_exercises.family_tap_bp, hear_and_tap.hear_and_tap_bp, image_memory.image_memory_bp,
    memory.memory_bp, opposites.opposites_bp, phrases.phrases_bp, pronunciation_game.pronunciation_game_bp,
    reverse_dictionary.reverse_dictionary_bp, word_guessing.word_guessing_bp,
    word_pronunciation.word_pronunciation_bp,
]

# The exercises a daily session can hold, in the order the patient and the family see them
daily_session.RUNS.update({run.exercise: run for run in [
    bosluk.run, memory.game, image_memory.game, word_pronunciation.run, pronunciation_game.run,
    word_guessing.run, hear_and_tap.run, phrases.run, family_exercises.naming_run,
    family_exercises.tap_run, reverse_dictionary.run, opposites.run,
]})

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


def exercise_tile(exercise):
    """The emoji and name of an exercise that can be part of the daily session"""
    blueprint = daily_session.RUNS[exercise].blueprint
    return next({'emoji': emoji, 'name': name} for endpoint, emoji, name in EXERCISES
                if endpoint == f'{blueprint}.index')
