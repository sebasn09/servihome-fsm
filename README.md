# ServiHome Field Service Management System

| | |
|---|---|
| **Project ID** | PRJ-001 |
| **Repository** | `servihome-fsm` |
| **Developed by** | Peter Lab |
| **Status** | Sprint 1 in progress: customers and basic service orders can be registered and consulted in a local web interface. It is a prototype without authentication, not ready for production |

ServiHome FSM is a field service management system. It is based on a **simulated customer
engagement**, with the goal of building a real, functional software product for learning and
portfolio purposes.

## Documentation

| Document | Contents |
|---|---|
| [Project overview](docs/project-overview.md) | Context, goals, scope and stakeholders |
| [Requirements](docs/requirements.md) | Functional and non-functional requirements |
| [Business rules](docs/business-rules.md) | Rules the system must enforce |
| [Architecture](docs/architecture.md) | System design and technology stack |
| [Decisions](docs/decisions.md) | Log of approved decisions |
| [Test strategy](docs/test-strategy.md) | Testing approach |
| [MVP scope](docs/mvp-scope.md) | MVP functionality, Sprint 1 and pending decisions |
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
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

| Address | Content |
|---|---|
| <http://127.0.0.1:8000/> | [Web interface](#use-the-web-interface), in Spanish. Needs the [database](#set-up-the-database) |
| <http://127.0.0.1:8000/health> | Health check. Returns `{"status":"ok"}` |
| <http://127.0.0.1:8000/customers> | Registered customers. Needs the [database](#set-up-the-database) |
| <http://127.0.0.1:8000/orders> | Service orders. Needs the [database](#set-up-the-database) |
| <http://127.0.0.1:8000/docs> | Automatic API documentation. The page loads its styles and scripts from the internet |

Press `Ctrl+C` to stop the server. It only accepts connections from the same computer. Do not expose
it publicly: the application has no authentication yet.

### Set up the database

The development database is a SQLite file, `servihome.db`, in the repository folder. Git ignores it.
Alembic creates it and manages its schema. With the virtual environment active:

| Task | Command |
|---|---|
| Create the database, or apply the pending migrations | `python -m alembic upgrade head` |
| Show the current migration | `python -m alembic current` |
| List the migrations | `python -m alembic history` |
| Check that the models and the migrations match | `python -m alembic check` |

Run `upgrade head` before `check`. The health check works without a database.

`python -m alembic downgrade` can delete tables and their data. Do not run it on a database that you
want to keep.

### Use the web interface

1. [Create the database](#set-up-the-database).
2. [Run the application](#run-the-application) and open <http://127.0.0.1:8000/>.
3. In **Clientes**, register a customer with **Nuevo cliente**. Use only fictional data.
4. In **Órdenes de servicio**, create an order for that customer with **Nueva orden**.

Select a customer name or an order number to see its details. There is nothing to build or install: the
application serves the HTML, CSS and JavaScript files in `app/static/`. Reload the page after changing
them. Records cannot be edited or deleted yet. The other limitations are in
[docs/architecture.md](docs/architecture.md#web-interface).

### Use the customer API

Create the database first. The easiest way to try these endpoints is the documentation page at
<http://127.0.0.1:8000/docs>. Use only fictional data.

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
| Run only the ones that use the real responses | `python -m pytest e2e -m "not simulated"` |
| Run only the ones with simulated or delayed responses | `python -m pytest e2e -m simulated` |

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
