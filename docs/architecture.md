# Architecture

**Status:** The preliminary technology stack
([DEC-001](decisions.md#dec-001-preliminary-technology-stack)) and the architecture
([DEC-002](decisions.md#dec-002-modular-monolithic-architecture)) are approved. Details marked TBD
are not defined yet.

This document describes the approved design. The reasoning behind it is kept in
[decisions.md](decisions.md).

This document does not mean that every documented [business rule](business-rules.md) will be part of
the initial MVP. The final MVP scope is TBD.

## System context

ServiHome FSM is a single application that its users reach from a desktop or mobile browser.

| Actor | Relationship with the system |
|---|---|
| Administrator and Administrative operator | Manage service orders and accounts, according to their permissions |
| Field technicians | Consult and update their own assigned orders |
| ServiHome Solutions' customers | Do not access the system. They request services through WhatsApp, telephone and email, and the operator registers the orders manually |

The system is not integrated with other systems. WhatsApp integration is excluded from the initial
prototype.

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
- Detailed database schemas and endpoint contracts: TBD
- Operational deployment infrastructure: TBD
- Docker and continuous integration configuration: to be implemented in later tasks

## Components

The system is a modular monolith: one application, divided into layers with separate
responsibilities.

```mermaid
flowchart TB
    users["Administrative users and field technicians"]
    subgraph browser["Desktop or mobile browser"]
        frontend["Frontend<br/>HTML, CSS and JavaScript"]
    end
    subgraph application["ServiHome FSM application"]
        static["Static files"]
        api["API layer<br/>FastAPI and Pydantic"]
        services["Service layer<br/>Business logic"]
        repositories["Repository layer<br/>SQLAlchemy"]
    end
    database[("SQLite database")]

    users --> frontend
    static -. "Serves the frontend" .-> frontend
    frontend -- "HTTP requests" --> api
    api --> services
    services --> repositories
    repositories --> database
```

| Component | Responsibilities | Depends on |
|---|---|---|
| **Frontend** | Shows information, collects user input and calls the API | API layer |
| **API layer** | HTTP endpoints, request validation, and authentication and authorization boundaries | Service layer |
| **Service layer** | Business logic, duplicate detection, order lifecycle and technician assignment | Repository layer |
| **Repository layer** | Database access through SQLAlchemy | Database |
| **Database** | Stores the data. SQLite for initial development and demonstration | None |

Two constraints apply:

- The browser never accesses the database directly.
- Business rules do not depend on the frontend. The frontend can check input to help the user, but
  the application always applies the rules itself.

### Example: service order creation with duplicate detection

This example shows how the layers interact under FR-001 to FR-004 and BR-001 to BR-009. It does not
define endpoint contracts.

```mermaid
sequenceDiagram
    actor Operator
    participant Frontend
    participant API as API layer
    participant Service as Service layer
    participant Repository as Repository layer
    participant DB as Database

    Operator->>Frontend: Enter the order information
    Frontend->>API: Request order creation
    API->>API: Check authentication, permissions and input
    alt Request rejected
        API-->>Frontend: Reason for the rejection
        Frontend-->>Operator: Show the reason
    else Request accepted
        API->>Service: Create order
        Service->>Service: Normalize the address
        Service->>Repository: Find possible duplicates among active orders
        Repository->>DB: Query orders
        DB-->>Repository: Matching orders
        Repository-->>Service: Possible duplicates
        opt Possible duplicate found
            Service-->>API: Duplicate warning
            API-->>Frontend: Duplicate warning
            Frontend-->>Operator: Ask whether to proceed or cancel
        end
        alt Operator cancels
            Operator->>Frontend: Cancel the registration
            Note over Frontend,DB: No order is created
        else No duplicate, or operator proceeds
            Note over Operator,Service: After a warning, the confirmed request passes the API checks again
            Service->>Repository: Save the order with a unique identifier
            Repository->>DB: Write the order
            DB-->>Repository: Order saved
            Repository-->>Service: Order created
            Service-->>API: Order created
            API-->>Frontend: Order created
            Frontend-->>Operator: Show the new order
        end
    end
```

How the operator's confirmation is sent to the API is TBD, as part of the endpoint contracts.

### Preliminary directory structure

This structure is preliminary and should evolve as the implementation progresses. The directories
have not been created yet, except `docs/`.

```text
servihome-fsm/
├── app/
│   ├── api/            API layer: HTTP endpoints
│   ├── services/       Service layer: business logic
│   ├── repositories/   Repository layer: database access
│   ├── models/         SQLAlchemy models
│   ├── schemas/        Pydantic schemas
│   ├── core/           Shared application code (contents TBD)
│   ├── static/         Frontend: HTML, CSS and JavaScript
│   └── main.py         Application entry point
├── tests/              Automated tests
├── migrations/         Alembic migrations
└── docs/               Project documentation
```

## Data consistency and error handling

These considerations follow from [NFR-004](requirements.md#nfr-004-reliability):

- **All or nothing:** the changes that belong to one operation are saved together or not at all. For
  example, an order modification and its history entry must not be saved separately.
- **Failed operations:** if an operation fails, the stored data stays as it was before.
- **Simultaneous operations:** data can change between a check and the save that follows it. For
  example, two operators could register the same service, or assign the same technician, at the same
  time. How this is handled is TBD.

| Situation | Detected in | Result |
|---|---|---|
| Missing or invalid information | API layer | Nothing is saved. The user is told which fields to correct (FR-002) |
| Not authenticated or not permitted | API layer, or service layer when it depends on the order | The request is rejected |
| Business rule not met, such as an invalid status transition | Service layer | The operation is rejected. Nothing is saved |
| Possible duplicate | Service layer | It is a warning, not an error. The operator decides (BR-008) |
| Database failure | Repository layer | The operation is undone and the user is told that it failed |

The error response format and logging are TBD.

## Data model

TBD

## Integrations

TBD

## Security

### Authentication and authorization boundaries

The API layer is the boundary between the browser and the application. Everything that comes from the
browser is untrusted until it passes this boundary.

- **Authentication:** protected functionality requires an authenticated user with an active account
  (FR-016, BR-030).
- **Authorization by role:** the API layer checks whether the user's role allows the operation
  (FR-011, BR-024).
- **Authorization that depends on the order:** some permissions depend on stored data, such as
  whether the order is assigned to the technician (BR-025) or its current status (BR-034). These are
  business rules, so the service layer applies them.
- **Frontend:** hiding an option in the interface is not a security control (BR-026).

Authentication mechanisms ([OQ-29](requirements.md#pending-definition-or-approval)) and the final
permission matrix ([OQ-06](requirements.md#pending-definition-or-approval)) are TBD.

## Deployment

| Environment | Boundaries |
|---|---|
| **Development** | The application, including the frontend, runs on the developer's computer with a local SQLite database |
| **Demonstration** | The same application and SQLite, reached from desktop and mobile browsers. Internet access is not necessarily required on a local network (NFR-003) |
| **Operational** | TBD. PostgreSQL remains a candidate database, subject to evaluation |

Development and demonstration boundaries:

- Demonstration environments use only fictional customer data and no production credentials
  (NFR-006).
- SQLite is not selected for operational use.
- Docker will be configured in a later task.
- Hosting and connection security for demonstrations are TBD.
