# Architecture

**Status:** The preliminary technology stack is approved ([DEC-001](decisions.md#dec-001-preliminary-technology-stack)). The detailed
architecture is TBD.

This document describes the approved design. The reasoning behind it is kept in
[decisions.md](decisions.md).

## System context

TBD

## Technology stack

This stack is preliminary. It was selected in
[DEC-001](decisions.md#dec-001-preliminary-technology-stack), which favors simplicity and
maintainability over unnecessary complexity.

| Technology | Purpose | Justification | Limitations |
|---|---|---|---|
| **Python** | Backend language | Readable, and supported by the rest of the selected backend tools | Type hints are not enforced at runtime by the language itself |
| **FastAPI** | API framework | Uses Pydantic for validation and generates API documentation automatically | Does not impose a project structure, so modularity (NFR-005) must be defined in the detailed architecture |
| **Pydantic** | Data validation | Declares and validates input data in one place, which supports FR-002 | Validates data, not business rules that depend on stored information, such as duplicate detection |
| **HTML, CSS and vanilla JavaScript** | Frontend | Runs in desktop and mobile browsers (NFR-003) without a framework | Interface state and reusable components must be managed manually as the interface grows |
| **SQLite** | Initial development and demonstration database | Needs no separate database server | Allows only one write at a time. Not selected for operational deployment |
| **SQLAlchemy** | ORM | Keeps data access in Python and supports both SQLite and PostgreSQL | Adds a layer to learn, and does not remove every difference between databases |
| **Alembic** | Database migrations | Versions schema changes and works with SQLAlchemy | Generated migrations need review. SQLite supports only some direct table changes, so others need to recreate the table |
| **Pytest** | Automated tests of the Python code | Concise tests and reusable test setup, which support NFR-005 | Does not test browser behavior by itself |
| **Playwright** | Automated tests in the browser | Tests complete workflows and can emulate mobile devices | Slower than other tests, and emulation does not replace testing on real devices |
| **Git and GitHub** | Version control | Already used by the project for history, issues and reviews | GitHub is an external service |
| **GitHub Actions** | Continuous integration | Integrated with the GitHub repository | Not configured yet. Usage limits depend on the GitHub plan |
| **Docker** | Containerization | Provides consistent environments | Not configured yet. SQLite data must be stored outside the container to survive its replacement |

### Not included at this stage

- Microservices.
- Kubernetes.
- A frontend framework.

PostgreSQL remains a candidate for future operational deployment, subject to evaluation.

### To be defined

- Exact dependency versions: TBD
- Authentication mechanisms: TBD ([OQ-29](requirements.md#pending-definition-or-approval))
- Detailed architecture: TBD
- Docker and continuous integration configuration: to be implemented in later tasks

## Components

TBD

## Data model

TBD

## Integrations

TBD

## Security

TBD

## Deployment

TBD
