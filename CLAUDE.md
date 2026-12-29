## Agent skills

### Issue tracker

Issues live in GitHub Issues on `caltunay/therapy-app-flask`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

### Ters Sözlük words

Before adding or changing words or clues in Ters Sözlük, read `docs/agents/ters-sozluk-words.md`.

### Resmi Bul pictures

Before adding or changing words or pictures in Resmi Bul, read `docs/agents/tap-pictures.md`.

### Günlük Sözler phrases

Before adding or changing phrases in Günlük Sözler, read `docs/agents/phrases.md`.

### Zıt Kelimeler pairs

Before adding or changing pairs in Zıt Kelimeler, read `docs/agents/opposites.md`.

## Working rules

These override any skill that says otherwise.

### Subagents

Do all work inline in the main session. Code review is the only task that uses a subagent.

### Merging

When a ticket is done and its tests pass, decide if it needs a human test: something only a person can check, such as how a screen looks, audio, or a real login or email.

- **No human test needed**: merge the PR and close the ticket without asking.
- **Human test needed**: leave the PR open and tell the user exactly what to test.
