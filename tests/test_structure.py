"""The folders may only use the ones below them, so a change stays in one place. See README.md."""
import re
from pathlib import Path

import pytest

THERAPY = Path(__file__).parent.parent / 'therapy'
# Highest first. content and config use nothing of the app.
LAYERS = ['pages', 'exercises', 'practice', 'services', 'shared', 'content', 'config']


@pytest.mark.parametrize('place, layer', enumerate(LAYERS[:-1]))
def test_no_folder_uses_one_above_it(place, layer):
    for file in (THERAPY / layer).glob('*.py'):
        used = re.findall(r'^\s*(?:from|import) therapy(?:\.| import )(\w+)', file.read_text(encoding='utf-8'), re.M)
        assert not set(used) & set(LAYERS[:place]), file
