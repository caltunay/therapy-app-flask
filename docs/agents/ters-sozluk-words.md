# Growing the Ters Sözlük word list

Ters Sözlük shows a **Clue** and the patient names the word. This is the handoff for adding words. The first 419 were written on 2026-12-28. The decisions come from [Which words belong in Ters Sözlük?](https://github.com/caltunay/therapy-app-flask/issues/9).

## Why a hand-picked list

`turkish-dictionary` has 133,034 entries for 98,135 words, one row per meaning. Common words are in it, but their definitions are unusable as clues:

| Word | Dictionary text | Problem |
|---|---|---|
| kedi | kedigillerden, memeli, köpek dişleri iyi gelişmiş, çevik ve kuvvetli, evcil, küçük hayvan; pisik (felis domesticus) | too hard |
| doktor | hekim | only a synonym |
| anahtar | rüşvet | rare meaning, one of 11 rows |

So every word gets a newly written clue. The old table is a source of candidate words only.

## Where the list lives

The `clue_words` table in Supabase. `next_clue_word` picks the word to show. Both are in `supabase/migrations`, and new words go straight into the table.

| Column | Holds |
|---|---|
| `word` | the expected word, lowercase, unique. Changing it later makes the word new again for everyone |
| `clue` | one clue |
| `accepted` | other words that count as **Right**, may be empty |
| `level` | 1 easy, 2 medium, 3 hard |
| `is_approved` | false until the row passes every check below; patients see approved rows only |

## Word rules

- An everyday noun an adult in Turkey uses or sees most weeks: home, food, body, clothes, people, places, weather, animals, transport.
- One word, in its dictionary form: `anahtar`, not `anahtarlar` or `anahtarı`.
- Verbs, phrases, proper names and old-fashioned words stay out.
- Suits an adult who is recovering: leave out words about death, violence, sex or severe illness.
- One clear main meaning. For a word like `yüz`, the clue must point to a single meaning.

## Clue rules

- One sentence, 3 to 8 everyday words, simpler than the word itself.
- Say what it is for, where it is found, or what it does.
- Leave out the word, its root and its accepted words.
- One answer fits. If another common word fits too, sharpen the clue. If it means the same thing, put it in `accepted`.
- Write it fresh. Dictionary text and other apps' content are not ours to copy.
- It must work read aloud, because Zor mode plays it as speech. Avoid brackets, abbreviations and semicolons.

| Word | Good | Bad | Why it is bad |
|---|---|---|---|
| anahtar | Kapıyı açmak için kullanılır. | Kilidi açıp kapamaya yarayan araç; açacak. | dictionary style |
| doktor | Hastaları muayene eder. | Hekim. | gives an accepted word, no meaning |
| yağmur | Bulutlardan su olarak yağar. | Gökten düşer. | kar and dolu fit too |
| ekmek | Fırından alınır, dilimlenip yenir. | Undan yapılır. | many foods fit |

`accepted` example: `doktor` takes `hekim`. Add only words with the same meaning, never a related one (`hemşire`).

## Levels

| Level | Guide |
|---|---|
| 1 | very common, up to 5 letters: su, kedi, masa |
| 2 | common and longer, or short and less common: anahtar, makas |
| 3 | known to everyone but said less often, or 9 letters and up |

These cut-offs are a starting guess. Once **Answers** are saved, move words by how often patients get them right.

## Steps

1. **Load what exists.** Read every current row, approved or not. Done when you can list all taken words and accepted words.
2. **Gather candidates** from these sources, best first:
   - Confirmed picture words: `tr_word` in `speech-therapy-s3-keys` where `is_confirmed`. 553 of 897 also appear in `turkish-dictionary`. Many are plurals, phrases or rare, so apply the word rules.
   - A frequency list: `content/2018/tr/tr_50k.txt` in `hermitdave/FrequencyWords` on GitHub. It comes from film subtitles, so it is full of inflected forms and foreign names. Keep only forms that are also in `turkish-dictionary`. Household words rank low (`şemsiye` is about 19,000th), so rank is a hint, not a filter. Its content is CC BY-SA 4.0: use it to judge how common a word is, and do not copy it into the repo.
   - Your own list by theme, to fill gaps.
3. **Write** clue, accepted words and level for each. Done when every row passes every word rule and clue rule.
4. **Test blind.** Read only the clues, name each word, and rewrite any clue where you land on another word.
5. **Check again.** The owner approved all content in advance on 2026-12-28 and does not review rows, so this check is the last one before patients see them. In a fresh pass, reread every row against the word rules and clue rules. Drop any row you are unsure about.
6. **Save** the rows that passed with `is_approved` true. Done when the row count matches the number that passed.

Adding words needs no code change. If the list passes 1,000 rows, check that the app does not fetch only the first 1,000: the Supabase API likely caps a request there.
