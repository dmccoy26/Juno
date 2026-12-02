# Handoff

## December 2, 2026 — Juno CLI and standing rules

### Completed work (with commit hashes)
Source-only implementation based on commit `bb8d43995fb6098b6d7eb9202bcec1d01a27c846`. Resolve the commit containing this entry with `git log -1 --format=%H -- Juno/docs/Handoff.md` from the Git root. Added Juno-scoped rules, checker, uninstalled hook, path-filtered CI, CLI and documentation. Starting work is retained in the enclosing Git metadata's `codex-mission-start/` snapshot.

### Failed or incomplete tests, and why
Eight isolated CLI tests pass without services or real records. All 16 checker safety cases pass. The full tracked-source checker reports existing credential-like fixture patterns; the redacted private audit is in `tmp/project-rules-audit.md`. No exceptions were approved or installed. Full native build/provider integration was not run: this mission does not authorize app/service lifecycle changes. CI tests the CLI only; it does not claim to build the native application.

### Unresolved risks and open questions
The enclosing repository contains other projects. Global hook configuration is deliberately unchanged; decide how to chain Juno checks before enabling a global hook. Existing operational documentation needs privacy review before future publishing. No file/type scanner can prove absence of secrets or personal data. CLI production enrollment remains explicit: it needs an existing private API connection file and never discovers native Keychain credentials. No live CLI operation was performed.

The prior chair-email completion increment is installed, but activation failed at the browser proxy path allowlist. The exact completion endpoint is implemented and isolated tests pass; the browser proxy must explicitly permit only the new grant completion path and reject neighboring paths. Add a regression test, deliver a uniquely versioned TaskDock update, preserve data, and re-attempt the already approved enable action after that separately authorized install. Do not claim permission is enabled or chair-task closure verified live.

### Installed component identities (version, build, hash, install location)
Previously verified work-Mac Juno 0.2.37/build 83 at `/Applications/Juno.app`; installer SHA-256 `b26d8a791260b70093e35addf5c19e3a40540ea7d738cefa799d13b38e238c49`. Previously verified TaskDock 0.2.0-beta.3.24/build 2019 at `/Applications/TaskDock.app`; installer SHA-256 `6c96c53e4a3349f4483be8bbb735342ab02781674dd483886f0a6e47228ab938`. These are prior installer hashes, not executable hashes or current fresh runtime measurements. This mission did not install, stop or restart either app. The CLI source shares backend development metadata; no new installable release is delivered.

### Running test processes (PID, limits, safe stop)
None remain. Checker fixture processes had a 30-second per-case parent deadline and their owned disposable repository was removed. No stress, soak or performance test was run.

### Exact continuation steps
1. Review the private audit and approve only narrow synthetic-fixture exceptions; do not alter existing real work or history.
2. Decide global hook chaining for the multi-project Git root. The Juno hook is supplied but not globally installed.
3. For CLI production use, design an explicit native credential enrollment route; preserve existing owner and laptop pairing. Until then use only an existing authorized connection file.
4. Fix and package the TaskDock browser allowlist issue in a separate authorized app-update phase.
5. Require Juno CI checks in branch protection before merging; no GitHub push has been performed.
