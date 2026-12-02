# Architecture decisions

Date: October 29, 2026. These decisions guide implementation; they do not claim a deployed service.

## Adopted direction

| Area | Choice | Reason |
| --- | --- | --- |
| Interface | SwiftUI with AppKit window/menu integration | A standalone native Mac app with its own Dock presence, direct native editing controls and no browser requirement. |
| Mac application | Compiled Swift `.app` bundle | Replaces the proposed Tauri/Rust/React stack after the user emphasized a standalone app like TaskDock. Keep work data and business rules in the Python service. |
| Service | Python 3.12+, FastAPI, Pydantic, HTTPX | Fits the existing application ecosystem, typed boundary validation, and explicit integration adapters. |
| Primary storage | PostgreSQL | Shared transactional records and access controls independent of either Mac. |
| Semantic retrieval | pgvector within PostgreSQL | Keep embeddings adjacent to canonical memory records so updates and deletion can be coordinated transactionally. No separate ChromaDB service. |
| Database access/migrations | SQLAlchemy 2 and Alembic | Explicit schema evolution and a stable relational layer. |
| Model boundary | Provider adapter with configurable approved endpoint | No vendor dependency in memory or planning logic. No external model calls with real data until approved. |
| Model operation | Retrieval with traceable sources; structured outputs validated by code | Generated prose cannot authorize an action or replace canonical task/calendar state. |
| Testing | Python behavior/integration tests and native Mac interaction checks; HumanLab coverage to be extended | HumanLab's existing browser instrument cannot test SwiftUI. Do not claim browser testing covers the native interface. |

Python dependencies are locked in `backend/requirements.lock`. PostgreSQL 17 is installed for isolated local development. The available Swift compiler builds the native app; Rust and Node are not needed for this interface. The development bundle uses this checkout's environment. The separate installer builder bundles pinned standalone Python and Postgres.app server runtimes, eliminating the checkout/Homebrew dependency for recipient Macs. Each installed preview uses independent local storage until approved shared hosting is connected.

The development app starts its helper automatically, receives a short-lived credential through a private pipe, and keeps it only in process memory. The helper revokes its previous development credential on restart and its current credential on clean shutdown. Tokens are not persisted by the app. Keychain-backed credentials remain required for a future connection to an approved shared service; they are not implemented in this local preview.

## Data location and deployment

The user explicitly selected: keep real work data on institution-approved systems until permission for external services is confirmed.

Therefore development uses synthetic fixtures in a local-only environment. Do not copy production TaskDock data or credentials into fixtures, HumanLab sessions, model requests, or reports. Select an approved shared host before real-data deployment. Hosting on the desktop alone cannot meet the laptop requirement when the desktop is off.

Recommended production shape: both Mac clients connect over authenticated HTTPS to one institution-approved shared service and PostgreSQL database. A model endpoint must also be approved for the information it receives. A local/approved model endpoint is supported by design; no particular locally installed model has been verified.

For the single-user beta, use independently provisioned device credentials stored in macOS Keychain and only hashed credentials on the service. Map each credential to an owner; never accept an owner ID from the client as authorization. Permit per-device revocation. Require all queries to be scoped to the authenticated owner. Add institutional SSO before a broader rollout if required. Browser test credentials must be separate and ephemeral; no long-lived credentials in browser localStorage.

## TaskDock connectivity and stale data

TaskDock's installed API is loopback-only. A shared server cannot directly call a laptop's or desktop's `127.0.0.1`. Do not expose TaskDock publicly or copy its SQLite database to solve this.

Implement a desktop-side read-only bridge: when Juno runs alongside TaskDock on an authorized Mac, it fetches the workspace API and sends a normalized snapshot to the approved Juno service. Keep the TaskDock bearer token in Keychain, separate from the Juno service credential. The service stores source device, fetch time, source revision, and last error. If both apps are not running, use the last successful snapshot with a visible freshness warning. Never overwrite a successful snapshot with an empty result caused by a connection failure.

Two TaskDock installations may contain different workspaces. Each bridge must have an explicit workspace binding. Do not merge them just because they share a display name. Start with the desktop workspace as the primary source; whether Dan's laptop TaskDock is synchronized with it remains unverified. Juno's own memory synchronization is separate from TaskDock synchronization.

Use `/workspace/tasks`, not the imported-only `/tasks`. Fetch all pages, include completed records for diary evidence, exclude archived records initially, and use `expected_snapshot` after the first page. Detect HTTP 409, inconsistent counts, duplicate IDs, or revision changes; fail the refresh without publishing a partial snapshot. Preserve stable source IDs and parent links. A connector GET must not trigger a source sync or writeback.

## Calendar

Give Juno its own Google Calendar read-only authorization on the approved service. TaskDock's existing Google connection is not evidence of calendar-read permission for Juno. Do not reuse another app's OAuth tokens. Initially select calendars explicitly; expand recurring events over a bounded planning window and retain timezone, all-day, cancellation, and free/busy semantics. Do not treat an all-day informational event as a full-day commitment automatically. Union overlapping busy intervals before subtracting them from work hours.

## Storage model

All user records carry an owner ID. Proposed tables:

- `devices`: credential hashes, revocation, mode/settings revision.
- `conversations` and `messages`: messages, timestamps, mode at generation, provenance references.
- `memories`: text, category, source references, confirmation state, effective dates, revision, deletion state.
- `memory_embeddings`: embedding model/version and vector linked to the canonical memory revision.
- `diary_entries`: local date/timezone, draft/provisional/confirmed state, narrative, structured events, source references.
- `source_connections`, `source_snapshots`, `source_items`: source/workspace identity, fetch time, revision, availability and normalized records.
- `people` and `capability_evidence`: employee availability context and confirmed examples of independence/skills.
- `semester_schedules` and `schedule_exceptions`: effective ranges, room/staff identity, timezone, intervals and overrides.
- `task_context`: source-task reference, duration estimate/correction, blocker dependencies, next check, resumption note. Does not become a competing task hub.
- `check_ins` and `recommendations`: resumable interview state, evidence, missing information, proposed next steps.
- `audit_events` and `deletion_suppressions`: metadata for changes and protection against silently regenerating deleted memories.

Use optimistic revisions for edits and return a conflict rather than overwriting a newer change. Memory changes and dependent embedding removal happen in one transaction. Deliberate deletion removes active retrieval/derived content; backup expiry and any source deletion choices must be visible in the UI. Audit metadata must not retain deleted text as a hidden copy. Validate retrieval behavior in a new conversation after corrections/deletions.

## Implementation sequence

1. Read-only integration contract and synthetic fixtures; build discovery evidence.
2. Shared service schemas, owner authentication, migrations, and memory APIs with a disposable PostgreSQL test environment.
3. Native SwiftUI interface exercising the real service: memory review/edit/delete and locally persisted meeting-mode setting. Implemented in the development preview.
4. Independently packaged runtimes and native verification delivered for `0.1.0-preview.1`. Delivered in preview 2: persistent conversations, offline-capable diary/check-in, and a local-only LM Studio-compatible model connection. Keychain-backed shared-service credentials and remote endpoints remain future work.
5. Calendar and TaskDock bridge, planning behavior, an appropriate HumanLab native adapter or clearly bounded service-only scenarios, and real two-Mac verification on approved infrastructure.

## Unresolved environment facts

- Approved institution host, database, and model endpoint: needed before real data; does not block synthetic local work.
- Google authorization registration and allowed callback origins: needed before real calendar access.
- Laptop TaskDock workspace relationship: needed before enabling a second task bridge.
- Exact work hours and check-in reminder time: configurable user setup, never invented.
- Signing/notarization identity and actual laptop access: needed before distribution/two-device signoff.

Do not ask the user to choose frameworks or database libraries. Ask only for unavailable institutional access facts or consequential deployment decisions, with a concrete recommendation.

## TaskDock API v1 — October 29, 2026

Preview 3 implements the supplied local read-only integration contract. Dedicated credentials live in native macOS Keychain, are passed transiently to the local service, and are never stored in PostgreSQL or given to a model. Immutable dated snapshots and separately dated history caches retain source data without replacing TaskDock as its system of record. Initial and changed workspace/device identities require review; refresh promotion is atomic and rejects concurrent replacement. No calendar, shared host, cloud fallback or task writes are enabled by this work. See `TASKDOCK-CONNECTION.md` for acceptance evidence and remaining limits.


## Approved work Mac host and offline edits — October 29, 2026

The user designated this computer as the approved shared system and explicitly requested offline laptop entries and edits. Preview 4 uses this Mac's existing Juno state as the canonical workspace, a private TLS LAN surface, one-use 15-minute pairing invitations and native certificate pinning. Device credentials remain hashed on the host and in laptop Keychain. The laptop stores owner/host-scoped copies and durable optimistic edits, then uses atomic operation IDs and expected revisions on reconnection. Conflicts retain the queue for manual resolution; existing standalone data is not merged. No cloud deployment, router forwarding, system-wide trust change, firewall weakening or sleep-policy change is authorized or performed. The host currently runs only while Juno is open and this Mac is awake. See `SHARED-HOST.md`.


## IP-based LAN pairing repair — October 29, 2026

Use the work Mac’s private IPv4 address in new pairing files, per the user’s wired-desktop/Wi-Fi-laptop preference. Include IP and hostname SANs in generated certificates and keep exact certificate pinning. Do not install a trust root or disable hostname/certificate verification to make browser tests pass. The localhost-only initial certificate was replaced only after confirming no active laptop pairing; old files were retained privately and unused invitations invalidated. Native errors distinguish network reachability from pairing/identity failures.

## Overnight reliability and evidence — October 29, 2026

Preview 6 makes offline operation acknowledgments and host-record mappings durable, retains revoked queues on disk and introduces explicit scoped conflict decisions. Cache identity is pinned certificate plus owner, allowing a fresh verified invitation at a changed IP. Known conflicts pause writes until reviewed; unrelated queued work is preserved.

Preview 7 adds one validated current source per owner/provider: Beacon complete alert feed, manual calendar exports and semester schedules. Imports stay on the approved work Mac and are exported read-only to paired laptop caches. Beacon uses a dedicated user-supplied Keychain key and loopback-only GET, with no credential discovery. Calendar recurrence uses pinned icalendar/recurring-ical-events libraries inside bounded date windows; no OAuth or network subscriptions. Manual semester rows distinguish occupied rooms, employee scheduled availability and personal meetings. No employee capability/performance is inferred from availability. Source replacement/deletion removes superseded canonical source text and invalidates dependent replies, including in-flight generation checks.

No new cloud provider, external messaging or institutional scope was introduced. A real Beacon key, calendar file, actual laptop offline-edit acceptance and HumanLab native acceptance remain user setup/acceptance work, not code blockers.

## Preview 8 connection versions

Direct-provider disconnect/authorization denial and TaskDock saved-evidence denial advance the current source version so older reads cannot reactivate it. An empty connection or removed network copy keeps one content-free version marker per owner/source. Removal erases imported text, origin/account/resource metadata and derived replies; the marker contains only control state and is excluded from Evidence, model context and laptop cache. Local Connections metadata supplies its version for a later explicitly reviewed read. This avoids absence → read → removal → absence accepting an obsolete first read, without introducing a source-content archive or another schema migration.


## 2026-11-19 — Dean briefing audience and continuing topics

The Dean’s main talking points focus on classroom impact, systemic technology issues, current blockers and decisions, policy/training/staffing projects, submitted spending and planned purchases. Individual printer servicing and consumable records remain available in separate source review notes. Clearly stated multi-classroom disruptions remain eligible. Monitoring findings and task closures retain their evidence limits.

Owner-confirmed continuing topics are stored as planning agenda data with editable status and optional reporting week, using revision checks and the existing paired-owner permissions. Explicit report rebuilding preserves the previous version in immutable history. Automatically prepared or edited reports remain protected from background replacement.


### 2026-11-20 — One app connection vault without changing provider scopes

Keep credentials in one app-scoped local Keychain item, using exact service/account entry keys so managed writes remain distinct from TaskDock reads and Beacon issue credentials. Never collect the macOS password or loosen access controls to avoid prompts. Migrate only after successful legacy authorization, retain original items for recovery, and fail closed on denial/corruption. Persist a forget tombstone before legacy removal. Cache only in the running app and clear on session resignation/sleep. Initial migration may still prompt for each old item; later preview identities authorize one consolidated connection item. Stable production signing remains a separate distribution concern.


### 2026-11-20 — Direct absence reports are bounded schedule actions

Treat an explicit report about a known worker’s full-day absence as authorization to save dated availability exceptions. Parse supported dates deterministically; ask for clarification on unfamiliar names, partial days or ambiguous periods rather than asking a model to authorize a write. Persist the schedule change and complete chat reply in one owner-locked transaction. Keep regular shifts and existing holds, flag affected holds, and reuse the same schedule persistence path as Settings. Replacement windows are proposals requiring fresh work-calendar coverage, confirmed staff schedules, room access/classes and holds; never silently assign or reserve. Historical informal proposal notes do not override structured absence exceptions.


### 2026-11-23 — Hold ambiguous same-day catch-up work

Under wait/latest recurrence, reconciling an overdue completion on a new scheduled day must not immediately publish another copy of the same work. Keep the current occurrence deferred for review; never infer that it was performed or mark it complete from the earlier task alone. Apply this before initial planning as well as when releasing deferred work. A future scheduled occurrence can proceed under the original missed-run policy; explicit overlap and all-occurrence rules are unchanged. Individual source completions still require owner-confirmed scope and provider readback.


November 25, 2026 — Stable local Juno signing and source compatibility: pin the existing local development certificate fingerprint together with the exact Juno bundle identifier in the designated requirement. Fail the build if the identity is missing; never generate replacement identities or fall back to ad hoc root signing. This is local development signing, not Developer ID/notarization. A first transition from earlier ad hoc builds may need normal Keychain approval. Legacy credential entries remain recoverable. Known server-root and Beacon retained-issue account aliases reuse the existing vault, with forgotten-entry tombstones and separate read/write scopes retained. Maintenance scripts must not read production credentials through a separate security CLI process; source refreshes use Juno's native vault.

Beacon administrative `not_required` closures are accepted only as resolved administrative state and never as a verified equipment repair. Free-text decision-authority descriptions are retained as bounded context while machine-readable authority stays unknown. Existing recovery verification and completeness checks remain mandatory.

November 25 report acceptance: fresh source evidence is reconciled into new immutable report revisions while preserving existing editorial writing, policy/training/office topics and financial uncertainty. Undated archive completions remain selectable as last-update evidence; Modified is never substituted for a completion date. The archive evidence identity function and selected archive sheet identifier must have separate names so recipient-scoped preview/save works for both dated and undated rows.
