# ServiHome Field Service Management System

| | |
|---|---|
| **Project ID** | PRJ-001 |
| **Repository** | `servihome-fsm` |
| **Developed by** | Peter Lab |
| **Status** | Sprint 2 closed on 2026-12-30: customers and basic service orders can be registered and consulted, and user accounts can be managed, in a local web interface, after signing in as an administrator or administrative operator. It is a prototype, not ready for production |

ServiHome FSM is a field service management system. It is based on a **simulated customer
engagement**, with the goal of building a real, functional software product for learning and
portfolio purposes.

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

   | Error | Meaning | |---|---| | `unable to open database file` | There is no database in this folder. Check
that you are in the repository folder | | `FileExistsError` | There is already a file with the name of the
backup. It was not changed. Use another name |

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

| Member | Role | Responsibilities |
|---|---|---|
| Sebastián | Lead Engineer | Requirements, technical decisions, implementation and validation |
| ChatGPT | Solutions Architect | Architecture, research and technical guidance |
| Claude | Software Developer | Implementation, refactoring and documentation |

## License

TBD
