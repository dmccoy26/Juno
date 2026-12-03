# Handoff

## December 2, 2026 — Juno CLI and standing rules

### Completed work (with commit hashes)
Source-only implementation based on commit `bb8d43995fb6098b6d7eb9202bcec1d01a27c846`. Resolve the commit containing this entry with `git log -1 --format=%H -- Juno/docs/Handoff.md` from the Git root. Added Juno-scoped rules, checker, uninstalled hook, path-filtered CI, CLI and documentation. Starting work is retained in the enclosing Git metadata's `codex-mission-start/` snapshot.

### Failed or incomplete tests, and why
Eight isolated CLI tests pass without services or real records. All 16 checker safety cases pass. The full tracked-source checker reports existing credential-like fixture patterns; the redacted private audit is in `evidence-private/project-rules-2026-12-02/project-rules-audit.md`. No exceptions were approved or installed. Full native build/provider integration was not run: this mission does not authorize app/service lifecycle changes. CI tests the CLI only; it does not claim to build the native application.

### Unresolved risks and open questions
The enclosing repository contains other projects. Global hook configuration is deliberately unchanged; decide how to chain Juno checks before enabling a global hook. Existing operational documentation needs privacy review before future publishing. No file/type scanner can prove absence of secrets or personal data. CLI production enrollment remains explicit: it needs an existing private API connection file and never discovers native Keychain credentials. No live CLI operation was performed.

The prior chair-email completion increment is installed. The browser activation button failed because the proxy path allowlist does not include its new endpoint. After the separate standing-rules setup completed, the owner's existing approval was applied through TaskDock's authenticated local API. Readback verified exactly the two existing approved chair-email routines, unchanged fingerprints, unchanged other grant fields and unchanged other grants. Native Settings now displays completion enabled. No task was created or closed during activation. Two helper attempts failed before authentication because a development interpreter lacked an optional environment parser; the final request used only the standard library. No dependency was installed. The button's proxy path still needs a separately authorized app update; do not claim that UI defect is fixed.

### Installed component identities (version, build, hash, install location)
Previously verified work-Mac Juno 0.2.37/build 83 at `/Applications/Juno.app`; installer SHA-256 `b26d8a791260b70093e35addf5c19e3a40540ea7d738cefa799d13b38e238c49`. Previously verified TaskDock 0.2.0-beta.3.24/build 2019 at `/Applications/TaskDock.app`; installer SHA-256 `6c96c53e4a3349f4483be8bbb735342ab02781674dd483886f0a6e47228ab938`. These are prior installer hashes, not executable hashes or current fresh runtime measurements. This mission did not install, stop or restart either app. The CLI source shares backend development metadata; no new installable release is delivered.

### Running test processes (PID, limits, safe stop)
None remain. Checker fixture processes had a 30-second per-case parent deadline and their owned disposable repository was removed. No stress, soak or performance test was run.

### Exact continuation steps
1. Review the private audit and approve only narrow synthetic-fixture exceptions; do not alter existing real work or history.
2. Decide global hook chaining for the multi-project Git root. The Juno hook is supplied but not globally installed.
3. For CLI production use, design an explicit native credential enrollment route; preserve existing owner and laptop pairing. Until then use only an existing authorized connection file.
4. Completion permission is enabled. Fix and package the TaskDock browser allowlist issue in a separate authorized app-update phase so its enable/disable buttons work normally.
5. Require Juno CI checks in branch protection before merging; no GitHub push has been performed.

## December 2 — secure CLI and repository boundary update (active)

Completed source work: same-user private socket proxy, no credential export or new device; bundled launcher/link candidate; exact TaskDock Settings proxy path fix; current checker preserves empty-example and binary private-key guards. Fifteen CLI/transport tests and five TaskDock path tests pass. Existing 10 exact synthetic-fixture exceptions were approved by the owner and current tracked audit passes. No install or push in this increment yet.

Repository-only phase: fresh snapshot at enclosing `.git/codex-mission-start/repo-fix/`; no staged work at start. Added root allow-only ignore boundary and layout rule. All tracked file paths unchanged; all named sibling folders are ignored. The top-level non-Juno folders without their own Git metadata are recorded privately. Sibling file contents were not read in that phase. Guardian is a symlink, so `git check-ignore` uses its name without a trailing slash. Version 6 script text is not supplied yet; owner is having it created at `tmp/check-source-only-v6.sh`. Preserve current guards when merging. Do not claim version 6 or its missing-scope test is done.

Next: finish scoped checker fixture regressions, package and verify Juno 0.2.38/build 84 with CLI and TaskDock 2020. Use preservation-backed installs, then run read-only `/usr/local/bin/juno status`, `tasks`, `routines` against the existing connection and verify owner/pairing unchanged. Keep releases and evidence private. Before starting package tests, record resource limits and enforce a deadline and owned-process cleanup. No long test currently running.

## Repository v6 acceptance and package verification (December 2)

Repository guard committed as `0052485`. Supplied v6 and test hashes matched; original and merged checker passed all 34 cases with Apple Bash 3.2.57. Root tracked paths were unchanged before staging; sibling project names are ignored and no sibling contents were read during the layout phase. The root-clause hunk alone was staged from AGENTS. Current real --all passes because of the earlier separately approved 10 synthetic-fixture exceptions, now expressed relative to Juno as v6 expects. No additional fixture exception was added in the layout phase. Detailed metadata/test report is private at `.local/cli38/repo-fix-report.md`.

The first CLI package verification failed because Python bytecode mutated the relocated signed bundle. Launcher now uses `-B -I`; a rebuilt candidate is undergoing exact-package verification. TaskDock 2020 packaged API tests passed 29 cases; exact proxy path tests passed five. Encrypted work backup completed with restore test. No install yet.

Running verification: `.local/cli38/bounded.py juno-verification-final` supervises the exact installer test. Limits: 900 seconds, aggregate RSS 6 GiB, disk floor 8 GiB, memory-free floor 5%, thermal speed floor 80%; it tracks only owned child PIDs and start identities for cleanup. Command and result/limits are recorded privately in `.local/cli38/`. No stress test or real work write is part of acceptance.

## Installation handoff pending

All package verification is complete: Juno final SHA-256 is recorded in `.local/cli38/juno-installer-verification-final.json` (410 tests, 15 groups passed); TaskDock 2020 package and focused tests passed. Fresh encrypted backup passed restore validation. Target apps were quit after confirming no open unsaved editors; frozen preservation snapshots and old-app rollback copies are in `.local/cli38/`.

Finder reported user activity, so automation stopped controlling it. The owner has a pending install card for `~/Downloads/Juno-0.2.38/Juno-0.2.38-macOS-arm64.pkg` and `~/Downloads/TaskDock-2020/TaskDock-0.2.0-beta.3.25-macOS-arm64.pkg`, asking to leave both apps closed. Latest readback still shows installed Juno 0.2.37 and TaskDock 2019; do not claim the CLI link or Settings fix is live. No active verification/test process remains.

When installation finishes, BEFORE reopening either app run `.venv/bin/python .local/cli38/preservation.py verify` and `python3 .local/cli38/taskdock_preserve.py verify`. Then reopen TaskDock and Juno via native app controls. Verify installed versions, `/usr/local/bin/juno` points into the app, read-only CLI status/tasks/routines succeed without a connection file, signature remains valid afterward, same owner/pairing/TLS identities remain, and Settings' idempotent existing chair-completion approval button succeeds without Not found. Do not manufacture a sent confirmation or new real task for acceptance. No CLI write against production is needed.

Layout commit `0052485` and checker follow-up `a900539` are local only. Root .gitignore protects sibling folders; v6 and supplied tests matched both supplied SHA-256 hashes and passed 34/34 with macOS Bash 3.2.57. Current real audit passes after the owner's earlier exact 10 fixture approvals. Other pre-existing app work stays unstaged. No GitHub push.

## Version 7 merged; work-Mac installation discrepancy (December 2)

The owner reported both packages installed. Before reopening, strict frozen checks passed for Juno work-record projections, pairing, owner/workspace/TLS identity and all TaskDock tables/configuration/grant fingerprints. However standard application metadata and package receipts still show Juno 0.2.37/build 83 and TaskDock build 2019. `/usr/local/bin/juno` is absent. The older user-Applications Juno copy is historical and was not changed. Do not claim the 0.2.38/2020 install or live CLI acceptance is complete.

Installer is running but getApp/getAXState each time out. Inventory confirms Juno and TaskDock remain closed. The owner answered “I’ll check Installer on the work Mac” to the clarification. Wait for that handoff to finish before controlling Installer or reopening the target apps. Do not kill Installer or interrupt an unknown installation. Verified packages remain in their Downloads version folders; same frozen baseline can be verified again after actual installation while apps remain closed. No credential was read through Keychain or exported to a CLI file.

Supplied v7 script and test SHA-256 values matched. Original and merged versions each passed 46/46 cases with Apple Bash 3.2. The merge retains only established Juno root guard/workflow coverage beyond the supplied script. Real --all audit passes with the unchanged owner-approved, committed exact fixture exceptions. The local checker matrix now covers 19 fixtures (including binary token rejection) plus scratch-cleanup and no-value-leak assertions. Its review flag is set only for approved synthetic exceptions inside disposable test repositories.

Commit `0f49a89` contains only the v7 checker and its synthetic checker regressions. All snapshot fingerprints matched; index empty; earlier work remains unstaged. A bookkeeping assertion initially expected the two formerly clean tracked files to be listed in the changed/untracked snapshot; corrected verification confirmed there was no fingerprint mismatch. Private acceptance record: `.local/cli38/v7-acceptance.json`. No push.


## Work-Mac installation acceptance — December 2 (completed)

Supersedes the pending-install discrepancy above. Installed Juno 0.2.38/build 84 at `/Applications/Juno.app` and TaskDock 0.2.0-beta.3.25/build 2020 at `/Applications/TaskDock.app`. Exact installer hashes remain those in `docs/releases/0.2.38.md`. No release was rebuilt under the same identity. No push or tag was created.

A fresh frozen baseline was captured after both apps were quit because the owner had reopened the older apps and performed work since the previous snapshot. All Juno work-table projections, existing device identities, owner/workspace/TLS/settings fingerprints, TaskDock tables and captured grant/configuration fingerprints matched after installation and before reopening. Private baseline, TaskDock backup and acceptance evidence: `.local/cli38/install-now/`. The earlier encrypted Juno backup passed its restore test. Both apps are running again. After startup, all Juno work tables still match except the existing 41-row routine occurrence ledger; no rows were added there. Existing device IDs remain, the Air pairing is active, and TLS/settings fingerprints match. The physical Air sync was not repeated in this acceptance.

`/usr/local/bin/juno` resolves into the installed app. Help/version and authenticated status/tasks/routines/sources/conversations passed through the default same-user host socket, without a connection file or Keychain CLI credential read. The socket directory is 0700 and socket 0600; no credential file exists there. Installed code signature remains valid after invocation. CLI metadata intentionally reports 0.2.38.dev0; the legacy API health version string is not the native release version. Saved tasks returned no error and honestly retain their stale indicator; reads do not refresh providers. No live chat message, task creation/completion or email was used as an acceptance test.

TaskDock Settings displays build 2020, existing read access, exactly the two previously approved chair-email completion routines and unchanged publishing destination. Clicking its already-enabled completion approval control succeeded without the former Not found error. Current active scope remains the same exact Juno column, unassigned-only, with both chair fingerprints matching their approved routine policies. The grant file was rewritten by that idempotent action, so its post-action byte fingerprint is not claimed unchanged. The pre-reopen grant/configuration comparison passed. No permission was expanded, revoked or replaced. Destructive/revocation controls were not exercised on live data; their API path coverage passed the isolated five-case test.

Preservation query note: the first post-start device audit used a UUID-array cast against a varchar ID and failed read-only. Corrected query and active-Air check passed. Historical revoked desktop credentials are not a new pairing failure. No active test process remains. Remaining owner action: use the Air normally; do not re-pair. Existing unrelated source changes stay unstaged. No GitHub push.


## December 2 — owner-authorized source publication

The owner explicitly authorized committing and pushing the verified Juno and TaskDock source updates after installed acceptance. Juno publication stays on `chore/project-rules`; TaskDock stays on `codex/beta3-18-hub`. Source snapshots and exact changed/untracked file fingerprints were captured privately before publication work, with both indexes initially empty. The unrelated deleted enclosing-root README is excluded and remains untouched. No sibling project source is added to the Juno repository. No installer, database, private acceptance record or credential is a commit input.

Publication preparation retains the installed application code exactly. A Beacon regression fixture now uses explicitly fictional assessment text and an obvious synthetic UUID; release notes reflect installed acceptance. The focused source recheck passed 23 CLI/transport/reader tests and the five TaskDock proxy tests. A TaskDock fixture recheck initially failed because its requested disposable parent directory did not exist; the corrected run uses an existing private scratch parent, with no production access. Existing packaged verification (410 Juno tests/15 groups; 29 TaskDock managed-write/publishing tests) and live installation acceptance remain recorded above. No installed app was stopped, replaced or re-paired for Git publication. Commit and remote-tip hashes are reported in the owner chat after push verification.


## CI repair after source publication — December 2

Juno source publication `ae3b93e` passed GitHub source-check and isolated CLI jobs (run 46980058469). TaskDock full CI exposed both fixture lifecycle issues and real browser behavior bugs. Commits `0db1d16`, `2793743`, `439747b`, `79af1af` and `d1e954d` preserve all test gates and add regressions. API/unit and browser acceptance now run independently so the complete suite fits its deadline. Fixture changes isolate view preferences, await intercepted responses and use observable readiness rather than fixed frame counts.

The source fixes prevent recurrence preview POSTs from clearing an editor's unsaved marker, and keep view-only sorting enabled during background refresh once the first task load succeeds. Both regressions were reproduced against the old behavior; the fixes passed repeated Chromium and WebKit checks. The browser suite now contains 206 cases and the JavaScript unit suite 71 cases. TaskDock's final full CI run is 46999939444 on `d1e954dc7fab75797837df2c4e4b4519c443a8c7`; Check that run for its final status; the completed acceptance result is retained privately alongside the fixture results. Source details live in TaskDock's `docs/ci-browser-acceptance-2026-12-02.md`.

Installed identities remain Juno 0.2.38/build 84 and TaskDock build 2020, with the exact installer identities recorded above. No production app, record, credential or laptop pairing was changed during CI repair. The TaskDock application fixes are source-only and have not been installed. No local test process remains; bounded fixture results and the preservation comparison are private in `.local/ci-fix-20261202/`. The unrelated enclosing-root README deletion remains excluded.


GitHub cancelled the follow-up documentation commit's macOS CLI job before execution because no hosted arm64 runner acquired it (run 47001039089). The pure-Python CLI job now pins the supported `macos-15-intel` runner, retaining the exact test command and assertions. This does not claim native arm64 binary coverage. TaskDock's final browser run initially encountered two transient transport errors after 204 cases passed; the same two cases passed 12 repeated isolated checks, and the unchanged full acceptance job was rerun. Check the final run statuses and private acceptance record rather than treating the first attempt as green.
