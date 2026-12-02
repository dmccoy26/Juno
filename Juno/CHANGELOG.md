# Changelog

## Unreleased

### Added
- Explicit HTTP CLI for saved status, sources, tasks, routines, reports and conversations; stdin chat submission requires write acknowledgment and a stable request ID.
- Juno-scoped standing rules, source checks and isolated CLI CI.

### Changed
- Document command-line credential boundaries and multi-project hook setup.

### Fixed
- No installed application change in this source-only increment.

## 0.2.38 — build 84

### Added
- Same-user local CLI transport reusing the running work-host session without credential export or new pairing.
- Packaged `/usr/local/bin/juno` launcher using the bundled runtime.

### Fixed
- Empty-example checks cannot be bypassed by secret-pattern exceptions; private-key checks include binary fixtures.

### Included maintenance since 0.2.33
- Hold ambiguous catch-up occurrences after an overdue task is completed; keep later scheduled work eligible.
- Reconcile explicit chair-email sent confirmations with separately approved TaskDock tasks and suppress catch-up duplicates.
- Accept Beacon administrative closure evidence without asserting verified recovery; retain undated archive evidence correctly.
- Reuse saved account aliases and stable local signing identity to reduce repeated credential prompts.

Validation: installed 0.2.38 passed 410 packaged tests and all 15 distribution groups. Work-Mac preservation, default CLI connection and TaskDock Settings acceptance passed; physical Air synchronization was not repeated. No emails were sent by acceptance tests.
