"""The folders may only use the ones below them, so a change stays in one place. See README.md."""
import re
from pathlib import Path

import pytest

from app import app  # noqa: F401 (it fills RUNS)
from therapy.practice.daily_session import RUNS

THERAPY = Path(__file__).parent.parent / 'therapy'
# Highest first. content and config use nothing of the app.
LAYERS = ['pages', 'exercises', 'practice', 'services', 'shared', 'content', 'config']


@pytest.mark.parametrize('place, layer', enumerate(LAYERS[:-1]))
def test_no_folder_uses_one_above_it(place, layer):
    for file in (THERAPY / layer).glob('*.py'):
        used = re.findall(r'^\s*(?:from|import) therapy(?:\.| import )(\w+)', file.read_text(encoding='utf-8'), re.M)
        assert not set(used) & set(LAYERS[:place]), file


def test_the_exercises_keep_their_order():
    """Patients know where each one is on the page to swap an exercise"""
    assert list(RUNS) == [
        'bosluk', 'memory', 'image_memory', 'word_pronunciation', 'pronunciation_game', 'word_guessing',
        'hear_and_tap', 'phrases', 'family_naming', 'family_tap', 'reverse_dictionary', 'opposites']
