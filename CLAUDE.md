# Working in this repository

Client for the ERPNext instance of a small solar cooperative; the README describes every feature
in its own section. Read it before touching a module. The private repository `mytools/` (git-ignored
here, cloned as a subdirectory) holds the organisation's own scripts, data and the knowledge for
bookkeeping; its `CLAUDE.md` has the account rules and booking patterns. Nothing here depends on it.

## Language and style

- Chat with the user in German. Code, comments, commit messages and README text in English.
- Comments explain why, not what. Keep functions small and typed; `mypy` must stay clean for new modules.
- No customer, supplier or team names and no real mail addresses in this public repository, not even
  in tests. Use placeholders (Mia Muster, Ole Beispiel, Beispiel Solar GmbH, example.org).

## Credentials

- Server, API key and secret are never in this repository, never in the chat and never printed.
  Scripts take `--server URL --key KEY --secret SECRET`; the user's launcher passes them.
- For ad-hoc work against the production instance use `mytools/creds.py` (`from creds import client`),
  which reads `~/.config/erpnext/secrets.sh`. Never cat, grep or sed that file, not even masked.

## ERPNext access

- `frappeclient.py` is the REST client (get_list, get_doc, insert, update, submit, attach_file, get_api,
  post_api). Child tables need `get_api('frappe.client.get_list', {'parent': …})`.
- Reading is free. Writing to the production instance is a decision of the user: propose the change,
  then either get an explicit go-ahead or put the write into a script in `mytools/` that the user runs
  (`python3 mytools/<script>.py` from this directory). The permission system blocks most production
  writes anyway. After a write, check the result in ERPNext and report it.
- The test instance and the online tests are described in `tests/README.md`.

## Tests

- `python3 -m pytest tests/offline` runs the offline suite (no network). Run it before every commit
  that touches Python; add tests for new behaviour.
- `node --test thunderbird-addon/test/material.test.mjs thunderbird-addon/test/claude.test.mjs` for
  the add-on; `thunderbird-addon/build.sh` packs the `.xpi`.
- Use the interpreter the launcher uses (a virtualenv with FreeSimpleGUI); system python3 cannot
  import the GUI modules.

## Git

- Commit only when the user says so ("einchecken", "committen"), and only the files you changed.
  Other sessions and the user work in the same checkout, so always run `git status` first and
  never `git add -A` or `git commit -a`.
- Never `git stash` / `git stash pop` here: the stash list holds old entries that get mixed in.
  Compare with `git show HEAD:file` or a worktree instead.
- Commit messages: one summary line, then why, in English. End with the attribution line the
  session gives you.
- The remote is public (GitHub). Organisation-specific scripts go straight into `mytools/`.

## Where things are

- Bookkeeping GUI: `erpnext.py` (menu), `bank.py`, `purchase_invoice.py`, `journal.py`, `company.py`.
- Mail quarantine for the lead import: `cron/mail_quarantine.py`, runs on the server every 2 minutes.
- Reply drafts: `reply_corpus.py`, `reply_pseudonym.py`, `reply_knowledge.py`, `reply_draft.py`, `reply_material_upload.py`,
  `reply_feedback.py`
  and the Thunderbird add-on in `thunderbird-addon/` (German README for the team there).
- Rules that run inside ERPNext (server and client scripts): reference copies in `server_scripts/`.
  Change the copy here, then install it in ERPNext; keep both in sync.
