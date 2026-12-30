<div align="center">
  <img src="docs/images/servihome.png" alt="List of service orders in the portal, in a wide window and in a narrow one" width="100%" />
  <h1>ServiHome FSM</h1>
  <p><b>Field Service Management System · Customers, service orders and accounts</b></p>
  <p>
    <a href="https://github.com/sebasn09/servihome-fsm/actions/workflows/ci.yml"><img src="https://github.com/sebasn09/servihome-fsm/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI on main" /></a>
    <a href="https://github.com/sebasn09/servihome-fsm/tags"><img src="https://img.shields.io/github/v/tag/sebasn09/servihome-fsm" alt="Latest tag" /></a>
  </p>
  <p>
    <img src="https://img.shields.io/badge/Python_3.14-3776AB?style=flat&logo=python&logoColor=white" alt="Python 3.14" />
    <img src="https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white" alt="FastAPI" />
    <img src="https://img.shields.io/badge/Pydantic-E92063?style=flat&logo=pydantic&logoColor=white" alt="Pydantic" />
    <img src="https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy" />
    <img src="https://img.shields.io/badge/SQLite-0F80CC?style=flat&logo=sqlite&logoColor=white" alt="SQLite" />
    <br />
    <img src="https://img.shields.io/badge/JavaScript-B8860B?style=flat&logo=javascript&logoColor=white" alt="JavaScript" />
    <img src="https://img.shields.io/badge/HTML5-E34F26?style=flat&logo=html5&logoColor=white" alt="HTML5" />
    <img src="https://img.shields.io/badge/CSS-663399?style=flat&logo=css&logoColor=white" alt="CSS" />
    <img src="https://img.shields.io/badge/pytest-0A6C91?style=flat&logo=pytest&logoColor=white" alt="pytest" />
    <img src="https://img.shields.io/badge/Playwright-2EAD33?style=flat&logo=playwright&logoColor=white" alt="Playwright" />
    <img src="https://img.shields.io/badge/GitHub_Actions-2088FF?style=flat&logo=githubactions&logoColor=white" alt="GitHub Actions" />
  </p>
  <p>
    <b><a href="#getting-started">Run locally</a> · <a href="#architecture">Architecture</a> · <a href="#quality-engineering">Quality engineering</a> · <a href="PROJECT_STATUS.md">Project status</a> · <a href="#documentation">All documents</a></b>
  </p>
</div>

ServiHome Field Service Management System is a portfolio project, based on a **simulated** home services
company. Its office staff use a web portal, in Spanish, to register customers and service orders, and to manage
accounts. The goal is to build a real, functional product.

An independent software engineering project led by **Sebastián Patiño**
([@sebasn09](https://github.com/sebasn09)), developed with AI-assisted engineering workflows. Project PRJ-001 ·
[Team](#team)

## The problem

In this simulated engagement, customers ask for services by WhatsApp, telephone and email, and the operator
registers each request by hand in Excel. Different members of a household sometimes report the same problem, and
some requests are lost. ServiHome keeps customers and orders in one place, and gives each order a unique number.

## Current state

**Sprint 2, Security & Quality, was closed on 2026-12-30** ([results and
retrospective](PROJECT_STATUS.md#sprint-2-closure)). It is a local prototype, not ready for production.

| State | Functions |
|---|---|
| **Available** | Register customers, and find them by name or phone. Unique order numbers. Sign-in, permissions and account changes with an audit record, for administrators and administrative operators |
| **Partial** | Orders can be created and consulted, but not scheduled, edited or canceled. Administrators and operators are created with local commands. Technicians have accounts, but cannot sign in |
| **Planned** | Warnings of possible duplicate orders, technician access and assignment, scheduling, status tracking, order history and Excel export |

The customer has not approved the internal decisions yet. The complete state is in the [MVP
progress](PROJECT_STATUS.md#mvp-progress), and what is missing for a network is in the [deployment
prerequisites](docs/architecture.md#deployment-prerequisites).

## Product tour

**Customers.** Search by part of the name or phone.

![List of customers with their phone and email, and a search field](docs/images/customers.png)

**Accounts.** Each change explains its effects before it is confirmed. Administrators see every account.
Operators only see technicians, because the API never sends them the others.

![Confirmation to deactivate the account of a technician, next to the list of accounts](docs/images/users.png)

The images are from the real application, with a temporary database and fictional data. The layout also adapts to
[narrow windows](docs/images/mobile.png), but the application only accepts connections from the same computer.

**Known limitation:** at some window widths, lists can split words or need horizontal scrolling while a record is
open. The widths are in the [project status](PROJECT_STATUS.md#latest-verified-tests).

## Architecture

```mermaid
flowchart LR
    A["Web portal<br/>HTML, CSS, JavaScript"] -->|HTTP / JSON| B["FastAPI<br/>session and permission checks"]
    B --> C["Services<br/>rules and transactions"]
    G["Local account commands"] --> C
    C --> D["Repositories<br/>SQLAlchemy"]
    D --> E[("SQLite")]
    F["Alembic migrations"] --> E
```

**Technologies:** Python 3.14, FastAPI, Pydantic, SQLAlchemy, Alembic and SQLite, with a portal in HTML, CSS and
JavaScript without a framework. The tests use pytest, HTTPX and Playwright, and run in GitHub Actions.

- **Access is denied by default:** each operation with data declares its permission, and the API checks it.
- **Each account change and its audit record are saved together.** If one fails, neither is saved.
- **The reasons are recorded** in the [decision log](docs/decisions.md), and the design in
  [architecture.md](docs/architecture.md).

## Quality engineering

| Suite | Tests | What it checks |
|---|---:|---|
| [Python](#run-the-tests), with pytest and HTTPX | 715 | Rules, API, permissions, saved data, failed operations and simultaneous account changes |
| [End-to-end](#run-the-end-to-end-tests), with Playwright | 137 | The portal in Chromium: sign-in, what each role sees, keyboard use and narrow windows |

These are the results of GitHub Actions for commit `6028430`, on 2026-12-30 ([run
52830123837](https://github.com/sebasn09/servihome-fsm/actions/runs/52830123837)). Each pull request to `main`
runs both suites. The approach and what is not tested are in the [test strategy](docs/test-strategy.md).

### Case study: updated before it was created

1. **Observation:** in exploratory testing, the API returned a new technician with an `updated_at` 3 microseconds
   *earlier* than its `created_at`. The portal shows minutes, so it was not visible there.
2. **Cause:** each field read the clock separately, and `updated_at` was read first. Customers, users and
   credentials were affected. In service orders, a later update in the same transaction hid it.
3. **Why the tests missed it:** none compared both fields after an insertion, or controlled
   the clock that sets them.
4. **Correction:** each new row uses one instant for both fields. With a controlled clock, 34 of the 42 new tests
   failed before the correction, and all of them passed after it.
5. **Check:** a manual retest confirmed the same instant in the API and in SQLite. The historical records were not
   changed.

[Issue #49](https://github.com/sebasn09/servihome-fsm/issues/49) · [Pull request
#50](https://github.com/sebasn09/servihome-fsm/pull/50) · [Regression tests](tests/test_timestamps.py) ·
[Known limits](docs/architecture.md#physical-implementation)

## Documentation

| Document | Contents |
|---|---|
| [Project status](PROJECT_STATUS.md) | Current stage, sprints, progress, pending decisions and next task |
| [Project overview](docs/project-overview.md) | Context, goals, scope and stakeholders |
| [Requirements](docs/requirements.md) | Functional and non-functional requirements |
| [Business rules](docs/business-rules.md) | Rules the system must enforce |
| [Architecture](docs/architecture.md) | System design and technology stack |
| [Decisions](docs/decisions.md) | Log of approved decisions |
| [Test strategy](docs/test-strategy.md) | Testing approach |
| [MVP scope](docs/mvp-scope.md) | MVP functionality, Sprint 1, implementation sequence and pending decisions |
| [CLAUDE.md](CLAUDE.md) | Project context and guidelines for AI-assisted development |

Sections marked **TBD** are not defined yet.

## Getting started

These instructions are for Windows with Git Bash. The environment was verified with Python 3.14.10.

Run every command from the repository folder.

1. Check the Python version:

   ```bash
   python --version
   ```

2. Create the virtual environment:

   ```bash
   python -m venv .venv
   ```

3. Activate it. Repeat this step in each new terminal:

   ```bash
   source .venv/Scripts/activate
   ```

4. Install the pinned dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

5. Check that the dependencies are compatible:

   ```bash
   python -m pip check
   ```

   The expected result is `No broken requirements found.`

To leave the virtual environment, run `deactivate`.

The project structure is described in
[docs/architecture.md](docs/architecture.md#preliminary-directory-structure).

### Run the application

With the virtual environment active:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

| Address | Content |
|---|---|
| <http://127.0.0.1:8000/> | [Web interface](#use-the-web-interface), in Spanish. Needs the [database](#set-up-the-database) and an [account](#manage-administrative-accounts) |
| <http://127.0.0.1:8000/health> | Health check. Returns `{"status":"ok"}` |
| <http://127.0.0.1:8000/customers> | Registered customers. Needs a session with permission |
| <http://127.0.0.1:8000/orders> | Service orders. Needs a session with permission |
| <http://127.0.0.1:8000/docs> | Automatic API documentation. The page loads its styles and scripts from the internet |

Press `Ctrl+C` to stop the server. It only accepts connections from the same computer. Do not expose it on a
network: the [deployment prerequisites](docs/architecture.md#deployment-prerequisites) are not met yet.

### Set up the database

The development database is a SQLite file, `servihome.db`, in the repository folder. Git ignores it.
Alembic creates it and manages its schema. With the virtual environment active:

| Task | Command |
|---|---|
| Create the database, or apply the pending migrations | `python -m alembic upgrade head` |
| Show the current migration | `python -m alembic current` |
| List the migrations | `python -m alembic history` |
| Check that the models and the migrations match | `python -m alembic check` |

If you already have a database, [make a backup](#update-an-existing-database) before `upgrade head`. Run
`upgrade head` before `check`. The health check works without a database.

`python -m alembic downgrade` can delete tables and their data. Do not run it on a database that you
want to keep.

### Update an existing database

A new version can include migrations. Authentication, for example, adds the migration `6e27a0789fee`. It keeps
the existing data, but if a migration fails, SQLite can keep part of its changes. Always make a backup first.

1. Stop the application with `Ctrl+C`.
2. Check the current migration:

   ```bash
   python -m alembic current
   ```

3. Make a backup. Copy the whole block into Git Bash. To keep several backups, change the second name each
   time:

   ```bash
   python - <<'EOF'
   import sqlite3
   from pathlib import Path

   source, backup = Path("servihome.db"), Path("servihome-backup.db")

   # "mode=ro" never changes the database, and fails if it does not exist.
   database = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)
   customers = database.execute("SELECT count(*) FROM customers").fetchone()[0]
   # "x" creates the file, and fails if there is already one with that name.
   backup.open("x").close()
   database.execute("VACUUM INTO ?", [str(backup)])
   database.close()

   copy = sqlite3.connect(f"{backup.resolve().as_uri()}?mode=ro", uri=True)
   print("Integrity:", copy.execute("PRAGMA integrity_check").fetchone()[0])
   print("Customers:", customers, "copied:", copy.execute("SELECT count(*) FROM customers").fetchone()[0])
   copy.close()
   EOF
   ```

4. Continue only if the integrity is `ok` and both numbers of customers are the same. With any error, there is
   no valid backup:

   | Error | Meaning |
   |---|---|
   | `unable to open database file` | There is no database in this folder. Check that you are in the repository folder |
   | `FileExistsError` | There is already a file with the name of the backup. It was not changed. Use another name |

   If the error is a different one, delete the incomplete backup before trying again.

5. Apply the migrations, and check the result:

   ```bash
   python -m alembic upgrade head
   python -m alembic current
   python -m alembic check
   ```

If something fails, restore the backup with the application stopped. This replaces the current database, and
loses what was saved after the backup:

```bash
cp servihome-backup.db servihome.db
```

Git ignores the files that end in `.db`. A backup has the same information as the database, including password
hashes: do not share it, and delete it when it is not needed.

### Manage administrative accounts

The interface needs an administrator or an administrative operator, and there are no default accounts. After
[updating the database](#update-an-existing-database), create the first administrator. Use PowerShell in the
repository folder. Git Bash may not provide the terminal that hides the password, and then the command stops
without changing anything.

| Task | Command in PowerShell |
|---|---|
| Create an administrator | `.venv\Scripts\python.exe -m app.cli create-admin` |
| Create an administrative operator | `.venv\Scripts\python.exe -m app.cli create-operator` |
| Change the password of either of them | `.venv\Scripts\python.exe -m app.cli reset-password` |

Creating accounts and changing passwords need the latest migration, because each change is recorded. If the
database does not have it, the command explains that it is not updated, and saves nothing.

Both roles can register and consult customers and service orders, and manage the accounts of technicians. Only
administrators can manage the other accounts. Field technicians cannot sign in yet.

These commands are a temporary solution for the prototype, because they need access to the computer
([DEC-013](docs/decisions.md#dec-013-user-account-management)).

The commands ask for the information. The password is never shown, and has to be entered twice:

- **Username:** 3 to 50 characters: unaccented letters, digits, `.`, `_` or `-`. Uppercase letters do not
  matter.
- **Password:** 15 to 128 characters. A phrase of several words is a good option, and a password manager can
  be used. Common passwords, repetitions and sequences are rejected.

Do not write passwords in commands, files or issues.

`reset-password` changes the password and ends all the open sessions of that user. **It does not deactivate
the account**: whoever knows the new password can sign in. To deactivate an account or change its role, use
**Usuarios** in the [web interface](#use-the-web-interface). After reactivating an administrator or operator,
`reset-password` is needed. Do not change accounts directly in the database: the open sessions would not be
deleted, and could work again later. See the [security
limitations](docs/architecture.md#security-limitations).

### Use the web interface

1. [Create the database](#set-up-the-database), or [update it](#update-an-existing-database).
2. [Create an administrator or an operator](#manage-administrative-accounts).
3. [Run the application](#run-the-application), open <http://127.0.0.1:8000/> and sign in.
4. In **Clientes**, register a customer with **Nuevo cliente**. Use only fictional data.
5. In **Órdenes de servicio**, create an order for that customer with **Nueva orden**.
6. In **Usuarios**, register technicians, and deactivate or reactivate accounts. An administrator can also
   change roles. Each change asks for a confirmation.
7. Use **Cerrar sesión** when you finish. The session also ends after 30 minutes without activity, or after 12
   hours. Values in a form that was not sent are lost.

Select a customer name, an order number or a user name to see its details. There is nothing to build or
install: the application serves the HTML, CSS and JavaScript files in `app/static/`. Reload the page after
changing them. Customers and orders cannot be edited or deleted yet. The other limitations are in
[docs/architecture.md](docs/architecture.md#web-interface).

### Use the customer API

Create the database and an [account](#manage-administrative-accounts) first. The easiest way to try these
endpoints is the documentation page at <http://127.0.0.1:8000/docs>. Start with `POST /auth/login`: the
browser keeps the session for the other endpoints. Without a session they return 401, and without permission,
403. Use only fictional data.

| Endpoint | Purpose |
|---|---|
| `POST /customers` | Register a customer. `name` and `phone` are mandatory, and `email` is optional |
| `GET /customers` | List the customers |
| `GET /customers?search=<text>` | Find customers by part of their name or phone |
| `GET /customers/{customer_id}` | Get one customer |

The responses are described in [docs/architecture.md](docs/architecture.md#implemented-endpoints).

### Use the service order API

Register a customer first, and use its `id` as `customer_id`. Use only fictional data.

| Endpoint | Purpose |
|---|---|
| `POST /orders` | Create a pending order |
| `GET /orders` | List the orders |
| `GET /orders/{order_id}` | Get one order |

Example of the body for `POST /orders`:

```json
{
  "customer_id": 1,
  "municipality": "Municipio Ficticio",
  "original_address": "Calle 0 # 0-00",
  "address_complement": "Apto 000",
  "service_category": "plumbing",
  "description": "Problema ficticio",
  "priority": "normal",
  "additional_notes": null
}
```

`address_complement` and `additional_notes` are optional. A request with any other field is rejected.
The valid categories and priorities are in [DEC-008](docs/decisions.md#dec-008-service-order-creation).

### Run the tests

With the virtual environment active:

```bash
python -m pytest
```

The tests use temporary databases inside `tests/`, which are deleted when each test ends. They do not
use the development database.

### Run the end-to-end tests

These tests use the web interface in a real Chromium browser, with a real server and a temporary database.
They are separate from the tests above, which do not need a browser. With the virtual environment active,
install their dependencies and the browser once, in Git Bash:

```bash
python -m pip install -r requirements-e2e.txt
PLAYWRIGHT_BROWSERS_PATH="$PWD/.venv/ms-playwright" python -m playwright install chromium
```

The browser takes about 1 GB in `.venv/ms-playwright`. Always install it with that variable: the tests look
for it only in that folder, and set the variable themselves. Repeat the second command after changing the
Playwright version.

| Task | Command |
|---|---|
| Run them without a visible browser | `python -m pytest e2e` |
| Run them with a visible browser | `python -m pytest e2e --headed` |
| Watch only one, slowly | `python -m pytest e2e/test_users.py -k test_role_change --headed --slowmo 700` |
| Run only the ones that use the real responses | `python -m pytest e2e -m "not simulated"` |
| Run only the ones with simulated or delayed responses or events | `python -m pytest e2e -m simulated` |

Run them from the repository folder, and always separately from `python -m pytest`. When a test fails, its
screenshot and trace are saved in `e2e/test-results/`, until the next run. To open a trace:

```bash
PLAYWRIGHT_BROWSERS_PATH="$PWD/.venv/ms-playwright" python -m playwright show-trace <path to trace.zip>
```

## Continuous integration

The [CI workflow](.github/workflows/ci.yml) uses GitHub Actions to install the pinned dependencies,
check their compatibility and run the tests on Windows with Python 3.14.10. Its two jobs are independent:

- **Python tests:** the tests in `tests/`.
- **End-to-end tests:** the ones in `e2e/`, in Chromium without a visible window.

It runs on:

- Pull requests that target `main`.
- Pushes to `main`, including merged pull requests.

To inspect the results:

1. Open the pull request and look at the checks of both jobs, or open the **Actions** tab of the
   repository and select the **CI** workflow.
2. Open a run and select a job.
3. Expand a step to read its output. A failed step is marked in red, and the job fails with it.

When end-to-end tests that use the browser fail, the run normally has an artifact with their screenshots and
traces, named `e2e-failures-` and the number of the attempt. It is kept for seven days, and may be missing or
incomplete if the run is canceled or exceeds a time limit. To use it, sign in to GitHub, download it from the
**Artifacts** section of the run summary, extract it, and
[open the trace](#run-the-end-to-end-tests).

## Team

Sebastián Patiño leads the project, and takes and approves its decisions. ChatGPT and Claude are AI collaborators.

| Member | Role | Responsibilities |
|---|---|---|
| Sebastián Patiño ([@sebasn09](https://github.com/sebasn09)) | Project Lead and Lead Engineer | Requirements, technical decisions, implementation and validation |
| ChatGPT | Solutions Architect | Architecture, research and technical guidance |
| Claude | Software Developer | Implementation, refactoring and documentation |

## License

TBD
