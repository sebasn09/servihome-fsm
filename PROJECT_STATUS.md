# Project Status

**Last updated:** 2026-12-30

Short summary to resume the work. The details are in the linked documents, which prevail if something differs.
Decisions marked as internal were taken by the team. The customer has not approved them.

## Current stage

Sprint 2 is closed since 2026-12-30 ([closure](#sprint-2-closure)). It delivered increment 2 of the
[implementation sequence](docs/mvp-scope.md#implementation-sequence), access and accounts, for the
administrative roles. Sprint 3 has not started: it has no issues, and its implementation is not authorized.

Issue #53, outside the sprints, was closed on 2026-12-30 with the pull request #54: a new presentation of the
project in the README, with images of the real application and the attribution to Sebastián Patiño (@sebasn09).

## Sprints

Sprints 2 to 5 are an internal roadmap, approved by the Lead Engineer on 2026-12-29
([DEC-014](docs/decisions.md#dec-014-internal-development-roadmap)). The customer has not approved it. "Planned"
means that the sprint has no issues yet, and its implementation is not authorized.

| Sprint | Objective | Status | Issues | Closing date | Completion criteria |
|---|---|---|---|---|---|
| **0: Project Foundation** | Requirements, rules, design and MVP scope | Work finished | #1 to #6, #8 to #11, #20 | Not recorded. Last issue closed on 2026-12-19 | Not recorded |
| **1: MVP Foundation** | First working part: customers, orders, web interface and Python tests | Work finished | #22, #24, #26, #28, #30, #32, #34 | Not recorded. Last issue closed on 2026-12-20 | Not recorded as such. Its content is in [mvp-scope.md](docs/mvp-scope.md#sprint-1-mvp-foundation) |
| **2: Security & Quality** | Browser tests, secure access, permissions and accounts | **Closed** | #36, #38, #41, #43, #45 (documentation), #47 and #49 (defect) | 2026-12-30, approved by the Lead Engineer | Met: the documentation and account management (DEC-013) are completed, reviewed and merged, and the Lead Engineer approved the closure |
| **3: Duplicate Detection** | Warn about possible duplicate orders | Planned | None yet | – | FR-003 is completed and reviewed, and shown to Carlos and Laura |
| **4: Assignment and Execution** | Order history, technicians, scheduling conflicts, statuses and completion notes | Planned | None yet | – | An order can go from Pending to Completed with its history, and it is shown to Laura and two technicians |
| **5: Order Management and Export** | Edit, cancel and reschedule orders, and export to Excel | Planned | None yet | – | All the functions of the MVP are completed and reviewed, and ready for the customer's acceptance |

The dates come from GitHub, in UTC.

**Evidence of the assignments:**

- **Verified on the board by the Lead Engineer on 2026-12-30:** #36, #38, #41, #43, #45, #47 and #49 are in
  Sprint 2, and all seven are in Done, with nothing in Todo or In Progress. Earlier documents placed #36 and #38
  in Sprint 1. This was corrected.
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

## Sprint 2 closure

The Lead Engineer approved the closure of Sprint 2, Security & Quality, on 2026-12-30. This is an internal
decision, not an approval of the customer.

**Delivered:** browser tests, sign-in and sessions, permissions for administrators and administrative
operators, and account management with audit records. No other issue or
pull request was open at the closure.

| Issue | Content | Pull request | Merged (UTC) |
|---|---|---|---|
| #36 | End-to-end tests | #37 | 2026-12-23 |
| #38 | End-to-end tests in GitHub Actions | #39 | 2026-12-23 |
| #41 | Authentication and sessions | #42 | 2026-12-23 |
| #43 | Permissions, and access for administrative operators | #44 | 2026-12-23 |
| #45 | Project status, roadmap and account management decisions | #46 | 2026-12-29 |
| #47 | Account management | #48 | 2026-12-29 |
| #49 | Defect: a new record could have an `updated_at` earlier than its `created_at` | #50 | 2026-12-30 |

**Automated evidence:** 715 Python tests and 137 end-to-end tests passed in GitHub Actions, in the pull request
#50 and then in `main` ([results](#latest-verified-tests)). The 21 acceptance criteria of Issue #47 were checked
internally.

**Manual checks, reported by the Lead Engineer.** The team did not verify them in another way:

- **Accounts, 2026-12-29:** the accounts of Carlos and Laura were created with the local commands, and could
  sign in. The "Usuarios" section was reviewed visually.
- **Migration of the development database, 2026-12-30:** a new backup passed its integrity and foreign key
  checks. The revision `f03e45b68996` was applied, and `alembic check` reported no differences. All the previous
  business records were compared with the backup, and were preserved.
- **Account management in that database, 2026-12-30:** authentication, account creation, the visibility of each
  role and the audit records worked.
- **Retest of Issue #49 after its merge, 2026-12-30:** an operator created a technician. Both timestamps were
  the same in the API and in SQLite, the audit record had the correct responsible user, and the historical
  records did not change. The visibility of administrators and operators was also correct.

**Not included:**

- FR-011 and FR-016 are still partial. Technicians cannot sign in, and the customer has not approved the
  permission matrix (OQ-06) or the authentication (OQ-29).
- Deployment. The application is still a local prototype.
- The [technical debt](#technical-debt-and-limitations) and the
  [pending decisions](#pending-decisions-and-blockers).

### Retrospective of Sprint 2

It includes the feedback of the Lead Engineer, and was approved on 2026-12-30.

**Achievements:**

- Access is controlled in the API, and not only in the interface. Every account change is saved with its audit
  record, or not at all.
- The tests grew from 212 Python tests to 715, and from none to 137 in the browser.

**What went well, according to the Lead Engineer:**

- Analysis and planning before the implementation.
- Collaborative technical reviews.
- Extensive automated testing.
- Practical learning through real scenarios.

**Challenges:**

- Reported by the Lead Engineer: understanding unfamiliar database terms and migration concepts, identifying
  subtle defects such as Issue #49, and keeping the continuity of the project after several days of inactivity.
- Simultaneous account changes needed locked transactions, and tests that control when the operations meet.
- The interface needed several reviews for small screens, long names and unknown results.
- Some documents were outdated after a merge, and a report said that GitHub Actions had not run when it had.

**Lessons learned:**

- Manual testing found a defect that the automated tests did not (#49), because no test controlled the clock of
  these fields or compared both timestamps.
- An independent review found a wrong conclusion about inserting several rows.
- Some new tests did not detect the error that they were written for, until it was introduced on purpose.

**Agreed improvements for the next sprints:**

1. Keep the current workflow of review and approval.
2. Explain unfamiliar technical concepts before asking for an engineering decision.
3. Include exploratory testing in each increment.
4. Finish each session with a short handoff: completed work, lessons learned, pending decisions, blockers and
   the next actionable step.
5. Resolve the decisions that block a sprint before writing code.
6. Write the test first in each correction, and check that it detects the error.
7. Control the time in the tests that depend on it.
8. Check GitHub before reporting its state, and search for outdated statements before each closure.
9. Include `Closes #N` in each pull request, and assign the sprint on the board to each new issue.
10. Show the prototype to Carlos and Laura early, to confirm the duplicate rules (OQ-02).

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
| Correction of the order of the audit timestamps | #49 | #50 |

Issue #45 only changed documentation. There are no releases. The tag `sprint-2` marks the closure of Sprint 2,
in the commit `b5c9fbe`, where the pull request #52 was merged.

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
| GitHub Actions, `main`, run 52845482189 | 2026-12-30 | `05bd9cb` | 715 Python tests and 137 end-to-end tests passed |
| GitHub Actions, `main`, run 52830123837 | 2026-12-30 | `6028430` | 715 Python tests and 137 end-to-end tests passed |
| GitHub Actions, pull request #50, run 52828551244 | 2026-12-30 | `2b65de0` | 715 Python tests and 137 end-to-end tests passed |
| Local, with warnings as errors | 2026-12-30 | Issue #49 | 715 Python tests and 137 end-to-end tests passed |

**Known open defect, pending its own bug issue:** in "Órdenes de servicio", the list does not fit well next to
the panel of an open order. It was found on 2026-12-30, while preparing the images of Issue #53, which does not
correct it. It was measured in Chromium with fictional data, so the limits can change with other texts or fonts:

| Width of the window | Behavior with the panel open |
|---|---|
| 1201 to 1341 pixels | The list needs horizontal scrolling to show the "Estado" column completely, and words are divided, such as "Electricida-d" |
| 1342 to 1411 pixels | The list fits, but some long words are still divided |
| 1200 pixels or less, and 1412 or more | Neither problem was found in the measured widths |

With the panel closed, the list is correct at 1280 pixels. No data is lost. In "Clientes", with the panel open,
some words are also divided between 1201 and 1223 pixels.

The manual checks are in the [closure of Sprint 2](#sprint-2-closure). What was
not tested is in [test-strategy.md](docs/test-strategy.md#web-interface-validation).

## Pending decisions and blockers

| Topic | Blocks | Who decides |
|---|---|---|
| Relevant modifications and access to the history (OQ-15, BQ-07) | Order history | Lead Engineer |
| **Whether to record who creates an order, and who continues after a duplicate warning (BQ-07).** It is not stored now, and cannot be recovered later. It probably needs a migration | **Required before Sprint 3** | Lead Engineer |
| Address rules and missing complements (OQ-10, BQ-02), and simultaneous operations (MQ-10) | Duplicate warnings | Lead Engineer |
| Maximum length of the text fields (MQ-13) | No sprint. Proposed before any deployment | Lead Engineer |
| MVP scope, permissions, authentication, duplicate rules and statuses (OQ-26, OQ-06, OQ-29, OQ-02, BQ-12) | Final acceptance | Customer |
| Hosting and HTTPS | Use from phones, and any deployment | Lead Engineer |

The technicians' access also needs decisions before Sprint 4
([dependencies](docs/mvp-scope.md#dependencies-between-increments)). The complete lists are in
[mvp-scope.md](docs/mvp-scope.md#blocking-decisions), [requirements.md](docs/requirements.md#open-questions)
and [business-rules.md](docs/business-rules.md#open-questions).

## Technical debt and limitations

They were accepted when Sprint 2 was closed, and none is resolved by the closure:

- **Busy database:** only the account changes return 503. Customers, orders, sign-in, sign-out and the activity
  of a session return 500, without saving anything
  ([DEC-015](docs/decisions.md#dec-015-locked-transactions-for-account-changes)).
- **Text without a maximum length:** names, phones, emails, addresses, descriptions and notes accept any length,
  in the API and in the database. Only usernames and passwords have limits (MQ-13).
- **Creation without duplicates:** the server does not recognize a repeated registration after a lost response.
  Its [idempotency](docs/architecture.md#idempotency-of-the-creation-operations) needs a decision.
- **Loss of access during a request:** the registration of customers and orders does not check the session again
  before saving.
- **Temporary local commands:** creating administrators and operators and resetting passwords need access to the
  computer ([DEC-013](docs/decisions.md#dec-013-user-account-management)).
- **Validation of the interface:** not tested with the browser's own zoom at 200%, screen readers, other
  browsers or real mobile devices. Some names are still divided on some widths, and verifying an unknown
  result has limits ([details](docs/test-strategy.md#web-interface-validation)).

The complete lists are in the [security limitations](docs/architecture.md#security-limitations) and the [web
interface](docs/architecture.md#web-interface).

## Future work after the MVP

Deployment and production readiness come after the implementation of the MVP. They are not part of Sprints 2 to
5, and continuous deployment is not authorized. They include:

- The [deployment prerequisites](docs/architecture.md#deployment-prerequisites), such as hosting, HTTPS and a
  database for operational use.
- The [technical debt](#technical-debt-and-limitations) that is not resolved before.

The functionality deferred from the MVP is in [mvp-scope.md](docs/mvp-scope.md#deferred-functionality).

## Next task

1. Create the bug issue of the [known layout defect](#latest-verified-tests).
2. Resolve the decisions that block Sprint 3: OQ-10, BQ-02, BQ-07 and MQ-10. OQ-02 needs the customer.
3. Prepare the plan and the issue of Sprint 3, duplicate warnings (FR-003), the first high priority of the
   customer. Its implementation needs a separate authorization.

Before changing the schema of the development database, make a new
[backup](README.md#update-an-existing-database). The last verified one is from
2026-12-30, before the migration `f03e45b68996`, as reported by the Lead Engineer.
