# Afazi Terapi

Speech and memory practice in Turkish for adults with aphasia. Live at https://afazi-terapisi.cenanaltunay.com.

## Folders

| Folder | What is in it |
|---|---|
| `app.py` | Starts the app. Nothing else. |
| `therapy/pages/` | Pages that are not exercises: login, Bugün, İlerlemem, Menü, Ailem |
| `therapy/exercises/` | One file per exercise. `catalog.py` lists them all. |
| `therapy/practice/` | Rules the exercises share: scoring, hints, levels, the daily session |
| `therapy/content/` | Word and phrase lists. Data only. |
| `therapy/services/` | Everything outside the app: Supabase, S3, Google, PostHog |
| `therapy/shared/` | Small helpers with no rules of their own |
| `therapy/templates/`, `therapy/static/` | HTML, CSS and JavaScript |
| `therapy/config.py` | Settings from the environment |
| `supabase/migrations/` | Database changes, in order |
| `tests/` | The tests |

Code may use the folders below it in this order: pages, exercises, practice, services, shared. Never the other way round.

## Run it

Needs Python 3.12 and a `.env` file with the settings. `LOCAL=local` makes speech use a `google_stt.json` file in this folder.

```
pip install -r requirements.txt
python app.py
```

## Test it

```
pip install pytest
python -m pytest
```

## Packages

`requirements.in` lists the packages the app uses. `requirements.txt` fixes the exact version of every package, so each install is the same. Change the first, then rebuild the second with the command written at the top of it.

## Words

`GLOSSARY.md` explains the terms the code uses, such as item, try and answer.
