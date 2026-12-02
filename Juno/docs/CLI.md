# Juno command line

The source CLI talks to an **already running** Juno API. It does not launch,
stop, install or migrate Juno, discover credentials, access Keychain, change
pairing or write directly to a database. This source increment is not installed
into the work Mac app.

Run `scripts/juno --help` from the Juno folder. Installing the backend package
also exposes the `juno` console command, alongside the separate existing
`juno-admin` provisioning tool. Python 3.12 or newer is required. The CLI itself
uses only the standard library.

Supply `--connection PATH` to an existing, explicitly authorized, owner-only
JSON connection file with `url` and `token` fields. Do not paste its contents
into chat or commit it. Use `chmod 600 PATH`. Symlinks, publicly readable files,
embedded URL credentials, redirects and unverified remote HTTP are refused.
HTTPS uses normal certificate verification. HTTP is permitted only for
localhost or a loopback IP. Proxy environment variables are ignored.

This first CLI does **not** silently reuse the desktop's rotating service token
or provision a new device. A development/service operator must supply a valid
existing API credential for the intended owner. Native Keychain enrollment for
the CLI is a separate design decision. An Air's existing pairing is never used
or replaced by the CLI.

Read commands print JSON to stdout:

```sh
scripts/juno --connection tmp/connection.json status
scripts/juno --connection tmp/connection.json sources
scripts/juno --connection tmp/connection.json tasks
scripts/juno --connection tmp/connection.json routines
scripts/juno --connection tmp/connection.json conversations
scripts/juno --connection tmp/connection.json report dean 2030-01-07
scripts/juno --connection tmp/connection.json report chairs 2030-01-07
```

`status` reads the API health endpoint, not a database readiness check. Other
commands require owner authentication. Tasks and sources are **saved copies**;
reading them does not refresh providers. Reports are saved versions, never
generated or sent by a read command. Conversations return the first page (up to
100); messages return the most recent page (up to 100). Consult `has_more` for
coverage; this CLI does not imply an exhaustive export.

Use `messages CONVERSATION_UUID` to read a chat. `send CONVERSATION_UUID` reads
message text from stdin and requires both `--allow-write` and
`--request-id REQUEST_UUID`. Generate a UUID once, retain it, and reuse the exact
same UUID/text if a response is lost. No automatic retries occur. Chat can save
memories, staffing absences or a chair-email sent confirmation through existing
server rules. It is a mutating command even when phrased conversationally.
Use `--meeting-mode` only for an existing Meeting-mode conversation.

The native work host still performs separately authorized managed-task
completion and provider refresh. A chat receipt saying completion is pending
is not proof that a remote task is closed. This CLI does not read TaskDock's
write credential or bypass its approved routine scope.

`--timeout` accepts 1–120 seconds (default 30). Exit codes: 0 success, 1
connection/API/data error, 2 invalid command/input. Errors are sanitized and
printed to stderr; response bodies and credentials are omitted from errors.
JSON escapes terminal control characters. Output may contain private work
records: keep any redirected output in an authorized private location.

Verification (no service or real data needed):

```sh
PYTHONPATH=backend/src python3 -m unittest discover -s backend/tests -p test_cli.py -v
scripts/juno --help
```
