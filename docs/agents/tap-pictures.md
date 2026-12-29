# Adding pictures to Resmi Bul

In Resmi Bul (hear a word, tap the picture) the patient hears a word and taps one of 2 or 4 pictures. The words are in the `tap_pictures` table in Supabase, and `next_picture_choices` picks them. The decisions come from [How do the opposites and tap-the-picture exercises work?](https://github.com/caltunay/therapy-app-flask/issues/12).

## Rules for a picture

- Take it from the confirmed rows of `speech-therapy-s3-keys`. The files are private in S3.
- Look at the picture itself. `tr_word` is sometimes wrong: "Saz" shows reeds, not the instrument, and "Ataş" shows a binder clip.
- The word is the main thing in it, and still clear at 150 pixels wide.
- It suits an adult who is recovering: no blood, weapons or frightening faces.
- One picture per word, and one word per picture. Leave out a word that also fits another picture in the table, such as "Taksi" next to "Araba".
- Nothing else in the picture stands out if it is also a word in the table. "Kovboy" is out because its horse is as large as the rider, and "At" is a word.
- Drop anything you are unsure about.

## Kind and theme

| Column | Used for | Rule |
|---|---|---|
| `kind` | Zor: 4 of the same kind | at least 4 words in each |
| `theme` | Kolay and Orta: every picture from another theme | kinds that can look alike or appear in one photo share a theme |

Fruit, dishes and kitchenware share the theme `food`, because a soup photo also shows a bowl.

Adding words needs no code change.
