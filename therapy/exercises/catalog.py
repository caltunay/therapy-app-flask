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

# (page, icon, name) for each tile on the Egzersizler tab. The icon is a Bootstrap icon and its
# colour, which stands for what is practised: words, listening, speaking or memory. See .icon in home.css.
EXERCISES = [
    ('word_guessing.index', 'book-fill is-words', 'Kelime Çalışması'),
    ('hear_and_tap.index', 'hand-index-thumb-fill is-listening', 'Resmi Bul'),
    ('pronunciation_game.index', 'ear-fill is-listening', 'Dinleme Egzersizi'),
    ('phrases.index', 'chat-dots-fill is-speaking', 'Günlük Sözler'),
    ('bosluk_bp.index', 'input-cursor-text is-words', 'Boşluk Doldurma'),
    ('word_pronunciation.index', 'mic-fill is-speaking', 'Telaffuz Çalışması'),
    ('memory_bp.index', 'grid-3x3-gap-fill is-memory', 'Hafıza Çalışması'),
    ('image_memory_bp.index', 'images is-memory', 'Resim Hafızası'),
    ('reverse_dictionary.index', 'journal-bookmark-fill is-words', 'Ters Sözlük'),
    ('family_naming.index', 'people-fill is-speaking', 'Bu Kim?'),
    ('family_tap.index', 'person-bounding-box is-listening', 'Yakınımı Bul'),
    ('opposites.index', 'arrow-left-right is-words', 'Zıt Kelimeler'),
    ('breathing_bp.index', 'lungs-fill is-memory', 'Nefes Egzersizi'),
]


def exercise_tile(exercise):
    """The icon and name of an exercise that can be part of the daily session"""
    blueprint = daily_session.RUNS[exercise].blueprint
    return next({'icon': icon, 'name': name} for endpoint, icon, name in EXERCISES
                if endpoint == f'{blueprint}.index')
