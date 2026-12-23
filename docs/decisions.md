# Decisions

Log of approved project and architectural decisions.

## Decision log

| ID | Date | Decision | Approved by |
|---|---|---|---|
| [DEC-001](#dec-001-preliminary-technology-stack) | 2026-12-16 | Preliminary technology stack | Sebastián (Lead Engineer) |
| [DEC-002](#dec-002-modular-monolithic-architecture) | 2026-12-16 | Modular monolithic architecture | Sebastián (Lead Engineer) |
| [DEC-003](#dec-003-preliminary-relational-data-model) | 2026-12-16 | Preliminary relational data model | Sebastián (Lead Engineer) |
| [DEC-004](#dec-004-preliminary-mvp-scope) | 2026-12-18 | Preliminary MVP scope | Sebastián (Lead Engineer). Business scope pending customer approval |
| [DEC-005](#dec-005-development-environment-and-dependencies) | 2026-12-18 | Development environment and dependencies | Sebastián (Lead Engineer) |
| [DEC-006](#dec-006-database-conventions) | 2026-12-19 | Database conventions | Sebastián (Lead Engineer) |
| [DEC-007](#dec-007-api-testing-approach) | 2026-12-19 | API testing approach | Sebastián (Lead Engineer) |
| [DEC-008](#dec-008-service-order-creation) | 2026-12-19 | Service order creation | Sebastián (Lead Engineer). Pending customer approval |
| [DEC-009](#dec-009-end-to-end-testing-approach) | 2026-12-22 | End-to-end testing approach | Sebastián (Lead Engineer) |
| [DEC-010](#dec-010-end-to-end-tests-in-github-actions) | 2026-12-22 | End-to-end tests in GitHub Actions | Sebastián (Lead Engineer) |

### DEC-001: Preliminary technology stack

- **Date:** 2026-12-16
- **Approved by:** Sebastián (Lead Engineer)

**Context:** The project needs a technology stack before the detailed architecture and the
implementation can be defined. The stack must support the preliminary
[requirements](requirements.md), which are still pending customer approval.

**Options considered:**

- **Database:** SQLite needs no separate server, but allows only one write at a time. PostgreSQL
  handles concurrent writes better, but requires a database server.
- **Frontend:** vanilla JavaScript avoids an additional framework. A frontend framework would help to
  structure a larger interface, but adds complexity.
- **Deployment style:** microservices and Kubernetes were ruled out at this stage because of their
  additional complexity.

No alternatives were recorded for the other technologies.

**Decision:** Prefer simplicity and maintainability over unnecessary complexity, and use:

- **Backend:** Python, FastAPI and Pydantic.
- **Frontend:** HTML, CSS and vanilla JavaScript.
- **Data:** SQLite for initial development and demonstration, SQLAlchemy as the ORM, and Alembic for
  migrations.
- **Testing:** Pytest and Playwright.
- **Version control and continuous integration:** Git, GitHub and GitHub Actions.
- **Containerization:** Docker.

Microservices, Kubernetes and a frontend framework are not introduced at this stage.

**Consequences:**

- PostgreSQL remains a candidate for future operational deployment, subject to evaluation. Moving to
  it would require data migration and testing.
- The performance target in [NFR-002](requirements.md#nfr-002-performance) must be verified with
  SQLite, because it allows only one write at a time.
- The browser-based interface still depends on customer approval
  ([OQ-09](requirements.md#pending-definition-or-approval)).
- Exact dependency versions, authentication mechanisms and the detailed architecture remain TBD.
- Docker and continuous integration will be configured in later tasks.

The purpose, justification and limitations of each technology are described in
[architecture.md](architecture.md#technology-stack).

### DEC-002: Modular monolithic architecture

- **Date:** 2026-12-16
- **Approved by:** Sebastián (Lead Engineer)

**Context:** The technology stack in [DEC-001](#dec-001-preliminary-technology-stack) does not define
how the application is organized. A structure is needed before implementation, so that the code stays
modular ([NFR-005](requirements.md#nfr-005-maintainability)) and the business rules are enforced
independently of the user interface.

**Options considered:**

- **Modular monolith:** one application to develop, test and run, with separate responsibilities
  inside it. The separation depends on the team respecting it.
- **Microservices:** services can be deployed separately, but add complexity. They were already
  excluded at this stage in DEC-001.

No other alternatives were recorded.

**Decision:** Use a modular monolithic architecture with these responsibilities:

- **Frontend:** HTML, CSS and vanilla JavaScript, initially served by the same application.
- **API layer:** HTTP endpoints, request validation, and authentication and authorization boundaries.
- **Service layer:** business logic, duplicate detection, order lifecycle and technician assignment.
- **Repository layer:** database access through SQLAlchemy.
- **Database:** SQLite for initial development and demonstration.

The browser must not access the database directly, and business rules must not depend on the frontend.

**Consequences:**

- The whole application is deployed together, so a change in one part requires deploying all of it.
- Business rules can be tested without the frontend.
- The preliminary directory structure should evolve as the implementation progresses.
- Detailed database schemas, endpoint contracts, authentication mechanisms and operational deployment
  infrastructure remain TBD.
- This decision does not determine which business rules are part of the initial MVP.

The components, diagrams and directory structure are described in
[architecture.md](architecture.md#components).

### DEC-003: Preliminary relational data model

- **Date:** 2026-12-16
- **Approved by:** Sebastián (Lead Engineer)

**Context:** The architecture in [DEC-002](#dec-002-modular-monolithic-architecture) left the database
schema undefined. The MVP needs an agreed model of its main information before the physical database
is designed.

**Options considered:** No alternative models were recorded. The main trade-off is that each order
stores its own copy of the customer's contact information. This repeats data, but later changes to the
customer record do not alter historical orders.

**Decision:** Use a relational model with four entities:

- **`customers`:** contact records, which are not application users.
- **`users`:** application users, with their role and whether the account is active.
- **`service_orders`:** orders, each with one customer and an optional technician. Each order
  preserves its contact information and service address. The customer's problem description and the
  technician's `completion_notes` are separate attributes.
- **`order_history`:** append-only audit entries, each with a responsible user.

Customer names and phone numbers are not assumed to be unique. Duplicate detection uses the service
address, service category and active order status, not only customer identity.

**Consequences:**

- Accounts are deactivated rather than removed, so that historical records are preserved.
- Additional tables need approval.
- `completion_notes` can be empty until the order is completed. The service layer must require it before
  the order changes to Completed (FR-013, BR-039).
- Authentication storage, photographs, notifications and advanced scheduling structures remain TBD or
  subject to future MVP prioritization.
- Customer confirmation, signatures and linked follow-up orders are candidate enhancements, pending
  final MVP prioritization. The model does not store them.
- The model is conceptual. The physical database, including exact types, indexes and migrations, will
  be defined later.

The entities, diagram and outstanding questions are described in
[architecture.md](architecture.md#data-model).

### DEC-004: Preliminary MVP scope

- **Date:** 2026-12-18
- **Approved by:** Sebastián (Lead Engineer), internally. The business scope is pending customer
  approval.

**Context:** The documented requirements and business rules go beyond what a first version needs. The
project needs a defined scope and a first increment before implementation starts.

**Options considered:** No alternative scopes were recorded.

**Decision:**

- **Included in the MVP:** customer registration and lookup, service order creation and validation,
  unique identifiers, duplicate warnings, technician assignment, status tracking, basic scheduling
  conflict detection, authentication and role-based authorization, a responsive web interface, basic
  order history, completion notes, basic order modification, cancellation and rescheduling, and Excel
  export.
- **Deferred:** repair photographs, customer signatures and completion confirmation, linked follow-up
  orders, WhatsApp integration, reporting and data analytics, full historical Excel migration, native
  mobile applications and AI integration.
- **Sprint 1:** a first vertical slice with the development environment, the application and database
  foundations, customer registration and lookup, basic service order creation and listing, a minimal
  web interface and automated tests.

**Consequences:**

- Sprint 1 is for local development and demonstration with fictional data. It must not be exposed
  publicly without appropriate authentication and authorization.
- Requirements and rules for deferred functionality stay documented. Business rules exclusively
  associated with it are not enforced in the MVP. Specifically, BR-040 does not require photographs to
  complete an order in the MVP.
- The scope can change if the customer does not approve it. Monthly reports are a medium priority for
  the customer and are deferred.
- Some decisions are needed before Sprint 1 can be completed.

The scope, proposed sequence and blocking decisions are described in [mvp-scope.md](mvp-scope.md).

### DEC-005: Development environment and dependencies

- **Date:** 2026-12-18
- **Approved by:** Sebastián (Lead Engineer)

**Context:** [DEC-001](#dec-001-preliminary-technology-stack) selected the technologies but left their
exact versions as TBD. Sprint 1 needs an environment that can be reproduced.

**Options considered:** No alternatives were recorded. The versions are the ones that `pip` resolved
from PyPI for the approved packages.

**Decision:** Use the existing Python 3.14.10 installation, with a virtual environment in `.venv` inside
the repository. The approved dependencies are:

| Package | Version | Purpose |
|---|---|---|
| FastAPI | 0.168.3 | API framework |
| Uvicorn | 0.58.0 | Server that runs the application |
| Pydantic | 2.14.4 | Data validation |
| SQLAlchemy | 2.1.10 | ORM |
| Alembic | 1.20.1 | Database migrations |
| Pytest | 9.2.0 | Automated tests |
| HTTPX | 0.29.0 | HTTP client for the API tests |

`requirements.txt` pins these versions and those of the packages that they need. Playwright, Docker
and continuous integration are deferred to later tasks. Playwright was added later, in
[DEC-009](#dec-009-end-to-end-testing-approach).

**Consequences:**

- Dependencies are installed only inside `.venv`, which is not tracked by Git.
- The versions were verified on Windows with Python 3.14.10. Other systems have not been verified.
- Adding or updating a dependency needs justification and approval.
- **Follow-up before implementing API tests:** FastAPI's test client works with HTTPX 0.29.0, but shows
  a warning that this use is deprecated and recommends `httpx2`, which is not an approved dependency
  (MQ-12). Resolved in [DEC-007](#dec-007-api-testing-approach).

The setup instructions are in the [README](../README.md#getting-started).

### DEC-006: Database conventions

- **Date:** 2026-12-19
- **Approved by:** Sebastián (Lead Engineer)

**Context:** [DEC-003](#dec-003-preliminary-relational-data-model) is conceptual. The first migration
needed its scope, the time zone of the dates, the unit of the service duration
([MQ-05](mvp-scope.md#resolved-internally)) and some physical details.

**Options considered:** The first migration could create the four entities, or only `customers` and
`service_orders`. No alternatives were recorded for the other conventions.

**Decision:**

- **Scope:** the first migration creates the four entities in DEC-003.
- **Technology:** SQLite, SQLAlchemy and Alembic. Alembic manages the schema.
- **Audit timestamps:** `created_at` and `updated_at` are stored in UTC.
- **Scheduling:** `scheduled_date` and `scheduled_start_time` are interpreted in America/Bogota.
- **Duration:** `estimated_duration` is stored in minutes. It can be empty, but a provided value must be
  greater than zero. The database enforces it with a named check constraint,
  `ck_service_orders_estimated_duration_positive`.
- **History values:** `previous_values` and `new_values` are stored as JSON and can be empty.
- **Values still TBD:** `role`, `service_category`, `priority`, `status` and `action` are stored as text,
  and the database does not restrict their values.
- **Text fields:** the database does not restrict empty text or text length.
- **Account state:** `is_active` is required and has no default value.
- **Indexes:** none, besides those of the primary keys and the unique `order_number`.
- **Foreign keys:** enforcement is enabled on every SQLite connection.
- **Files:** databases stay inside the repository folder and are excluded from Git.
- **Tests:** automated tests use isolated databases, never the development one.

**Consequences:**

- SQLite does not store the time zone. The application converts audit timestamps to UTC, and rejects
  those without a time zone.
- Scheduling values are stored as local values, without conversion. Comparing them with the current time
  requires a conversion in the application.
- Programs that open the database directly do not enforce foreign keys unless they enable them.
- The database accepts any text in those fields. The application validates the categories, priorities and
  mandatory fields when an order is created ([DEC-008](#dec-008-service-order-creation)).
- The content of `previous_values` and `new_values` remains TBD.
- Adding a restriction or an index later requires a new migration.

The implementation is described in [architecture.md](architecture.md#physical-implementation).

### DEC-007: API testing approach

- **Date:** 2026-12-19
- **Approved by:** Sebastián (Lead Engineer)

**Context:** FastAPI's test client shows a warning that using it with HTTPX is deprecated. The approach
had to be decided before adding more API tests ([MQ-12](mvp-scope.md#resolved-internally)).

**Options considered:**

- **HTTPX `AsyncClient` with `ASGITransport`:** uses the installed packages and does not need the
  deprecated test client. The tests must be asynchronous.
- **`httpx2` with the test client:** recommended by the warning, but adds a dependency.

**Decision:** Keep the installed HTTPX version, and call the application with `AsyncClient` and
`ASGITransport`. The tests run with AnyIO, which is already installed, and its asyncio backend.

**Consequences:**

- The deprecation warning no longer appears, and no dependency was added.
- The health check tests keep their identifiers and checks.
- This approach does not test everything. Its limitations are described in
  [test-strategy.md](test-strategy.md#api-testing-approach).

### DEC-008: Service order creation

- **Date:** 2026-12-19
- **Approved by:** Sebastián (Lead Engineer), internally for the initial MVP increment. Pending customer
  approval.

**Context:** Creating orders needed an identifier format, the valid values, the validation of each field
and the initial address normalization ([MQ-02, MQ-03 and MQ-04](mvp-scope.md#resolved-internally)).

**Options considered:** For the identifier, calculating the highest number plus one without protection
was ruled out, because two orders created at the same time could receive the same one. No alternatives
were recorded for the other decisions.

**Decision:**

- **Identifier:** `SRV-00001`, with a minimum of five digits. The backend generates it, and it is unique
  even when orders are created at the same time. The numbers can have gaps. Incomplete or provisional
  orders are never exposed.
- **Service categories:** `plumbing`, `electrical`, `appliance_repair`, `general_maintenance` and `other`.
- **Priorities:** `low`, `normal`, `high` and `urgent`.
- **Mandatory fields:** `customer_id` (an existing customer), `municipality`, `original_address`,
  `service_category`, `description` and `priority`. Blank text is rejected.
- **Optional fields:** `address_complement` and `additional_notes`. Blank text is stored as null.
- **Fields controlled by the backend:** the order number, status, timestamps and the copy of the
  customer's name, phone and email. The customer record is not modified.
- **Strict contract:** a creation request with any other field, including those controlled by the backend,
  is rejected and nothing is saved. This applies only to service order creation.
- **Initial state:** Pending, without technician, scheduling or completion information.
- **Address normalization:** Calle and Cll become `Cll`, and Carrera and Cr become `Cr`, regardless of
  case, but only when they are the first complete word of the address. The same words in any other
  position, and other street types, do not change. Surrounding and repeated spaces are removed. The
  original address is preserved exactly, and the municipality and address complement are kept separately.

**Consequences:**

- Orders can be created before duplicate detection exists, so repeated orders are not detected yet.
- Other street types, and those after the first word, are not normalized, so some equivalent addresses
  will not match (OQ-10).
- If the customer requests other values or another format, existing orders may need to be updated.

The implementation is described in [architecture.md](architecture.md#implemented-endpoints).

### DEC-009: End-to-end testing approach

- **Date:** 2026-12-22
- **Approved by:** Sebastián (Lead Engineer)

**Context:** DEC-001 selected Playwright, but its versions and use were not defined. The behavior of the web
interface was only checked manually.

**Options considered:**

- **Dependencies in `requirements.txt`:** a single file, but the existing CI workflow would also install
  them.
- **Separate `requirements-e2e.txt`:** two files, but the existing environment and CI do not change.

**Decision:**

- **Versions:** `playwright` 1.66.1 and `pytest-playwright` 0.10.0, with `greenlet` 3.5.6,
  `python-slugify` 9.2.1 and `text-unidecode` 1.3, pinned in `requirements-e2e.txt`. No existing version
  changes.
- **Location:** `e2e/`, with its own Pytest configuration. `python -m pytest` only runs `tests/`.
- **Browser:** Chromium, installed in `.venv/ms-playwright`. Others can be added later.
- **Isolation:** each test has a real Uvicorn server, a migrated SQLite database and a browser context of
  its own. The process can only open databases in the temporary folder of the tests.
- **Failures:** a screenshot and a trace are kept only for the tests that fail.

**Consequences:**

- The versions were verified on Windows with Python 3.14.10, although `pytest-playwright` does not declare
  support for it yet.
- The two groups of tests cannot run in the same command, because Playwright keeps an event loop running
  that conflicts with the asynchronous tests.
- GitHub Actions did not run the end-to-end tests at first. They were added later, in
  [DEC-010](#dec-010-end-to-end-tests-in-github-actions).

The tests are described in [test-strategy.md](test-strategy.md#web-interface-validation).

### DEC-010: End-to-end tests in GitHub Actions

- **Date:** 2026-12-22
- **Approved by:** Sebastián (Lead Engineer)

**Context:** the end-to-end tests ([DEC-009](#dec-009-end-to-end-testing-approach)) only ran on the
developer's computer, so a pull request could break the web interface without a failed check.

**Decision:**

- **Job:** `End-to-end tests`, in the existing workflow and independent from `Python tests`, which does not
  change. Both run at the same time, for the same events and with read-only permissions.
- **Environment:** a new `.venv` on `windows-latest` with Python 3.14.10, because the tests look for the
  browser in it.
- **Browser:** only the Chromium build without a visible window, which is the one that these tests use by
  default. It avoids downloading the complete browser.
- **Failures:** the screenshots and traces are uploaded as an artifact for seven days, with the official
  `actions/upload-artifact`. Nothing else is uploaded.
- **Time limits:** 5 minutes for the tests and 15 for the job. If the tests exceed theirs, the step fails and
  the upload can still be attempted.

**Consequences:**

- The artifacts are not guaranteed. They can be missing or incomplete if the tests exceed their limit, and
  are not uploaded if the run is canceled or the job exceeds its limit.
- The repository is public, so anyone with a GitHub account can download the artifacts. The tests must only
  use fictional data.
- Dependencies and the browser are downloaded in every run, because there is no cache.
- A failed job does not block a merge by itself. Requiring it needs a change in the repository settings,
  which is TBD.

The workflow is described in [test-strategy.md](test-strategy.md#continuous-integration).

## Entry template

```markdown
### <ID>: <Title>

- **Date:** YYYY-MM-DD
- **Approved by:** <name>

**Context:** why a decision was needed.

**Options considered:** the alternatives and their trade-offs.

**Decision:** what was chosen and why.

**Consequences:** what follows from it.
```
