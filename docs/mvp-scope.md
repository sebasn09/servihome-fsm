# MVP Scope and Implementation Priorities

**Status:** Preliminary scope approved internally by the Lead Engineer
([DEC-004](decisions.md#dec-004-preliminary-mvp-scope)). The business scope is pending customer
approval.

This document defines what the MVP includes, what is deferred and what Sprint 1 delivers. It does not
change any requirement or business rule: those are kept in [requirements.md](requirements.md) and
[business-rules.md](business-rules.md).

| Term | Meaning |
|---|---|
| **MVP** | All the functionality in [Included in the MVP](#included-in-the-mvp). It needs several increments |
| **Sprint 1** | The first increment: a small part of the MVP that works from the interface to the database. It is not the MVP |

## Included in the MVP

| Functionality | Requirements | Business rules | Sprint 1 |
|---|---|---|---|
| Customer registration and lookup | FR-018 | None specific | Yes |
| Service order creation and validation | FR-001, FR-002 | BR-001, BR-002 | Basic |
| Unique service order identifiers | FR-004 | BR-004 | Yes |
| Potential duplicate detection and warnings | FR-003 | BR-005 to BR-009 | No |
| Technician assignment | FR-005 | BR-003, BR-011, BR-017, BR-019, BR-022, BR-025, BR-033 | No |
| Service status tracking | FR-006 | BR-010 to BR-014 | No. New orders are Pending |
| Basic scheduling conflict detection | FR-010 | BR-018 to BR-023 | No |
| Authentication and role-based authorization | FR-011, FR-016 | BR-024 to BR-031, BR-033 | No. Authentication, permissions for the two administrative roles and account management were added [afterwards](#progress-after-sprint-1) |
| Responsive web interface for administrators and technicians | FR-007, FR-008 | BR-025, BR-026 | Minimal |
| Basic order history and audit tracking | FR-012 | BR-014, BR-045 to BR-049 | No |
| Work completion notes | FR-013 | BR-039 | No |
| Basic order modification, cancellation and rescheduling | FR-017 | BR-015, BR-016, BR-018, BR-023, BR-034 to BR-038 | No |
| Excel export | FR-009 | None specific | No |

The non-functional requirements NFR-001 to NFR-006 apply to the MVP. What "basic" means for
scheduling conflicts, history and order modification is not defined yet (MQ-11).

## Deferred functionality

| Functionality | References | Customer position |
|---|---|---|
| Repair photographs | FR-014, BR-040 | Internal proposal, not requested by the customer |
| Customer signatures and completion confirmation | FR-015, BR-041 to BR-043 | Internal proposal, not requested by the customer |
| Linked follow-up orders | BR-044 | Internal proposal, not requested by the customer |
| WhatsApp integration | [Confirmed exclusion](project-overview.md#customer-confirmed-exclusions) | Agreed to postpone it to a second phase |
| Reporting and data analytics | [Customer priorities](project-overview.md#customer-priorities) | Monthly reports are a **medium priority** for the customer. Deferral not confirmed |
| Full historical Excel migration | [Preliminary exclusion](project-overview.md#preliminary-exclusions) | Low priority for the customer. Deferral not confirmed |
| Native mobile applications | [Preliminary exclusion](project-overview.md#preliminary-exclusions) | Not confirmed |
| AI integration | [Preliminary exclusion](project-overview.md#preliminary-exclusions) | Not confirmed |

Deferred requirements and rules stay documented with their identifiers. Business rules that are
exclusively associated with deferred functionality are not enforced in the MVP. Specifically, BR-040
does not require photographs to complete an order in the MVP (MQ-08).

## Sprint 1: MVP foundation

**Objective:** deliver a first working vertical slice of the application.

| # | Deliverable | References | Depends on |
|---|---|---|---|
| 1 | Configure the development environment | [DEC-001](decisions.md#dec-001-preliminary-technology-stack), [DEC-005](decisions.md#dec-005-development-environment-and-dependencies) | None |
| 2 | Initialize the FastAPI application | [DEC-002](decisions.md#dec-002-modular-monolithic-architecture) | 1 |
| 3 | Implement the database foundation with SQLAlchemy, SQLite and Alembic | [DEC-003](decisions.md#dec-003-preliminary-relational-data-model), [DEC-006](decisions.md#dec-006-database-conventions), NFR-004 | 2 |
| 4 | Implement customer registration and lookup | FR-018, [data model](architecture.md#customers) | 3 |
| 5 | Implement basic service order creation and listing | FR-001, FR-002, FR-004, FR-007, BR-001, BR-002, BR-004, BR-005, [DEC-008](decisions.md#dec-008-service-order-creation) | 4 |
| 6 | Provide a minimal web interface | FR-007, NFR-003, [architecture](architecture.md#web-interface) | 4, 5 |
| 7 | Implement automated Python tests for the delivered functionality | NFR-005, [test strategy](test-strategy.md) | Written alongside 3 to 6 |

### Boundaries

- Sprint 1 is for local development and demonstration, using fictional data only (NFR-006).
- It must not be exposed publicly without appropriate authentication and authorization.

### Known limitations

Sprint 1 only covers part of some requirements, so they cannot be reported as complete:

- **No access control:** Sprint 1 did not include authentication or authorization. Both were added
  [afterwards](#progress-after-sprint-1) for the administrative roles.
- **Local prototype:** the web interface of Sprint 1 only covered customers and basic service orders. It is
  still not ready for production. Its remaining limitations are in
  [architecture.md](architecture.md#web-interface).
- **No duplicate warnings:** orders can be created without the checks in FR-003.
- **No order history:** each history entry needs a responsible user (BR-045). Users can be identified now, but
  the history is not implemented.
- **Partial listing:** orders have no technician or status changes, so FR-007 is only partly covered.

### Progress after Sprint 1

Sprint 2 was closed on 2026-12-30 ([closure](../PROJECT_STATUS.md#sprint-2-closure)). Issues #36 and #38 add
the end-to-end tests of the web interface, and run them in GitHub Actions
([DEC-009](decisions.md#dec-009-end-to-end-testing-approach),
[DEC-010](decisions.md#dec-010-end-to-end-tests-in-github-actions)).

Issue #41 adds the first part of increment 2: authentication for administrators, with sessions, a sign-in form
and local commands to create an administrator and reset a password
([DEC-011](decisions.md#dec-011-authentication-and-sessions)). Issue #43 adds the permissions of the current
operations and the access of administrative operators
([DEC-012](decisions.md#dec-012-role-based-authorization)). They do not include the access of technicians,
account management or order history. Order history is now part of increment 4.

The rules of account management are approved internally in
[DEC-013](decisions.md#dec-013-user-account-management). Issue #47 implements them, in the API and in the web
interface. Issue #49 corrects the order of the audit timestamps.

FR-011 and FR-016 are still partial: technicians cannot sign in, and the rules are pending customer approval.

## Implementation sequence

The Lead Engineer approved this sequence internally on 2026-12-29
([DEC-014](decisions.md#dec-014-internal-development-roadmap)). It is not approved by the customer, and each
part still needs an authorized issue. The state of each sprint is in
[PROJECT_STATUS.md](../PROJECT_STATUS.md#sprints).

Each increment includes its automated tests and the interface that it needs.

| Increment | Sprint | Content | Reason for the order | Needs a decision on |
|---|---|---|---|---|
| **1. MVP foundation** | 1 | First working part | Base for everything else | None |
| **2. Access and accounts** | 2 | Authentication, roles and accounts | Later operations need an identified user and permissions | None. The rules are in [DEC-013](decisions.md#dec-013-user-account-management) |
| **3. Duplicate detection** | 3 | Address matching, warnings and operator decisions | High customer priority, and only depends on order creation | OQ-02, OQ-10, BQ-02, BQ-07, MQ-10 |
| **4. Assignment and execution** | 4 | Order history first. Then technician assignment, scheduling conflicts, status tracking, technician interface and completion notes | Needs technician accounts and permissions. These are the first changes that need a history entry | OQ-09, OQ-13, OQ-14, OQ-15, OQ-29, BQ-03, BQ-04, BQ-07, BQ-11, BQ-12, MQ-10, MQ-11 |
| **5. Order management** | 5 | Modification, cancellation and rescheduling | Reuses the duplicate, scheduling, status and history rules | OQ-30, BQ-06, MQ-11 |
| **6. Excel export** | 5 | Export of service order records | Exports the complete order information | OQ-16 |

The customer can evaluate a prototype with Laura and two technicians. The earliest increment that
covers both roles is increment 4.

### Dependencies between increments

Order history was in increment 2, and is now the first part of increment 4:

| Functionality | Needs order history | Result |
|---|---|---|
| Account management (increment 2) | No. It has its own record, `account_events` | No effect |
| Duplicate detection (increment 3) | No rule requires it. BR-008 does not ask to record the operator's decision | No effect, with the limitation below |
| Assignment and statuses (increment 4) | Yes, for the relevant modifications (BR-045) and exceptional transitions (BR-014). Both must be saved together (NFR-004) | The history is implemented before them |
| Order management (increment 5) | Yes (AC-017-4) | Already available |

- **Limitation:** orders do not store who created them. Until the history exists, this is not known, and
  neither is who continued after a duplicate warning. It cannot be recovered later. Whether these actions must
  be recorded is open (BQ-07). **The decision is required before increment 3.**
- **Database:** the `order_history` table already exists. Its valid actions and the content of its values are
  TBD.
- **Technicians in increment 4:** they have no credentials (DEC-013), and need an approved way to sign in
  (OQ-29). Using phones needs HTTPS and hosting. Without them, the prototype can only be shown on the computer
  that runs it.

## Blocking decisions

These decisions are not resolved here. `OQ` and `BQ` questions are defined in
[requirements.md](requirements.md#open-questions) and
[business-rules.md](business-rules.md#open-questions).

### Needed for Sprint 1

None. The decisions for Sprint 1 are [resolved internally](#resolved-internally).

### Needed for later increments

| ID | Decision needed | Related |
|---|---|---|
| MQ-10 | Define what happens when simultaneous operations conflict | [Architecture](architecture.md#data-consistency-and-error-handling) |
| MQ-11 | Define what "basic" includes for scheduling conflicts, history and order modification | FR-010, FR-012, FR-017 |
| MQ-13 | Define the maximum length of the text fields. Only usernames and passwords have limits now. When it is needed is TBD. The proposal is before any deployment | FR-001, FR-002, FR-018 |

### Resolved internally

| ID | Decision | State | Related |
|---|---|---|---|
| MQ-01 | Customers can be registered, listed, searched by part of the name or phone, and retrieved by ID. The name and phone are mandatory, and the email is optional. Names and phones are not unique, and customers are never merged automatically. For the initial increment, the search does not consider accents (OQ-34), an empty search lists every customer, the list follows the order of registration, and an empty email is stored as null | Resolved internally by the Lead Engineer, pending customer approval | FR-018 |
| MQ-02 | Order numbers use the format `SRV-00001`, with a minimum of five digits. The backend generates them, and they are unique but can have gaps | Resolved internally by the Lead Engineer, pending customer approval | OQ-03, DEC-008 |
| MQ-03 | Five service categories, four priorities, and the fields and validation of the creation request are defined in DEC-008. Requests with other fields are rejected | Resolved internally by the Lead Engineer, pending customer approval | OQ-01, OQ-11, DEC-008 |
| MQ-04 | The initial increment normalizes repeated spaces, and Calle, Cll, Carrera and Cr only as the first word of the address. The original address is preserved | Resolved internally by the Lead Engineer, pending customer approval | OQ-10, BR-005, DEC-008 |
| MQ-05 | The first migration creates all four entities. Audit timestamps are stored in UTC, scheduling dates and times are interpreted in America/Bogota, and the estimated duration is stored in minutes | Resolved internally by the Lead Engineer | DEC-003, DEC-006 |
| MQ-06 | Use Python 3.14.10 and the dependency versions pinned in `requirements.txt` | Resolved internally by the Lead Engineer | DEC-001, DEC-005 |
| MQ-07 | Application development is authorized incrementally. Each part needs an assigned and approved issue | Resolved internally by the Lead Engineer | [CLAUDE.md](../CLAUDE.md#implementation-authorization) |
| MQ-08 | BR-040 is not enforced in the MVP, so an order can be completed without a photograph | Resolved internally by the Lead Engineer, pending customer approval | BR-040, FR-014, AC-014-3 |
| MQ-09 | The MVP includes account management, without the notifications in BR-032. Implemented in Issue #47 | Resolved internally by the Lead Engineer, pending customer approval | FR-016, BQ-11, DEC-013 |
| MQ-12 | Keep the installed HTTPX version, and use its `AsyncClient` with `ASGITransport` for the API tests | Resolved internally by the Lead Engineer | DEC-005, DEC-007 |

### Needed from the customer

- Approval of the MVP business scope (OQ-26).
- Agreement to defer monthly reports, which are a medium priority for them.
- Agreement to the other unconfirmed deferrals: full historical migration, native mobile applications
  and AI integration.
- Approval of the mobile-responsive web interface (OQ-09).
- Approval to remove Rescheduled as a status (BQ-12).
