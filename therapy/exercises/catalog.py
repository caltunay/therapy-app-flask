"""Every exercise in the app. A new one needs its blueprint and its tile here, and nothing else outside its file."""
from therapy.exercises.bosluk import bosluk_bp
from therapy.exercises.breathing import breathing_bp
from therapy.exercises.family_exercises import family_naming_bp, family_tap_bp
from therapy.exercises.hear_and_tap import hear_and_tap_bp
from therapy.exercises.image_memory import image_memory_bp
from therapy.exercises.memory import memory_bp
from therapy.exercises.opposites import opposites_bp
from therapy.exercises.phrases import phrases_bp
from therapy.exercises.pronunciation_game import pronunciation_game_bp
from therapy.exercises.reverse_dictionary import reverse_dictionary_bp
from therapy.exercises.word_guessing import word_guessing_bp
from therapy.exercises.word_pronunciation import word_pronunciation_bp
from therapy.practice import daily_session

EXERCISE_BLUEPRINTS = [
    bosluk_bp, breathing_bp, family_naming_bp, family_tap_bp, hear_and_tap_bp, image_memory_bp, memory_bp,
    opposites_bp, phrases_bp, pronunciation_game_bp, reverse_dictionary_bp, word_guessing_bp,
    word_pronunciation_bp,
]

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
