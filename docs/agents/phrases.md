# Adding phrases to Günlük Sözler

In Günlük Sözler the patient reads and hears a **Situation** and finds the **Phrase** for it. The phrases are in `therapy/content/phrase_list.py`. The decisions come from [Which everyday phrases, and are they spoken, tapped or both?](https://github.com/caltunay/therapy-app-flask/issues/28).

## Rules for a row

- **Situation:** one or two short sentences to the patient, in the `sen` form. It must work read aloud.
- **Phrase:** 1 to 5 words that an adult says most weeks. Changing it later makes it new again for everyone.
- **Accepted versions:** 3 to 5 with the phrase itself. Each one must fit the situation on its own.
- **Wrong choices:** three, and none may fit the situation, not even as a polite or odd reply. The first is the furthest off, because Kolay shows only that one. The other two may look like the phrase.
- It suits an adult who is recovering: no death and no severe illness.
- Drop anything you are unsure about.

`simplify` in `therapy/exercises/phrases.py` already treats polite and everyday forms as the same (`verir misiniz`, `verir misin`), ignores `lütfen`, and reads `1` as `bir`. Do not spend accepted versions on those. If a new phrase has another polite form, add it to `SAME_WORDS`.

`tests/test_phrases.py` checks the counts and that no wrong choice is also an accepted version. Only reading each row can show that a wrong choice does not fit.
