# Porchsite: BACKLOG (open items only)

> The single source of truth for deferred work. Read it every session;
> update it the moment a defect is found or resolved. Done = DELETE the line
> in the same commit as the fix. This repo is public: generic wording
> only.

## Triage
- **BLOCKING**: breaks the build, wrong or harmful output, data loss. Fix now.
- **DEGRADING**: still works. File it and keep moving.

Prefixes: `CF-` Cloudflare edition, `SV-` server edition, `TH-` themes,
`SP-` spec, `P-` the two-edition plan. Status: OPEN / IN-PROGRESS / BLOCKED.

## NOW (sprint 2026-10-17, in order; owner: performance first)
1. **PERF-6** OPEN: a cold public page still costs about 17-23 ms of CPU
   (typical, hosted, measured 2026-10-18 after PERF-5) against the free
   plan's 10 ms; repeat visits answered "not changed" are about 5 ms. Find
   where the time goes stage by stage, then cut the biggest costs.
   Measured locally (median 16 ms per cold GET /): checking and decoding
   the site data 22%, building the page from the theme 14%, setting up
   sign-in handling that a public page never uses 12%, garbage collection
   9%. Cuts, smallest first:
   - **PERF-6b** HELD: the same request checks the site data twice (when
     reading the facts and again for the page). Removing the middle check
     (branch at d962bfa, all correctness and parity checks pass) saved only
     about 0 to 1.2 ms (paired medians, 9 of 12 looks faster, 3 slower):
     the first and final checks are the real cost and must stay. Not worth
     touching validation for that; revisit only with a larger design.
   - **PERF-6c** OPEN (server edition): defer unused full-entry and
     highlight collections, preserving template consumption, escaping,
     heading policy, embed provenance and deep-check proof. The Worker
     now defers those two collections; local 200/500-entry paired medians
     improved 0.7–8.1 ms across three looks, while sample-site results
     were mixed. A server port needs its own measurement and approval.
2. **PERF-7** OPEN (round 2 profile, 2026-10-18, after PERF-6a/6c): a cold
   page on the 12 sample sites now costs 12.9-18.7 ms (typical, local);
   still all over 10 ms. Largest shares: checking and decoding site data
   25%, building the page 15%, memory clean-up 10%. A 500-entry
   event-heavy site costs about 57 ms. Cuts to measure, every check kept:
   - **PERF-7a** HELD (failed): the decode repeats scans and copies
     within one read. The scans and sorts are small and fixed-size; not
     copying already-ordered lists (branch 8513d21) made 500-entry sites
     8-12 ms SLOWER. Not shipped; do not retry without a new design.
   - **PERF-7c** HELD: reading the site facts as plain rows instead of
     one object per row (branch 4d966f1, all checks pass) was mixed on
     500-entry sites: services 1.6 ms faster, personal 0.4 ms slower. Not
     a clear win; not shipped.
3. **PERF-4b** HELD: the cost of storing a page on a first visit when
   PERF-4 is on (about 8 ms locally). Reusing the bytes already built
   (branch c596b06, all checks pass) saved only about 0.4 ms, mixed. Since
   PERF-4 is off by default, not worth shipping alone. The larger option,
   proving freshness with a narrower query, needs a spec and security
   review; revisit only if an owner enables PERF-4.


4. **PERF-9** OPEN (found 2026-10-18 by GATE-2's baseline): database rows
   read per first page view grow with site size. PERF-9a (a trigger-kept
   content counter) cut the 200-entry fixture's ordinary reads from about
   1,741 to 1,304 (304s 875), released with the owner's yes on its extra
   writes and stale-validator reads. What still scales with entries is the
   render path (about 428 rows) and the facts reads; with prepared copies
   on, admission (AF-7T-C3, drafted) is the next cut. Until then, prepared
   copies are a small-site setting.
   With prepared copies on, a plain GET served from a stored copy still
   reads the full facts proof (about 542 rows locally, 554 hosted on
   porchsite.dev) and a 304 about 140; only copies-off pages and 304s use
   the counter. That proof is the next copies-on cut. The first hosted
   f343361 run read less (116 plain, 85 on 304s) and was not reproduced.


7. **RA-9L** OPEN (Hand, 2026-10-18): every Worker upload resets
   `observability.redact_query_string` to false, so an owner's update
   silently drops the log redaction RA-9 set at install. The update path's
   upload metadata must carry it (as the installer's does).

8. **PERF-10** WONTFIX 2026-10-18: the typed D1 adapter (5f76992) measured
   slower, not faster, in its declared 72-process cohort (median +0.9 to
   +1.3 ms in all three classes, the at-cap interval wholly positive), and
   Hand's hosted A/B found no /collect regression to fix (a55686c mean
   7.7 ms vs 3f0141a 8.3). Branch kept for reference; not shipped.

11. **AF-9** OPEN (owner, 2026-10-18, visiting-assistant test): every page's
   JSON-LD is WebPage or CollectionPage (cloudflare/src/structured-data.ts).
   Entries should be Article or BlogPosting with headline, author,
   datePublished, dateModified and image, both editions.
   IN-PROGRESS: spec e95829c (visible fields only, invariant 23). The
   first build cost entry pages +8.2 ms (a separate template parse cache);
   4c1f190 shares the warmed cache and entry pages now measure +0.25 ms
   (no HOLD). Ships alone as an AF-9-only candidate (cards off) once all
   four CPU classes pass.
12. **AF-10** OPEN (owner, 2026-10-18, same test): in a list page's Markdown
   copy (index.md), cards run together as long link labels. Each card
   should be its own list item: `- [Title](url): summary`.
   HELD 2026-10-19: card projection costs home +2.9 ms (CI above zero)
   and Markdown +8.1 ms, about 800 extra template dispatches per home
   page. Redesign so the card work runs once per page, then measure.

13. **PERF-12** OPEN (Hand, hosted on porchsite.dev, a55686c, 2026-10-18):
   cold page GET CPU averages 10.2-10.4 ms (p50 8-8.5), at the free
   plan's 10 ms limit; plain 7.5, 304 7.2. Attribute cold CPU by phase and
   cut the largest cost.
   The plain-inline Markdown shortcut (spec c9db60e, candidate 4502712) was
   measured and HELD 2026-10-19: public cold pages +0.6 ms (copies off) and
   +1.6 ms (copies on, first view), both intervals spanning zero; only a
   200-entry syntax-heavy first view gained (-9 ms). It was a guess, not
   attributed; profile cold GET by phase first (PERF-13's method).

15. **PERF-13** OPEN (Hand, hosted on porchsite.dev, f343361, 2026-10-18):
   the visit-stats beacon (/collect) averages about 10.6-12 ms of CPU, with
   about half its requests over the free plan's 10 ms limit (no errors
   seen yet). A request past the limit can be stopped, which loses that
   view's stats; pages are a separate request. AN-2 adds up to about 1 ms
   locally. Hosted check on 534c7e2 (2026-10-19): rule not triggered
   (pairs +0.09 and +1.67 ms), so it stays. Attribute /collect CPU by
   phase and cut it.

16. **AN-3** OPEN (Hand, hosted on porchsite.dev, 534c7e2, 2026-10-19):
   each recorded view reads rows that grow with that visitor's own views
   that day (about 213 rows and 13 ms of CPU near the 200th), so one
   visitor's day costs on the order of 20,000 reads. Capped views are
   cheap (about 8-9 reads, no writes). The local row fixtures only cover
   visitors with a few views. Find the per-visitor scan on the recorded
   path, make it read a bounded number of rows, and add a many-views cell
   to the row gate. A counter trigger would end the scan, but older
   releases check meta.changes === 1 on the pageview insert, so it needs
   two releases: first accept changes >= 1 and drop the recount, then add
   the trigger once that release is the rollback target.

14. **TEST-1** OPEN (fixed in the current test 2026-10-18, 291a7b9; the
   archived a55686c and earlier copies still compare timing fields, so the
   upgrade check can still flake until they age out of the window).

## BLOCKING
- **RA-12** IN-PROGRESS (found 2026-10-19): the Grok Bot template's skills
  were stuck at 2026.10.13-7bde887. Since 2026.10.20-2e7a1a8 every release
  pins and publishes them, porchsite.dev/skills* is served by the
  downloads Worker, and the skills publish check passes in full. Left:
  retire the old hand-deployed skills Worker (kept as the rollback,
  route-less) on or after 2026-10-21.

## STAGE 4 (2026-10-15, after S3-6/S3-7): what a real listing site needs
Found building a single-property listing site on the live release.
- **S4-2** OPEN: Many photos from the owner's phone at once. An assistant
  without a code runner can't send 40 photos (base64 in a tool call is
  about 16 MB of text). A signed-in owner page that takes many photos,
  shrinks each in the browser (S3-6 rules), strips location (S3-7) and
  tells the assistant the stored paths. Security review first.
- **S4-4B** OPEN (only when asked, after browser push ships and is tested):
  approval alerts by email for the server edition and owners using their
  own domain. No paid mail-service path for hosted default-domain owners.
- **S4-7B** OPEN: an openable visual preview for the assistant. Requires
  owner consent per writer connection and a separately reviewed capability;
  the authenticated MCP inspection copy does not complete this browser goal.

- **S4-10** OPEN (designed 2026-10-16): most newer-format requests already
  take the Cloudflare fast path; the SDK still handles the 2026-07-28 format
  and requests with extras (_meta, initialize capabilities, ping,
  notifications/initialized). Step 1: log which path each /mcp request takes
  (path, fallback reason, method, version, app's public name; never the
  owner's label, tokens or params). Step 2: widen the fast path only for
  shapes proven byte-identical to the SDK on a shared fixture set. The
  server edition has no fast path; add one only if its timings call for it.
  No reconnect.
  Step 1 HELD 2026-10-18: logging every /mcp request (branch 8ee4c0e,
  spec ea33d1e, both reviews passed) measured +0.13 ms on refusals and
  inconclusive elsewhere, so it fails its no-measurable-cost gate. Next
  design: log only requests that take the slower SDK path, which is the
  data we need, so the fast path pays nothing. Refused requests are then
  not logged at all; if a later design logs them, it keeps the single
  access_refused code (no hint whether a key was sent) and needs a new
  security review.
- **RA-11** OPEN: One clean Claude run in the plain Claude chat app (no
  browser extension, only the two source files), to settle whether a
  non-technical owner gets through with Claude at all. Round 3's Claude run
  is invalid: it was given the wrong files.
- **RA-8** IN-PROGRESS: Each harness at its best. Done: the assistant
  guide (by app), and Grok Bot's Porchsite template, public and linked.
  Left: a Porchsite setup for each other app (a Claude Project or Skill, a
  custom GPT, Meta AI's skills), then a run with each.

## AGENT-FRIENDLY PUBLIC SITES (owner's business case, 2026-10-17)
Goal: every site is easy, quick and cheap for AI agents to read, on either
edition, without exposing anything an agent shouldn't see. Rules: nothing
may depend on Cloudflare (each item passes on both editions); friendliness
never widens access (on a private site every new path returns today's blank
404); no traffic or ranking claims to owners, only "cheaper and easier for
agents to read". Spec first (one SPEC.md section for AF-2..AF-8), with
security invariants written before the spec.
- **AF-7H** OPEN: hosted CPU and database-read/write measurement before
  default enablement of prepared public pages. The D1/PostgreSQL backend is
  operator opt-in and remains off by default. Local process CPU is diagnostic;
  it does not establish hosted savings or lower database cost. Resolve the
  local large-site entry p95 regression before considering default enablement.
- **AI-3** OPEN: site_check reports AI-reader facts on request (photos
  without alt text, embeds without a caption, pages without a description,
  heading order). Facts, never advice. PARKED 2026-10-18 behind PERF-6:
  computing the facts on every check cost 4-25 ms against a 1 ms budget,
  and even checking per-item fingerprints on read cost 2-4 ms (up to
  about 13 ms on large sites). Next, when resumed: prove that every write
  path in every supported release changes each item's version marker; if
  so, compare markers on read and fingerprint only at write (both reviewers
  agreed to this, given complete marker lists and the audit); if not, check
  a bounded slice per call. Correctness reference: branch at f1bafb2.
Not now (watch): MCP server cards, WebMCP, NLWeb, signed agents, pay per
crawl, agents.json, ai.txt. No demonstrated consumers for small sites.

## OWNER REQUESTS (2026-10-16)
- **DR-1** IN-PROGRESS: sprint reports live on fleet.c52.com (the owner's
  one private playbook), one "<Project> reports" stream per project, no
  expiry, weekly batch approval. Changed 2026-10-17: all updates to the
  playbook go through the owner's one always-on assistant; PMs send their
  report there instead of filing drafts, so no per-PM write key. No new
  engine code.
- **PB-2** OPEN (when needed): playbook look option to show the latest N
  entries per stream on the contents page, with an "All →" link, so report
  diaries don't crowd the home page.

## DEGRADING
- **OPS-2** OPEN (found 2026-11-30): server-edition installs with a hot
  standby need the multi-host DSN form,
  `postgresql://USER@primary:5432,standby:5432/DB?target_session_attrs=read-write`
  (asyncpg >= 0.30, our floor, supports it). The production install was
  switched 2026-12-05. Left: document the form in the install notes.
- **FEED-1** OPEN (found 2026-12-05): no site-wide feed. `/feed.xml` is a
  404 and only per-stream feeds exist, so a reader given the home page
  subscribes to whichever stream is listed first. Add an all-streams
  `/feed.xml`, listed first in the page's feed links. Both editions.
- **FEED-2** OPEN (found 2026-12-05): feed entries are never updated.
  `<updated>` is the entry's date at 12:00Z, so an edit never reaches
  readers, and `<id>` is the entry's URL, so a changed slug or external
  link shows up as a duplicate. Fix: take times from approvals, add
  `<published>`, and give new entries an id that never changes while
  keeping today's ids for existing entries. Both editions.
- **FEED-3** OPEN (found 2026-12-05): feeds carry only the summary, no
  `<content>`. Full text, per stream, is the owner's call. Both editions.
- **FEED-4** OPEN (found 2026-12-05, unverified): the feed's XML escaping
  does not remove characters XML forbids (C0 controls), and no input check
  was found that rejects them. One such character in a title or summary
  would make the whole feed unreadable. Prove it with a test first, then
  strip them in both editions.
- **FLEET-1** IN-PROGRESS (found 2026-11-30, owner): an operator's status
  site run on this engine drifts out of date. Diagnosed 2026-12-05: one
  assistant publishes by hand, so newer reports are skipped and guide
  pages stay at their first draft; the CPU failure in CF-30 blocks it from
  listing the site first (fixed by CF-30, unreleased). Gap list sent to that assistant. Left: release,
  then confirm the gaps closed.
- **SEC-1** OPEN (found 2026-12-05): `npm audit` in cloudflare/ reports
  19 advisories (1 critical, 10 high), including runtime packages the
  Worker ships (@modelcontextprotocol/sdk, zod, hono). Triage which reach
  the deployed Worker, upgrade those with every gate passing, and note
  dev-only ones.
- **SEC-2** OPEN (found 2026-12-05, split from SEC-1): the Worker ships
  @modelcontextprotocol/server 2.0.0 (pinned exactly by agents 0.24.0)
  with two advisories, fixed in 2.3.0. Getting there means agents 0.35, a
  breaking change on the sign-in and MCP transport path. Threat model,
  then upgrade, both with security review. Both advisories are reachable only after sign-in
  (checked 2026-12-05). Also: an application-side request byte cap is
  possible on 2.0.0 and is not set today.
- **CF-31** OPEN (found 2026-12-05, CF-30 security review): MCP search
  matches a stream's internal title but not the menu label visitors see,
  so searching for the visible label finds nothing. Match the label too,
  both editions.
- **VAL-1** OPEN (found 2026-12-05, FEED-R1 security review): an entry's
  external link written protocol-relative (`//host/path`) is accepted as a
  local path. Treat it as external (or refuse it), both editions. Info
  level: nothing private leaks and feeds stay valid.
- **OPS-1** OPEN (found 2026-11-07): nothing retires worktrees. Every
  review, test and baseline run made its own (`porchsite-<item>-<role>`,
  about 640 MB each with node_modules and build output). 434 had piled up
  (46 GB) before a manual cleanup removed 426. Rule, at each sprint close
  and before each release: the PM removes every worktree that is clean,
  or holds only untracked build output, and whose HEAD is on origin/main
  or on a branch (`git worktree remove`, then `git worktree prune`). A
  detached HEAD that no branch contains gets a local
  `refs/archive/wt/<name>` ref first. Keep anything with uncommitted
  edits, and name it in the sprint report. Reviewers use one worktree per
  seat, reset to each SHA under review, not one per SHA. Pre-deploy
  database dumps (`<site>.<UTC>.sql`) stay for 30 days after the next
  good release, then go. Done when the rule is in the PM close steps and
  a sprint closes with no stale worktrees left.
- **TEST-2** OPEN (found 2026-10-20): the release build runs vitest
  directly, so the node checks in `npm test` (beacon, heading, recovery,
  alerts page, theme version, skills) are not release gates. The skills
  build itself still runs and refuses on bad input. Fix: run `npm test`
  (or those checks) in downloads.sh.
- **DEP-2** OPEN: moving the agents package to its current major version
  changes the MCP runtime the Worker ships (it pulls a newer MCP server).
  Needs its own spec, security review and an MCP parity check; keep it
  separate from test-runner changes. Found 2026-10-18 in DEP-1 scoping.
- **AF-7T-C2** IN-PROGRESS (implementation review): hosted on porchsite.dev (2026-10-18, e88698b),
  prepared copies cut a cold page to about 6.5 ms CPU (typical; it was
  about 21 ms), the first time under the free plan's 10 ms. But database
  rows read per cold page rose from 218 to 484, and "not changed" replies
  from 176 to 240. On the free plan's 5 million rows a day per account,
  that is about 10,000 cold page views a day instead of about 23,000.
  Cut the rows a copy's freshness check reads, keeping every check.
  Candidate implements the reviewed ordinary-304 and advisory-refusal
  contracts. On the 200-entry fixture, reads fall 6,325 to 6,121 for a cold
  edit, 3,472 to 3,269 for a HIT and 1,644 to 1,234 for a 304; writes stay
  unchanged. The first 12-pair HIT CPU cohort triggered a hold: +4.7 ms
  (interval -2.5 to +9.8). One predeclared final 24-pair confirmation gave
  -2.0 ms (interval -11.7 to +6.2), clearing the +0.5 ms median stop bar;
  neither interval establishes a CPU improvement or zero overhead. The
  release rows gate finds all 39 ON cells lower and all 39 OFF cells
  unchanged, with no write increase. Independent acceptance is still owed.
- **AF-7T-C1** OPEN: local prepared-copy HIT improves over live rendering,
  but fresh p95 below 10 ms, warm p95 below 5 ms and clean-MISS incremental
  CPU targets remain unmet on the 200-entry fixture. Keep default-off;
  hosted measurements and further profiling determine release settings.
  State-once transport and grouped-counts proof implemented 2026-10-18:
  12 fresh pairs gave HIT median/p95 10.27/13.55 ms and clean-MISS increment
  median/p95 3.74/7.70 ms. Facts JSON fell 65,178 to 46,427 bytes, but total
  HIT rows read only 3,480 to 3,472. The independent replication found the
  default-off path unchanged (+0.04 ms, inside noise, identical SQL); no
  target is declared met. A HIT still reads about 3,470 rows: that, not
  rendering, is what stands between it and 10 ms.
- **CF-S2** BLOCKED (Cloudflare): D1's binary RPC binding
  (`d1_binding_jsrpc`) could cut the Worker's memory per upload, but it is
  an experimental compatibility flag with no documented hosted
  availability (checked 2026-10-18), and binding still expands bytes to
  number arrays, so it is not zero-copy. Revisit when Cloudflare documents
  it as generally available.

## STRATEGIC
- **CF-S1** IN-PROGRESS: Install without a git account: guide and bundle
  live, with the audit-log check; left: another run on a fresh Cloudflare
  account.
- **SP-C1** OPEN: Publish `spec/conformance/check.py` as a package (with
  the public repo).
- **SP-T2** OPEN: Template contribution by pull request (needs the public
  repo).
- **SP-Q2** OPEN: Which consumer assistants connect over remote MCP with
  OAuth; mark each tested or untested.
  Tested so far: Grok and Claude install and connect. Meta's assistant
  installed only through Cloudflare's MCP (its egress then blocked
  api.cloudflare.com) and its hosted connector never registered with the
  site, so it connected by a hand-pasted code. OpenAI's assistant failed at
  the Cloudflare step (cause not yet known). Docs say ChatGPT custom
  connectors get write tools only on some plans.
