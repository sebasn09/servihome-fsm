# ServiHome Field Service Management System

| | |
|---|---|
| **Project ID** | PRJ-001 |
| **Repository** | `servihome-fsm` |
| **Developed by** | Peter Lab |
| **Status** | Sprint 1 in preparation: documentation and development environment ready, no application functionality yet |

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

There is no application to run and there are no tests yet. The project structure is described in
[docs/architecture.md](docs/architecture.md#preliminary-directory-structure).

## Team

| Member | Role | Responsibilities |
|---|---|---|
| Sebastián | Lead Engineer | Requirements, technical decisions, implementation and validation |
| ChatGPT | Solutions Architect | Architecture, research and technical guidance |
| Claude | Software Developer | Implementation, refactoring and documentation |

## License

TBD
