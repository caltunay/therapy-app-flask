# Adding pairs to Zıt Kelimeler

In Zıt Kelimeler (opposites) the patient sees and hears a word and finds its opposite. The pairs are in `therapy/content/opposite_pairs.py`, and `therapy/practice/item_picker.py` picks the next one. The decisions come from [How do the opposites and tap-the-picture exercises work?](https://github.com/caltunay/therapy-app-flask/issues/12).

## Rules for a pair

- Both words are everyday words, in dictionary form.
- The opposite comes to mind at once. Leave out a word with two meanings that have different opposites, unless one is far more common.
- Each word and each opposite is used once. Answers are saved under the opposite, so changing one later makes the pair new again for everyone.
- `accepted` holds every other word that is truly right, such as `ihtiyar` for `genç`. It only counts at Zor, where nothing is shown to pick from.
- It suits an adult who is recovering: no death, war or severe illness.
- Drop anything you are unsure about.

## Rules for wrong choices

- `unrelated` is the one wrong choice at Kolay. It has nothing to do with the word.
- `related` holds the three at Orta. Each has a link to the word: a near meaning, or something it goes with.
- None may be the opposite in any meaning of the word. Say "the opposite of X is Y" for each one, and replace any that sounds even half right.
- None may be in `accepted`.

`tests/test_opposites.py` checks what code can check. Adding a pair needs no other change, but only reaches patients after a merge.
