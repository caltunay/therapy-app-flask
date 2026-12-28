def turkish_lower(text):
    """Lowercase Turkish text.

    str.lower() maps 'I' to 'i' (Turkish needs 'ı') and turns 'İ' into two
    characters, which breaks letter comparison and Levenshtein scores.
    """
    return text.replace('İ', 'i').replace('I', 'ı').lower()
