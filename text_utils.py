import unicodedata


def turkish_lower(text):
    """Lowercase Turkish text.

    str.lower() maps 'I' to 'i' (Turkish needs 'ı') and turns 'İ' into two
    characters, which breaks letter comparison and Levenshtein scores.
    """
    return text.replace('İ', 'i').replace('I', 'ı').lower()


def normalize(text):
    """Lowercase, and drop punctuation and extra spaces"""
    # Some phones type 'ü' as 'u' plus a separate mark, which would be dropped as punctuation
    text = turkish_lower(unicodedata.normalize('NFC', text))
    text = ''.join(char for char in text if char.isalnum() or char.isspace())
    return ' '.join(text.split())
