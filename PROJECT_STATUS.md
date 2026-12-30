# Project Status

**Last updated:** 2026-12-30

Short summary to resume the work. The details are in the linked documents, which prevail if something differs.
Decisions marked as internal were taken by the team. The customer has not approved them.

## Current stage

Sprint 2 is in progress. It delivers increment 2 of the [implementation
sequence](docs/mvp-scope.md#implementation-sequence), access and accounts. Authentication and permissions are
finished. Account management ([DEC-013](docs/decisions.md#dec-013-user-account-management)) is finished: the
pull request #48 was merged on 2026-12-29, which closed Issue #47. The Lead Engineer has not closed the
sprint.

**In progress, Issue #49:** a new record could have an `updated_at` a few microseconds earlier than its
`created_at`. The Lead Engineer approved the correction and its regression tests on 2026-12-30, in the branch
`fix/49-timestamp-order`. GitHub Actions and the review of the pull request are pending. There is no
migration, and the existing records do not change ([details](docs/architecture.md#physical-implementation)).

**Acceptance criteria of Issue #47:** the 21 are met, checked internally on 2026-12-29 with both test suites,
the GitHub Actions run of the pull request and the visual review of the Lead Engineer. This is not an approval
of the customer.

## Sprints

Sprints 2 to 5 are an internal roadmap, approved by the Lead Engineer on 2026-12-29
([DEC-014](docs/decisions.md#dec-014-internal-development-roadmap)). The customer has not approved it. "Planned"
means that the sprint has no issues yet, and its implementation is not authorized.

| Sprint | Objective | Status | Issues | Closing date | Completion criteria |
|---|---|---|---|---|---|
| **0: Project Foundation** | Requirements, rules, design and MVP scope | Work finished | #1 to #6, #8 to #11, #20 | Not recorded. Last issue closed on 2026-12-19 | Not recorded |
| **1: MVP Foundation** | First working part: customers, orders, web interface and Python tests | Work finished | #22, #24, #26, #28, #30, #32, #34 | Not recorded. Last issue closed on 2026-12-20 | Not recorded as such. Its content is in [mvp-scope.md](docs/mvp-scope.md#sprint-1-mvp-foundation) |
| **2: Security & Quality** | Browser tests, secure access, permissions and accounts | **In progress** | #36, #38, #41, #43, #45 (documentation) and #47, completed. #49, order of the audit timestamps, in progress | – | The documentation and account management (DEC-013) are completed, reviewed and merged, and the Lead Engineer records the closure here |
| **3: Duplicate Detection** | Warn about possible duplicate orders | Planned | None yet | – | FR-003 is completed and reviewed, and shown to Carlos and Laura |
| **4: Assignment and Execution** | Order history, technicians, scheduling conflicts, statuses and completion notes | Planned | None yet | – | An order can go from Pending to Completed with its history, and it is shown to Laura and two technicians |
| **5: Order Management and Export** | Edit, cancel and reschedule orders, and export to Excel | Planned | None yet | – | All the functions of the MVP are completed and reviewed, and ready for the customer's acceptance |

The dates come from GitHub, in UTC.

**Evidence of the assignments:**

- **Verified on the board by the Lead Engineer on 2026-12-29:** #36, #38, #41 and #43 in Sprint 2, all in Done,
  with nothing in Todo or In Progress. Earlier documents placed #36 and #38 in Sprint 1. This was corrected.
- **Documented in the repository:** #22, #24, #28, #30, #32 and #34 in Sprint 1.
- **Inferred from dates and content:** all the issues of Sprint 0, and #26 in Sprint 1.
- **Not verified:** the assignments of Sprints 0 and 1 on the board, the filter saved in each view, and whether
  Sprint 3 exists there. The names of Sprints 0 to 2 come from its views, as reported by the Lead Engineer.

**Where the work is tracked:** GitHub Projects is used for the daily tracking of tasks. This file records the
continuity of the project and the closure of each sprint.

**Filter of the board:** the project "ServiHome FSM — PRJ-001" has a **Sprint** field. To show the items of one
sprint, use its exact name, for example:

```text
sprint:"Sprint 2"
```

Set this field in each new issue. Without it, the issue does not appear with the filter. An empty Todo column
does not mean that the sprint is closed, because its remaining work may not have an issue yet.

## Architecture

One FastAPI application with API, service and repository layers, SQLite with SQLAlchemy and Alembic, and an
interface in HTML, CSS and JavaScript without a framework. It only accepts connections from the same computer.
See [architecture.md](docs/architecture.md).

## Implemented features

| Feature | Issue | Pull request |
|---|---|---|
| Health check | #24 | #25 |
| Continuous integration, Python tests | #26 | #27 |
| Database foundation | #28 | #29 |
| Customer registration, search and lookup | #30 | #31 |
| Service order creation and lookup | #32 | #33 |
| Administrative web interface | #34 | #35 |
| End-to-end tests, locally and in GitHub Actions | #36, #38 | #37, #39 |
| Authentication and sessions | #41 | #42 |
| Permissions, and access for administrative operators | #43 | #44 |
| Account management | #47 | #48 |

Issue #45 only changed documentation. There are no releases.

**Account management:** in the API, audit table `account_events` with
its migration, list and detail of accounts, creation of technicians without credentials, deactivation,
reactivation and role changes. Every change, also with the local commands, adds its audit record. Simultaneous
changes are protected ([DEC-015](docs/decisions.md#dec-015-locked-transactions-for-account-changes)). The
[limitations](docs/architecture.md#accounts) are documented. In the web interface, the "Usuarios" section,
with a confirmation before each change ([details](docs/architecture.md#web-interface)).

## MVP progress

Of the 13 functions in the [MVP scope](docs/mvp-scope.md#included-in-the-mvp), 2 are complete, 3 are partial and
8 have not started.

| State | Functions |
|---|---|
| **Complete** | Customer registration and lookup. Unique order identifiers |
| **Partial** | Order creation, without scheduling. Authentication and roles, without technician access. Web interface, only for administrative users |
| **Not started** | Duplicate warnings, technician assignment, status tracking, scheduling conflicts, order history, completion notes, order modification and Excel export |

## Latest verified tests

| Where | Date | Commit | Result |
|---|---|---|---|
| GitHub Actions, `main`, run 52637569739 | 2026-12-29 | `0c57f0f` | 673 Python tests and 137 end-to-end tests passed |
| Local, with warnings as errors | 2026-12-30 | Issue #49 | 715 Python tests and 137 end-to-end tests passed |

**Manual check, reported by the Lead Engineer on 2026-12-29:** the accounts of Carlos and Laura were created
manually with the local commands in PowerShell, and signing in through the web portal worked. The team did not
verify it in another way.

**Migration of the development database, verified manually by the Lead Engineer on 2026-12-30.** The team did
not verify it in another way:

- A new backup was created before it, and its integrity and foreign key checks passed.
- The revision `f03e45b68996` was applied, and `alembic check` reported no differences.
- All the previous business records were compared with the backup, and were preserved.
- Authentication, account creation, the visibility of each role and the audit records worked.

The only known defect is Issue #49, whose correction is approved but not merged. What was not tested is in
[test-strategy.md](docs/test-strategy.md#web-interface-validation).

## Pending decisions and blockers

| Topic | Blocks | Who decides |
|---|---|---|
| GitHub Actions and review of the pull request of Issue #49 | Its merge | Lead Engineer |
| Closure of Sprint 2 | Its record in this document | Lead Engineer |
| Relevant modifications and access to the history (OQ-15, BQ-07) | Order history | Lead Engineer |
| Whether to record who creates an order, and who continues after a duplicate warning (BQ-07) | Start of Sprint 3 | Lead Engineer |
| Address rules and missing complements (OQ-10, BQ-02), and simultaneous operations (MQ-10) | Duplicate warnings | Lead Engineer |
| MVP scope, permissions, authentication, duplicate rules and statuses (OQ-26, OQ-06, OQ-29, OQ-02, BQ-12) | Final acceptance | Customer |
| Hosting and HTTPS | Use from phones, and any deployment | Lead Engineer |

The technicians' access also needs decisions before Sprint 4
([dependencies](docs/mvp-scope.md#dependencies-between-increments)). The complete lists are in
[mvp-scope.md](docs/mvp-scope.md#blocking-decisions), [requirements.md](docs/requirements.md#open-questions)
and [business-rules.md](docs/business-rules.md#open-questions).

## Future work after the MVP

Deployment and production readiness come after the implementation of the MVP. They are not part of Sprints 2 to
5, and continuous deployment is not authorized. They include:

- The [deployment prerequisites](docs/architecture.md#deployment-prerequisites), such as hosting, HTTPS and a
  database for operational use.
- **Technical debt:** when the database is busy, only the account changes return 503. Customers, orders,
  sign-in, sign-out and the activity of a session return 500, without saving anything
  ([DEC-015](docs/decisions.md#dec-015-locked-transactions-for-account-changes)).
- The replacement of the [temporary local commands](docs/decisions.md#dec-013-user-account-management).
- **Creation without duplicates:** the server does not recognize a repeated registration after a lost response.
  Its [idempotency](docs/architecture.md#idempotency-of-the-creation-operations) needs a decision.
- **Future validation of the interface:** the browser's own zoom at 200%, screen readers, other browsers, real
  mobile devices, the names that are still divided on some widths, and the limits of verifying an unknown result
  ([details](docs/test-strategy.md#web-interface-validation)).

The functionality deferred from the MVP is in [mvp-scope.md](docs/mvp-scope.md#deferred-functionality).

## Next task

1. Finish Issue #49, with GitHub Actions, the review of its pull request and the merge.
2. Closure of Sprint 2, by the Lead Engineer.
3. Start Sprint 3: duplicate warnings (FR-003), the first high priority of the customer.

Before changing the schema of the development database, make a new
[backup](README.md#update-an-existing-database). The last verified one is from
2026-12-30, before the migration `f03e45b68996`, as reported by the Lead Engineer.
