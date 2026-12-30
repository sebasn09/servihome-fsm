# CLAUDE.md

Project context and development guidelines for Claude.

## Project

- **Name:** ServiHome Field Service Management System
- **Project ID:** PRJ-001
- **Repository:** `servihome-fsm`
- **Nature:** simulated customer engagement; the product itself is meant to be real and
  functional, for learning and portfolio purposes.
- **Current phase:** Sprint 2. In Sprint 1, the development environment (Issue #22), the FastAPI application
  with a health check (Issue #24), the database foundation (Issue #28), customer registration and lookup
  (Issue #30), basic service order creation and lookup (Issue #32), and the initial administrative web
  interface (Issue #34) were authorized. In Sprint 2, the end-to-end tests (Issue #36), running them in GitHub
  Actions (Issue #38), authentication for administrators (Issue #41), and role-based authorization with access
  for administrative operators (Issue #43), account management (Issue #47), in stages, and the order of the
  audit timestamps (Issue #49) are authorized. See [Implementation
  authorization](#implementation-authorization).

## Team

- **Sebastián, Lead Engineer:** requirements, technical decisions, implementation, validation.
- **ChatGPT, Solutions Architect:** architecture, research, technical guidance.
- **Claude, Software Developer (you):** implementation, refactoring, documentation.

## Project status

- Read `PROJECT_STATUS.md` at the beginning of every development session, and compare it with `git status`, the
  latest commit and the open issues. If something differs, report it.
- Update it in the same change when any of its content changes, such as a feature, a decision, a blocker, the
  verified test results or the next task. Also update its date.
- Keep it short, and link to the documents instead of repeating them. Never record a result that was not
  verified, or an internal decision as a customer approval.
- It records the continuity of the project and the closure of each sprint. GitHub Projects is for the daily
  tracking of tasks. Only the Lead Engineer closes a sprint.

## Sources of truth

Read the relevant document before working on a task:

- `PROJECT_STATUS.md`: current stage, sprints, pending decisions and next task
- `docs/project-overview.md`: context, goals, scope
- `docs/requirements.md`: what the system must do
- `docs/business-rules.md`: rules the system must enforce
- `docs/architecture.md`: approved design and stack
- `docs/decisions.md`: approved decisions and their rationale
- `docs/test-strategy.md`: testing approach
- `docs/mvp-scope.md`: MVP functionality, Sprint 1, implementation sequence and pending decisions

## Guidelines

### Requirements and decisions

- Do not invent requirements or business rules. They come from the customer discovery
  sessions, as provided by the team.
- Do not make architectural decisions without approval, including the choice of languages,
  frameworks, databases or hosting. Propose options and wait.
- Leave undefined items as `TBD`. Never fill one with an assumption.
- If something is ambiguous, missing or contradictory, ask.
- Record a decision in `docs/decisions.md` only once it is approved.

### Implementation authorization

- Application development is authorized incrementally, through issues assigned and approved by the Lead
  Engineer. Implement only what the assigned issue covers.
- The authorized endpoints are the health check (Issue #24), customer registration, listing, search and
  retrieval (Issue #30), service order creation, listing and retrieval (Issue #32), and sign-in, session and
  sign-out (Issue #41), and the ones of Issue #47, only in the stage that is authorized
  ([PROJECT_STATUS.md](PROJECT_STATUS.md)). The four models in DEC-003 and their first migration (Issue #28),
  and the credentials and sessions in DEC-011 with theirs (Issue #41), and `account_events` with its own
  (Issue #47), are authorized. The web interface at `/` and its files in `/static` are authorized for those
  endpoints only (Issues #34 and #47). Other business logic and endpoints, including editing or deleting
  records, duplicate detection, assignment and status changes, access for technicians, other permissions
  (DEC-012), and any change to the models or migrations need an issue that authorizes each one.
- Do not implement functionality that depends on an open decision in `docs/mvp-scope.md`.
- Do not add or update dependencies without justification and approval.
- Docker is deferred to a later task. Continuous deployment is not authorized.

### Repository boundary

- Do not access or modify files outside this repository without explicit authorization from
  the Lead Engineer (Sebastián). This includes reading, listing, creating, moving and deleting.
- If a task needs something outside the repository, ask first and state the path and reason.

### Changes

- Stay within the scope of the assigned task.
- Keep the documentation consistent with the change being made.
- Summarize changes for review.
- Never commit secrets, credentials or real personal data.

### Git

- Do not create a remote repository or push without explicit approval.
- Branching strategy: TBD
- Commit message convention: TBD

### Code

- **Language:** Python 3.14.10
- **Backend:** FastAPI, Uvicorn and Pydantic
- **Data:** SQLite, SQLAlchemy and Alembic
- **Frontend:** HTML, CSS and vanilla JavaScript
- **Tests:** Pytest and HTTPX
- **End-to-end tests:** Playwright with Chromium
- **Versions:** pinned in `requirements.txt`, and in `requirements-e2e.txt` for the end-to-end tests
- **Coding standards:** TBD

Install packages only inside `.venv`, never in the system Python. Run these commands in Git Bash from
the repository folder:

| Task | Command |
|---|---|
| Create the environment | `python -m venv .venv` |
| Activate it | `source .venv/Scripts/activate` |
| Install dependencies | `python -m pip install -r requirements.txt` |
| Check compatibility | `python -m pip check` |
| Run the tests | `python -m pytest` |
| Run the end-to-end tests | `python -m pytest e2e` |
| Run the application | `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers` |
| Create an administrator, in PowerShell | `.venv\Scripts\python.exe -m app.cli create-admin` |
| Create an administrative operator, in PowerShell | `.venv\Scripts\python.exe -m app.cli create-operator` |
| Reset a password, in PowerShell | `.venv\Scripts\python.exe -m app.cli reset-password` |
| Create or update the database | `python -m alembic upgrade head` |
| Check that models and migrations match | `python -m alembic check` |
| Lint | TBD |

Run the development server only on `127.0.0.1`.

### Application layers

Follow the structure of the customer functionality:

- **`app/api/`:** endpoints, input validation and HTTP responses. No database queries.
- **`app/schemas/`:** Pydantic input and output. Reuse the field types in `app/schemas/types.py`, such as
  `RecordId` for every ID received from a request.
- **`app/services/`:** business logic and transactions, with `with session.begin():` for each write.
- **`app/repositories/`:** SQLAlchemy queries, always parameterized. They never commit or roll back.

### Authentication

The approved rules are in `docs/decisions.md` (DEC-011 and DEC-012). DEC-013 has the rules of account
management, and DEC-015 their transactions.

- Every new endpoint with data needs a permission (DEC-012): use `dependencies=[Depends(authorize)]` in its
  router, and add its method and path to `OPERATION_PERMISSIONS` in `app/api/authorization.py`. Never use only
  `require_user`, which does not check permissions. An endpoint without a permission or public needs approval,
  and a change in `SESSION_ONLY` in `tests/test_authorization.py` or `PUBLIC` in `tests/test_auth.py`.
- Do not change the permissions, or the roles that can sign in, without approval. Never enable technicians in
  the application to test them: use the synthetic user in `tests/test_authorization.py`.
- Which accounts each role can see is in `visible_account_roles()`, and is part of the query. A hidden account
  and a missing one must have the same 404.
- Add the audit record of an account change in the same transaction, with `add_event()` in
  `app/repositories/accounts.py`. Never add functions that change or delete these records.
- Generate the migrations with an isolated database. By default, Alembic uses `servihome.db`.
- Change accounts only inside `write_transaction()`, and call `check_session()` first when there is an actor
  (DEC-015). Do not calculate password hashes inside it.
- Any change of role or state must delete the sessions of the account and add its audit record in the same
  transaction. Never put passwords, hashes, session IDs or tokens in an audit record.
- Never write passwords, tokens or their hashes in responses, logs, errors or the browser storage.
- Never create default accounts. Create accounts and reset passwords only through `app/services/auth.py`.
- Do not change the scrypt parameters, times or limits without approval. Keep the previous parameters in
  `SUPPORTED_PARAMETERS` while there are hashes that use them.
- Do not accept proxy headers, other origins or other computers without approval.
- Do not run the administrator commands or migrations on `servihome.db` without approval.

### Service orders

The approved rules are in `docs/decisions.md` (DEC-008).

- Create orders only with `create_order()` in `app/services/orders.py`. Never calculate an order number
  from the highest existing one.
- The creation request rejects unknown fields. Do not add fields that the backend controls to it.
- Keep the original address exactly as entered. Only its first word is normalized as a street type. Do not
  add street types or positions without approval (OQ-10).

### Web interface

The structure and behavior are in `docs/architecture.md` (Web interface).

- Use only HTML, CSS and JavaScript modules in `app/static/`. Do not add frameworks, build tools or
  external resources. Everything in that directory is public: never put other files there.
- Create elements with `app/static/js/dom.js` and show data as text. Never use `innerHTML`, scripts or
  styles inside the HTML.
- Send requests only from `js/api.js`. Never retry a registration or a change automatically.
- A 403 never ends the session, and a 401 always does. Keep the values of a rejected form.
- Show data only from the function that `startSession()` calls. Never restore a session after a failed
  sign-out.
- Write visible text in Spanish, in `index.html` or the modules. Keep the code and comments in English, and
  the internal API values unchanged.
- Show the account actions according to the account, never according to the role of the user, which the
  interface does not receive. Confirm every change of state or role, with the user number and its effects.
- Do not show controls for functionality that does not exist.
- Do not replace the approved logo or mockup.
- Check the changes in a browser with a temporary database, and list what was not checked.

### API tests

- Use the `client` fixture in `tests/conftest.py`, which uses an isolated database and has a session, or
  `anonymous_client` without one. Use only random passwords. Mark the tests
  with `pytest.mark.anyio` (DEC-007). Do not use FastAPI's `TestClient`, which is deprecated with HTTPX.
- The limitations of this approach are in `docs/test-strategy.md`.

### End-to-end tests

The approach is in `docs/decisions.md` (DEC-009), and the installation in `README.md`.

- Keep them in `e2e/`, and run them separately from `tests/`. Use the `web`, `api`, `server` and
  `add_customer` and `add_technician` fixtures in `e2e/conftest.py`, or `guest` and `administrator` to start
  without a session. Each test prepares its own data.
- Test what an operator can really do with a real sign-in. Keep it apart from the rejections that only exist
  in the tests, in `test_authorization.py`.
- Do not weaken the protection of the development database, and do not use `ATTACH DATABASE`.
- Find elements by role, label or text, use `expect()`, and never wait for a fixed time.
- To use a request that a test keeps, get it with `wait_for_request()`. The page can show a change before it
  sends the request.
- Prefer real responses. Put the tests that simulate or delay them, or the events of the browser, in
  `test_simulated_responses.py`.
- Install browsers only in `.venv/ms-playwright`, with `PLAYWRIGHT_BROWSERS_PATH`.
- Run them after changing the web interface or the API that it uses, and update the tests with it.

### Database

The approved conventions are in `docs/decisions.md` (DEC-006).

- **Schema changes:** only through Alembic migrations. Never use `Base.metadata.create_all()`.
- **New migrations:** change the models, run `python -m alembic revision --autogenerate -m "<message>"`
  and review the generated file. Do not edit a migration that is already in `main`.
- **Connections:** create engines only with `create_database_engine()` in `app/core/database.py`. It
  enables foreign keys on every connection.
- **Audit timestamps:** UTC, with the `UtcDateTime` type. Never use a date and time without a time zone.
  New rows get both timestamps from `insert_time()`, one instant for each row (Issue #49). To insert several
  rows, use `session.add_all()` or `session.execute(insert(Model), rows)`, never `insert(Model).values([...])`,
  which does not support it.
- **Scheduling:** `scheduled_date` and `scheduled_start_time` are local values in America/Bogota, and
  `estimated_duration` is in minutes, and greater than zero when provided. Do not convert them to UTC.
- **Constraints:** give check constraints a name, and compare them with the generated migration.
- **Tests:** use the `engine` fixture in `tests/conftest.py`, which provides an isolated database. Never
  run tests or downgrades against the development database, `servihome.db`.
- **Data:** fictional only. Do not commit database files or create default user credentials.

### Continuous integration

- **Workflow:** `.github/workflows/ci.yml`, named `CI`, with two independent jobs: `Python tests` and
  `End-to-end tests` (DEC-010).
- **Triggers:** pull requests that target `main`, and pushes to `main`.
- **Environment:** `windows-latest` with Python 3.14.10. The limits are 10 minutes for `Python tests`, and 15
  for `End-to-end tests`, with 5 for its test step.
- **Checks:** dependency installation, `python -m pip check`, and `python -m pytest -v` or
  `python -m pytest e2e -v`. Any failure fails its job. Do not use `continue-on-error` or automatic retries.
- **Artifacts:** only the screenshots and traces of failed end-to-end tests, for seven days. They are public:
  never upload databases, logs, environment files or real data.
- **Permissions:** `contents: read` only. Do not add secrets, credentials or write permissions without
  approval.
- **Actions:** use official GitHub actions, pinned to a full commit SHA with the release version in a
  comment. Verify the SHA against the official repository before changing it.
- Keep the Python version in the workflow, `README.md` and `docs/decisions.md` (DEC-005) consistent.
- Local results do not prove that the GitHub-hosted run passed. Report them separately.
