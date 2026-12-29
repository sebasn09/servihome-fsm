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
| [DEC-011](#dec-011-authentication-and-sessions) | 2026-12-23 | Authentication and sessions | Sebastián (Lead Engineer). Pending customer approval |
| [DEC-012](#dec-012-role-based-authorization) | 2026-12-23 | Role-based authorization | Sebastián (Lead Engineer). Pending customer approval |
| [DEC-013](#dec-013-user-account-management) | 2026-12-29 | User account management | Sebastián (Lead Engineer). Pending customer approval |
| [DEC-014](#dec-014-internal-development-roadmap) | 2026-12-29 | Internal development roadmap | Sebastián (Lead Engineer). Not approved by the customer |
| [DEC-015](#dec-015-locked-transactions-for-account-changes) | 2026-12-29 | Locked transactions for account changes | Sebastián (Lead Engineer) |

### Internal decisions recorded in the requirements

These earlier decisions are internal, and pending customer approval. Their text is in
[requirements.md](requirements.md#internal-engineering-decisions), and the rules from the workshop are in
[business-rules.md](business-rules.md).

| ID | Decision | Applies to |
|---|---|---|
| IED-01 | The three conditions of duplicate detection must be met at the same time | FR-003 |
| IED-02 | Completed and canceled orders are excluded from duplicate detection | FR-003 |
| IED-03 | Customer confirmation is independent of the order status | FR-006, FR-015 |
| IED-04 | A technician loses access to an order that is reassigned to another technician | FR-005, FR-008 |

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
- Authentication storage, defined later in [DEC-011](#dec-011-authentication-and-sessions), photographs,
  notifications and advanced scheduling structures remain TBD or subject to future MVP prioritization.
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

### DEC-011: Authentication and sessions

- **Date:** 2026-12-23
- **Approved by:** Sebastián (Lead Engineer). Pending customer approval

**Context:** anyone who could reach the application could register and consult customers and orders. The
authentication and account recovery mechanisms, and the creation of the first administrator, were undefined
([OQ-29](requirements.md#partially-resolved-questions)). The permission matrix (OQ-06) is still open, so this
decision covers who the user is, not what each role can do.

**Options considered:**

- **Sessions in the database or signed tokens:** a signed token does not need a query, but it cannot be ended
  immediately after signing out, deactivating the account or changing the password.
- **scrypt or Argon2id:** OWASP prefers Argon2id, but it needs a new dependency. scrypt is in the standard
  library of Python, and OWASP accepts it with the parameters below.
- **Separate tables or new columns in `users`:** SQLite would have to create `users` again to add the
  restrictions, which fails when an order refers to a user.

**Decision:**

*Accounts*

- **Access:** only active users with the role stored as `administrator`, checked when they sign in and in
  every request. The other roles cannot sign in until their permissions are approved.
  [DEC-012](#dec-012-role-based-authorization) later added administrative operators.
- **Usernames:** 3 to 50 characters: unaccented letters, digits, `.`, `_` and `-`. They are stored in
  lowercase and are unique, so uppercase letters do not matter. The application and the database enforce it,
  including the rejection of the NUL character.
- **First administrator and recovery:** two local commands, `create-admin` and `reset-password`. There are no
  default accounts. The password is never visible, or accepted as an argument or from a file. If the terminal
  cannot hide it, the command stops.
- **Existing users:** the migration keeps them without credentials, so they cannot sign in.

*Passwords*

- **Length:** 15 to 128 characters, after normalizing them with Unicode NFC. Spaces and any language are
  accepted. There are no composition rules and no periodic changes. Control characters are rejected.
- **Weak passwords:** a new password is rejected if the complete text is in a local list, is the name, the
  username or the name of the product, or is only a repetition or a sequence. The list has 326 entries: those
  of 15 or more characters in a public list of 100,000 common passwords. Its origin and licenses are in
  [NOTICE.md](../app/data/NOTICE.md).
- **Storage:** scrypt with N = 2^17, r = 8 and p = 1, a random 16-byte salt and a 32-byte result. Stored
  hashes with other parameters or lengths are rejected without calculating anything.

*Sessions*

- **Duration:** they end after 30 minutes without requests for data, or 12 hours after signing in. The server
  enforces both. `expires_in` is the shorter remaining time.
- **Token:** random, with 256 bits. The database only stores its SHA-256 hash.
- **Cookie:** `HttpOnly`, `SameSite=Strict` and without a duration. With HTTPS it is also `Secure`, with the
  `__Host-` prefix.
- **End:** signing out ends only that session. Resetting a password ends all the sessions of that user in the
  same transaction. A session cannot start if the account or the password changed while it was being checked.

*Limits and requests*

- **Attempts:** in 15 minutes, 5 for each username and address, and 20 for each address. No account is blocked
  permanently, and other addresses are not affected. Two passwords can be checked at the same time.
- **Maximum capacity:** 10,000 attempts are kept in memory. When it is full, every new attempt is rejected
  with 429, even with the right password, until the oldest one stops counting (15 minutes at most) or a
  successful sign-in frees a place. No attempt is forgotten early, and open sessions are not affected.
- **Same response:** an unknown user, a wrong password, an inactive account and another role get the same
  message, after the same work.
- **Origin:** requests that can change data, including signing in and out, need the exact origin of the
  application.
- **Proxy headers:** requests that include them are rejected, because no proxy is approved.
- **Local mode:** the default. It only accepts connections from the same computer, for `127.0.0.1` or
  `localhost`.
- **HTTPS mode:** needs the public address in `SERVIHOME_PUBLIC_ORIGIN`. An invalid value stops the
  application. The API documentation is disabled.

*Interface*

- Data is requested only after checking the session. It is removed before signing out, and when the session
  ends.
- If signing out fails, every tab stays locked until it is confirmed. The session is never restored
  automatically, not even by a sign-in that was pending in another tab.
- The browser storage never has passwords, tokens or data.

**Consequences:**

- No dependency was added.
- There are two new tables, `user_credentials` and `user_sessions`. An existing database needs the migration
  before anyone can sign in.
- Forgetting a password needs someone with access to the computer and its database.
- Each password check uses 128 MiB of memory and about half a second.
- The limits need a single process, and are lost when it restarts.
- Values in a form that was not sent are lost when the session ends.
- The restrictions of the username use functions of SQLite. Another database needs an equivalent.

The implementation, its limitations and what is needed before a deployment are in
[architecture.md](architecture.md#authentication-and-sessions).

### DEC-012: Role-based authorization

- **Date:** 2026-12-23
- **Approved by:** Sebastián (Lead Engineer), internally. Pending customer approval (OQ-06)

**Context:** [DEC-011](#dec-011-authentication-and-sessions) only identifies the user. Administrative operators
need access, and technicians must not have it until it can be limited to their own orders (BR-025).

**Options considered:**

- **A permission in each endpoint or a central table:** with a declaration in each endpoint, forgetting it
  leaves the endpoint open. With a central table, a missing entry closes it.
- **Permissions in the database or in the code:** nobody can edit permissions from the application, so tables
  would add a migration without a use.

**Decision:**

| Permission | Operations | Administrator | Administrative operator | Field technician |
|---|---|---|---|---|
| `customers.register` | `POST /customers` | Yes | Yes | No |
| `customers.consult` | `GET /customers`, `GET /customers/{customer_id}` | Yes | Yes | No |
| `orders.create` | `POST /orders` | Yes | Yes | No |
| `orders.consult_all` | `GET /orders`, `GET /orders/{order_id}` | Yes | Yes | No |

- **Stored roles:** `administrator`, `administrative_operator` and `field_technician`. Any other value has no
  permissions.
- **Identification:** each operation is identified by its method and the complete path of its route. One that
  is not in the table is rejected for every role, including administrators.
- **Sign-in:** only active administrators and administrative operators. Technicians and unknown roles get the
  same response as a wrong password.
- **Responses:** 401 without a valid session, which includes the roles that cannot sign in. 403 `Not allowed`
  with a valid session without permission, before checking the fields or looking for the record.
- **Current role:** it is read from the database in every request.
- **Role changes during a sign-in:** the session is only saved if the role is still the one that was read
  before checking the password, even if both roles can sign in.
- **Interface:** a 403 is explained in Spanish and does not end the session. After a denied registration, the
  values stay in the form and it can be sent again. The interface does not receive the role, because both
  roles can use everything that it shows.
- **Accounts:** the local command `create-operator` creates operators, and `reset-password` accepts both roles.
  A password reset is not a deactivation: whoever knows the new password can sign in.

**Mandatory for the future account management:** changing the role of an account, or deactivating it, must
delete all its sessions in the same transaction. **This is not implemented**, because the application cannot do
either of them yet.

**Consequences:**

- No migration or dependency was added.
- The two administrative roles have the same access for now, so nobody gets a 403 for a missing permission in
  normal use. The tests create that situation artificially.
- The two administrative roles will differ in account management (BR-027, BR-028).
- A role or state changed directly in the database applies to the next request, but does not delete the
  sessions. If the change is undone, a session that has not expired works again.
- Assignment, account management and the access of technicians have no permissions in the code until their
  operations exist.

**Update of 2026-12-29:** Issue #47 implements account management with its own permissions
([DEC-013](#dec-013-user-account-management)), so the two administrative roles are different now. The mandatory
rule is implemented: a change of role or state deletes the sessions in the same transaction. The interface still
does not receive the role, because its actions depend on the account that is shown.

The implementation is in [architecture.md](architecture.md#authorization).

### DEC-013: User account management

- **Date:** 2026-12-29
- **Approved by:** Sebastián (Lead Engineer), internally. Pending customer approval (OQ-06, OQ-26, OQ-29)

**Context:** accounts can only be created with local commands, and the application cannot deactivate them or
change their role. Technician assignment needs technician accounts. BR-027 to BR-029 left some terms undefined
(BQ-09, BQ-10), and the MVP scope did not name account management (MQ-09).

**Options considered:**

- **Passwords of new administrative accounts:** an administrator could type them, but would know the password of
  another person. A temporary password or a one-time activation code needs a schema change. The local commands
  already exist.
- **Role changes:** allowing any change would keep the old password of an operator who becomes a technician. It
  would work again when technicians can sign in.
- **Credentials after a reactivation:** keeping the old password is simpler, but a leaked one would work again.
  Deleting the credentials frees the username, so another person could take it.
- **Record of account changes:** without one, the first changes could never be traced. The technical log is not
  an audit record, and `order_history` is only for orders.

**Decision:**

- **Scope:** the MVP includes account management, without the notifications in BR-032.
- **Who manages what:** every active administrator manages all accounts. Administrative operators only manage
  technicians, which are the "operational accounts" in BR-028.
- **Visibility:** an operator only sees technicians. Any other account gives 404, as if it did not exist.
- **Own account:** nobody can change their own state or role.
- **Role changes:** only between administrator and administrative operator, and only by an administrator. The
  last active administrator cannot be deactivated or change role.
- **Deactivated technicians:** their orders and history do not change. Notifications and the rejection of new
  assignments (BR-032, BR-033) belong to the assignment increment.
- **Technicians:** they are created without credentials, and cannot sign in.

*Temporary, only for the prototype*

| Solution | Limitations | Future replacement |
|---|---|---|
| New administrators and operators are created only with the local commands | They need access to the computer and its database. Whoever runs the command types the password | A one-time activation code, so that each person chooses their password. It needs a migration |
| Passwords are reset only with the local command | The same. Users cannot change their own password | Changing the own password, and a reset with an activation code |

They must be replaced before any deployment.

*Deactivation and reactivation*

- **Deactivating** deletes the sessions of the account and replaces its password hash with one that matches no
  password. The state, sessions, credentials and audit record change in the same transaction.
- **Reactivating** does the same again. This also covers an account that was deactivated directly in the
  database. The username does not change.
- **A new password is mandatory.** After the reactivation, the person can only sign in when `reset-password`
  sets one. A password that was set while the account was inactive does not work after reactivating it.
- **Repeating the current state** changes nothing. It does not invalidate a valid password, delete sessions or
  add an audit record.
- **Technicians** have no credentials, so only their state changes.

*Audit record*

A new table, `account_events`. It is separate from `order_history`, and does not change the existing tables.

| Column | Nullability | Content |
|---|---|---|
| `id` | Required | Primary key |
| `actor_id` | Optional | Foreign key to `users`: who made the change. Empty for the local commands |
| `account_id` | Required | Foreign key to `users`: the affected account |
| `action` | Required | One of: created, deactivated, reactivated, changed to administrator, changed to administrative operator, or password reset. A check constraint limits the values |
| `created_at` | Required | Date and time in UTC |

- **Same transaction:** a change and its record are saved together, or neither is saved.
- **Append-only:** the application has no way to edit or delete the records. This does not protect them from
  someone with access to the database file.
- **Never recorded:** passwords, password hashes, session IDs or authentication tokens. The table has no column
  for free text or other values.
- **Existing accounts:** no past records are invented for them.
- **Consulting the records:** there is no endpoint or screen in the MVP.

*Limitations of the local commands in the audit record*

- They do not ask who is running them, so `actor_id` is empty. The record shows that a local command made the
  change, but not which person.
- The Windows user is not recorded, because it does not identify a user of the application.
- Changes made directly in the database leave no record.

**Consequences:**

- The implementation needs its own issue.
- The mandatory rule in [DEC-012](#dec-012-role-based-authorization) applies: a deactivation or role change
  deletes the sessions in the same transaction. This decision also applies it to a reactivation.
- The audit record needs one migration, which only adds a table. No dependency is needed.
- Approving the design does not authorize the migration of the development database. It needs a separate
  approval, and a new verified backup just before.
- A reactivated administrator or operator waits until someone with access to the computer resets the password.
- The tests are in [test-strategy.md](test-strategy.md#coverage-of-account-management).

**Web interface, approved internally on 2026-12-29:** the actions depend on the account that is shown, without
sending the role to the interface. Every change of state or role is confirmed in the side panel. The own account
is marked, and has no actions. A 409 has only one message.

### DEC-014: Internal development roadmap

- **Date:** 2026-12-29
- **Approved by:** Sebastián (Lead Engineer), internally. Not approved by the customer

**Context:** the implementation sequence was only a proposal, and the repository did not define the sprints
after Sprint 2 or when a sprint is finished.

**Options considered:** keeping order history in Sprint 2, as in the earlier proposal. Until orders can be
assigned or change status, it would have almost nothing to record.

**Decision:**

- **Sprint 2:** its remaining work is the documentation and account management. It stays in progress until both
  are completed and reviewed, and the Lead Engineer closes it.
- **Sprint 3:** duplicate detection.
- **Sprint 4:** assignment and execution, starting with order history.
- **Sprint 5:** order management and Excel export.
- **After the MVP:** deployment and production readiness.
- **Tracking:** GitHub Projects for daily tasks, and [PROJECT_STATUS.md](../PROJECT_STATUS.md#sprints) for the
  continuity of the project and the closure of each sprint.

**Consequences:**

- Sprints 3 to 5 are only planned. Each part still needs an authorized issue.
- The MVP scope in [DEC-004](#dec-004-preliminary-mvp-scope) does not change.
- Order history must exist before the first assignment or status change. Until then, who creates an order is not
  recorded. The dependencies are in [mvp-scope.md](mvp-scope.md#dependencies-between-increments).

### DEC-015: Locked transactions for account changes

- **Date:** 2026-12-29
- **Approved by:** Sebastián (Lead Engineer)

**Context:** the rules in [DEC-013](#dec-013-user-account-management) depend on data that another request could
change at the same time. With a normal transaction, two administrators who deactivated each other left the
application without any. This was reproduced with a temporary database.

**Options considered:**

- **Normal transaction:** SQLite only locks the database at the first write, after the checks.
- **Conditions inside each `UPDATE`:** they do not need an early lock, but every rule would be repeated in the
  queries, and the reason of a rejection would be unknown.
- **`BEGIN IMMEDIATE`:** simple, and every check is protected. Only one write is possible at a time, which
  SQLite already imposes.
- **Checking only the state and role of the actor:** it does not detect a password reset, or a deactivation
  followed by a reactivation.
- **Response to a busy database:** a general 500, or a 503 for every endpoint. The second one is a wider change,
  because it needs a review of the other endpoints and of the messages of the web interface.

**Decision:**

- Creating technicians, changing the state or role, and `reset-password` lock the database from the start.
- The session of the actor is checked again inside the lock, by the hash of its token. The ID of a session is
  not used, because SQLite can assign it again. If it ended, the response is 401.
- If the database is busy, these operations return 503, or a message in the local command. Every type of
  `SQLITE_BUSY` is converted, and no other error:
  - **After waiting:** another connection keeps the lock for about five seconds. It is the expected case.
  - **Without waiting:** a normal transaction that reads first can fail at once when it tries to write. It
    does not happen here, because the lock is requested before reading. `SQLITE_BUSY_SNAPSHOT` and
    `SQLITE_BUSY_RECOVERY` only exist in the WAL mode, which is not used.
  - In all of them nothing is saved, and the operation can be tried again. `SQLITE_LOCKED` is a different error.
- The role of an inactive administrative account can be changed. It stays inactive, and its credentials do not
  change.

**Consequences:**

- Slow calculations, such as password hashes, must stay outside the lock.
- Customers, orders, sign-in, sign-out and the activity of a session keep their transactions, and return 500
  when the database is busy. It is technical debt, to be solved before any deployment.
- Another database would need a different lock.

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
