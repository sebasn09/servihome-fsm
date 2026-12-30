# Architecture

**Status:** The preliminary technology stack
([DEC-001](decisions.md#dec-001-preliminary-technology-stack)), the architecture
([DEC-002](decisions.md#dec-002-modular-monolithic-architecture)), the preliminary data model
([DEC-003](decisions.md#dec-003-preliminary-relational-data-model)) and the database conventions
([DEC-006](decisions.md#dec-006-database-conventions)) are approved. Details marked TBD are not defined
yet.

This document describes the approved design. The reasoning behind it is kept in
[decisions.md](decisions.md).

This document does not mean that every documented [business rule](business-rules.md) will be part of
the MVP. Its preliminary scope is in [mvp-scope.md](mvp-scope.md), pending customer approval.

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
| **GitHub Actions** | Continuous integration | Integrated with the GitHub repository | Runs the Pytest and Playwright tests on Windows only. Usage limits depend on the GitHub plan |
| **Docker** | Containerization | Provides consistent environments | Not configured yet. SQLite data must be stored outside the container to survive its replacement |

### Not included at this stage

- Microservices.
- Kubernetes.
- A frontend framework.

PostgreSQL remains a candidate for future operational deployment, subject to evaluation.

### To be defined

- Endpoint contracts: TBD, except the [implemented endpoints](#implemented-endpoints)
- Operational deployment infrastructure: TBD
- Docker configuration: to be implemented in a later task

The dependency versions are defined in
[DEC-005](decisions.md#dec-005-development-environment-and-dependencies). Continuous integration is
configured, and described in [test-strategy.md](test-strategy.md#continuous-integration).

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

### Implemented endpoints

| Endpoint | Purpose | Responses |
|---|---|---|
| `GET /health` | Health check. It does not need a session | 200 |
| `POST /customers` | Register a customer with `name`, `phone` and an optional `email` | 201 with the customer, 422 if the input is not valid |
| `GET /customers` | List the customers in order of registration. `search` filters by part of the name or phone | 200 with a list, which can be empty |
| `GET /customers/{customer_id}` | Return one customer | 200, 404 if it does not exist, 422 if the ID is not a 64-bit integer |

The customer, order and account endpoints need a [session](#authentication-and-sessions), and the
[permission](#authorization) of the operation. Without a session they return 401. With a session without
permission, they return 403 with `Not allowed`, before checking the fields or looking for the record.

The customer endpoints implement [FR-018](requirements.md#fr-018-customer-registration-and-lookup):

- **Input:** the API layer removes the spaces around the name and phone, and rejects them if they are
  empty. The phone is text, so a number is rejected. Spaces around the email are also
  removed, and an empty email is stored as null. The format of the fields is not validated.
- **Output:** `id`, `name`, `phone`, `email`, `created_at` and `updated_at`, with the timestamps in UTC.
- **Search:** an empty search, or one with only spaces, returns every customer. Case is ignored only for
  unaccented letters, because of how SQLite compares text. Accents may be considered later (OQ-34).
- **List:** customers appear in order of registration, without pages or a maximum size.
- **Transactions:** the service layer saves each registration in one transaction, which is undone if it
  fails. The repository layer does not save or undo changes by itself.

#### Service orders

| Endpoint | Purpose | Responses |
|---|---|---|
| `POST /orders` | Create a pending order for an existing customer | 201 with the order, 404 if the customer does not exist, 422 if the input is not valid |
| `GET /orders` | List the orders, ordered by ID | 200 with a list, which can be empty |
| `GET /orders/{order_id}` | Return one order | 200, 404 if it does not exist, 422 if the ID is not a 64-bit integer |

The order endpoints follow [DEC-008](decisions.md#dec-008-service-order-creation) and cover part of FR-001,
FR-002, FR-004 and FR-007:

- **Input:** the original address is stored exactly as entered, including its spaces. The other text is
  trimmed. `customer_id` must be a JSON integer. Any other field, including those that the backend
  controls, is rejected with 422. The customer endpoints still ignore unknown fields.
- **Output:** every attribute of [`service_orders`](#service_orders).
- **Status:** a new order is stored as `pending`.
- **Order number:** the order is first written with a random temporary number, so that the database
  assigns its ID. The final number is built from that ID. Both writes belong to the same transaction, so
  other connections never see the temporary number. The unique constraint remains as a second protection.
- **Simultaneous requests:** SQLite allows one write at a time, so they wait for their turn. A request
  that waits more than five seconds, the default limit, fails without saving anything.
- **Address normalization:** replaces an approved street type only when it is the first complete word,
  separated by a space. For example, `Calle 45 # 20-30 Edificio La Carrera` becomes
  `Cll 45 # 20-30 Edificio La Carrera`.

#### Authentication

| Endpoint | Purpose | Responses |
|---|---|---|
| `POST /auth/login` | Start a session with `username` and `password` | 200 with the session and its cookie, 401 if the credentials are rejected, 422 if the input is not valid, 429 with `Retry-After` after too many attempts |
| `GET /auth/session` | Return the current session. It does not extend it | 200, 401 without a session |
| `POST /auth/logout` | End the current session | 204, also without a session |

The session has the `username` and `name` of the user, and `expires_in`: the seconds until it ends without
more activity. Any request can also get the responses 400 or 403 of the [request
checks](#authentication-and-sessions).

#### Accounts

| Endpoint | Purpose | Responses |
|---|---|---|
| `POST /users` | Create an active technician with `name` | 201 with the account, 422 if the input is not valid |
| `GET /users` | List the accounts that the user can see, ordered by ID | 200 with a list, which can be empty |
| `GET /users/{user_id}` | Return one account | 200, 404 if it does not exist or the user cannot see it, 422 if the ID is not a 64-bit integer |
| `PUT /users/{user_id}/state` | Deactivate or reactivate an account with `is_active` | 200 with the account, also if nothing changes. 404, 409, 422 or 503 |
| `PUT /users/{user_id}/role` | Change `role` between administrator and administrative operator. Only for administrators | The same |

They implement [DEC-013](decisions.md#dec-013-user-account-management):

- **Visibility:** administrators see every account. Operators only see those of field technicians, also the
  inactive ones.
- **Input:** only `name`, without the spaces around it. The backend sets the role and the state, so any other
  field, such as `role`, is rejected with 422.
- **Output:** `id`, `name`, `role`, `is_active`, `username`, `created_at` and `updated_at`. `username` is null
  for the accounts without credentials. The password hash is never read.
- **Rejected changes:** the 409 is for the own account, the role of an account that is not administrative, and
  the last active administrator. Its `detail` explains the reason.
- **Effects of a change:** both changes delete the sessions of the account. A change of state also replaces the
  password hash with one that matches no password. A change of role keeps the state and the password, also in an
  inactive account. Repeating the current value changes nothing.
- **Transactions:** an account, its credentials, its sessions and the audit record are saved together, or none
  of them is. The details are in [account changes](#account-changes).
- **Repeated names:** two technicians can have the same name. Accepted for this increment.
- **Database without the third migration:** accounts can be consulted, but creating or changing one fails and
  saves nothing. The same happens with the three local commands.

#### Idempotency of the creation operations

Future consideration, not approved or implemented. If the response of `POST /users`, `POST /customers` or
`POST /orders` is lost, the client cannot know whether the record was saved, and sending it again can create
another one. A usual solution is a unique key for each attempt, generated by the client and saved by the server
with the record: a repeated key returns the first result. It needs a decision, a change in the API and a
migration.

#### Account changes

Creating a technician, changing an account and `reset-password` use `write_transaction()` in
`app/core/database.py` ([DEC-015](decisions.md#dec-015-locked-transactions-for-account-changes)):

1. Lock the database for writing with `BEGIN IMMEDIATE`. Other writes wait, and reads continue.
2. Check again that the session of the actor is active. If it ended, return 401. The local command has no actor.
3. Read the account, and check the rules.
4. Save the change, delete the sessions and add the audit record.
5. Commit. An error in any step undoes everything.

The first step matters because the Python driver only starts a normal transaction at its first write. Two
administrators could deactivate each other at the same time: both would read that there is another one, and none
would remain. With the lock, the second one waits, and then finds that its session ended.

If the lock cannot be obtained in about five seconds, the response is 503 with `Database busy`, and nothing is
saved. Only `SQLITE_BUSY`, in all its types, is converted
([DEC-015](decisions.md#dec-015-locked-transactions-for-account-changes)). Any other database error is still a
500.

### Web interface

The administrative interface covers the customer, service order and account endpoints above. It is served by
the same application, so its requests have the same origin:

| Address | Content |
|---|---|
| `GET /` | The page, `app/static/index.html`. It is not part of the API documentation |
| `/static` | The files in `app/static/`. Nothing outside that directory is available |

| File | Responsibility |
|---|---|
| `index.html` | Structure of the sign-in form, the three views, their forms and their side panels |
| `css/styles.css` | Approved colors, layout and adaptation to smaller screens |
| `images/servihome-logo.png` | Approved logo |
| `js/main.js` | Entry point and navigation between views |
| `js/session.js` | Sign-in, sign-out, expiry and coordination between tabs |
| `js/customers.js`, `js/orders.js`, `js/users.js` | Content and behavior of each view |
| `js/list.js`, `js/form.js`, `js/panel.js` | Behavior shared by the views: lists, forms, confirmations and side panels |
| `js/api.js` | Requests to the API, and cancellation of old ones |
| `js/text.js` | Spanish labels, dates and error messages |
| `js/dom.js` | Safe creation of page elements |

The design follows the [approved mockup](design/admin-portal-mockup.png), except that the municipality is free
text. The mockup does not include the sign-in form, which uses the same colors and components. The scripts are
standard JavaScript modules, without a build step.

- **Session:** the page has no data until the server confirms the session. When it ends, the data is removed
  and the page is loaded again. A response that arrives later is ignored. The other tabs do the same.
- **Expiry:** when `expires_in` runs out, the interface asks the server, because another tab could have
  extended the session. If the server does not answer, the data is also removed.
- **Without permission:** a 403 from a customer, order or account endpoint is explained in the list, the
  detail or the form. The session continues, the values of the form are kept, and it can be sent again. Only a
  401 ends the session.
- **Failed sign-out:** every tab stays locked, also after reloading, and only offers to sign out again.
- **Signing in and out at the same time:** only one tab can do it at a time. A sign-out waits for a sign-in
  that is being checked in another tab, and also ends its session. A late sign-in never cancels a sign-out
  that is not confirmed.
- **Browser storage:** it only has two marks with fixed values: a sign-out that is not confirmed, and the
  message to show after reloading.
- **Validation:** the interface checks mandatory fields and that the customer ID is an integer. The API
  still decides what is valid, and cleans the text.
- **Registration:** a form is locked while its request is pending, and nothing is retried automatically.
  The values stay in the form if the request fails. When the result is not clear, the message asks the
  user to check the list first, because the record could have been saved.
- **Account actions:** they only depend on the account that is shown, so the interface does not receive the role
  of the user. A technician only has the change of state, and the own account has no actions. The API decides
  which accounts are visible, and checks every change.
- **Own account:** it is recognized by the username in the session. A username is unique and never changes, and
  the technicians have none, so it is always the account whose ID the API protects.
- **Repeated names:** the user number is in the list, the detail and the confirmation.
- **Confirmation:** every change of state or role shows its consequences and the account in the panel before
  sending it. The consequences go first, so a long name cannot hide them. Only a deactivation has a red
  button. "Cancelar" loads the account again. While a change is pending, another one cannot start.
- **Rejected account changes:** the list is loaded again. A 409 has only one message for its three reasons, so
  the interface does not depend on the texts of the API. A 503 says that nothing was saved. The same change
  can be sent again.
- **Unknown result:** after another 5xx, or without a response, the change could have been saved. The only
  action is "Verificar estado", which reads the account and says whether the change is saved. Until that
  works, the change cannot be sent again.
- **Unknown registration of a technician:** the form keeps the name, but it is locked, and its only action is
  "Revisar lista". When the list is loaded again, the user decides whether to register again or not. The
  interface never compares the names, because a repeated name does not prove that the technician was saved.
- **Simultaneous requests:** each list or detail only shows the result of its last request.
- **Security:** data is shown only as text, never as HTML. A content security policy in the page blocks
  external resources and scripts inside the HTML.
- **Dates:** shown in America/Bogota.

Known limitations:

- Text has no maximum length, except usernames and passwords. A very long value is accepted
  ([MQ-13](mvp-scope.md#needed-for-later-increments)).
- It is a local prototype, only for administrators and administrative operators. See the [security
  limitations](#security-limitations).
- Values in a form that was not sent are lost when the session ends. Writing in a form does not extend it.
- Customers and orders cannot be edited or deleted, the name of an account cannot be changed, and lists are
  not divided into pages.
- After reactivating an administrator or operator, the need for a new password is only shown in that result. The
  API does not say later whether it is still pending.
- A verification shows what is saved at that moment. A request that the server is still processing could be
  saved later.
- After an unknown registration, the user decides with the list. The API cannot confirm it, because it has no
  [idempotency](#idempotency-of-the-creation-operations). Loading the page again removes the lock of the form.
- With an unknown result, the forms of customers and orders can be sent again. The message asks the user to
  check the list first.
- Between about 1201 and 1240 pixels wide, with the panel open, a name can be divided inside a word.
- The name of a user is shown complete in the data of the account, but the title of the panel has three lines.
- The order customer selector contains every customer, without a search.
- A value that the interface does not know, such as a future status, is shown without a translation.
- Its [end-to-end tests](test-strategy.md#web-interface-validation) only use Chromium.

### Preliminary directory structure

This structure is preliminary and should evolve as the implementation progresses.

```text
servihome-fsm/
├── app/
│   ├── api/            API layer: HTTP endpoints
│   ├── services/       Service layer: business logic
│   ├── repositories/   Repository layer: database access
│   ├── models/         SQLAlchemy models
│   ├── schemas/        Pydantic schemas
│   ├── core/           Shared application code: database, configuration and security
│   ├── data/           List of weak passwords, with its licenses
│   ├── static/         Frontend: index.html, css/, js/ and images/
│   ├── cli.py          Commands for administrator accounts
│   └── main.py         Application entry point
├── tests/              Unit, integration, database and API tests
├── e2e/                End-to-end tests with a browser
├── migrations/         Alembic environment, with the migrations in versions/
├── alembic.ini         Alembic configuration
├── pytest.ini          Pytest configuration for tests/. e2e/ has its own
├── requirements.txt    Pinned dependencies
├── requirements-e2e.txt  Additional ones for the end-to-end tests
└── docs/               Project documentation, with the approved mockup in design/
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

This is a preliminary **conceptual** model for the MVP, selected in
[DEC-003](decisions.md#dec-003-preliminary-relational-data-model), with the credentials and sessions of
[DEC-011](decisions.md#dec-011-authentication-and-sessions). It defines entities, attributes and
relationships. The [physical implementation](#physical-implementation) is described below.

```mermaid
erDiagram
    customers ||--o{ service_orders : "has"
    users |o--o{ service_orders : "is assigned to"
    service_orders ||--o{ order_history : "has"
    users ||--o{ order_history : "is responsible for"
    users ||--o| user_credentials : "signs in with"
    users ||--o{ user_sessions : "has"

    customers {
        identifier id PK
        text name
        text phone
        text email "optional"
        datetime created_at
        datetime updated_at
    }
    users {
        identifier id PK
        text name
        text role
        boolean is_active
        datetime created_at
        datetime updated_at
    }
    user_credentials {
        identifier user_id PK, FK
        text username UK
        text password_hash
        datetime created_at
        datetime updated_at
    }
    user_sessions {
        identifier id PK
        text token_hash UK
        identifier user_id FK
        datetime created_at
        datetime last_activity_at
        datetime expires_at
    }
    service_orders {
        identifier id PK
        text order_number UK
        identifier customer_id FK
        text customer_name
        text contact_phone
        text contact_email "optional"
        text municipality
        text original_address
        text normalized_address
        text address_complement "optional"
        text service_category
        text description
        text priority
        text status
        identifier technician_id FK "optional"
        date scheduled_date "optional"
        time scheduled_start_time "optional"
        duration estimated_duration "optional"
        text additional_notes "optional"
        text completion_notes "optional until completion"
        datetime created_at
        datetime updated_at
    }
    order_history {
        identifier id PK
        identifier order_id FK
        identifier user_id FK
        text action
        structured previous_values "optional"
        structured new_values "optional"
        text reason "optional"
        datetime created_at
    }
```

### Relationships

| Relationship | Cardinality | Foreign key |
|---|---|---|
| Customer and service orders | One customer has zero or more orders. Each order belongs to one customer | `service_orders.customer_id` |
| Technician and service orders | One user is assigned to zero or more orders. Each order has zero or one assigned technician | `service_orders.technician_id` |
| Service order and history entries | One order has zero or more entries. Each entry belongs to one order | `order_history.order_id` |
| User and history entries | One user is responsible for zero or more entries. Each entry has one responsible user | `order_history.user_id` |
| User and credentials | One user has zero or one credentials. Without them, the user cannot sign in | `user_credentials.user_id` |
| User and sessions | One user has zero or more sessions. Each session belongs to one user | `user_sessions.user_id` |

### Entities

Types are conceptual. "Required" means that the attribute always has a value, and "Optional" means
that it can be empty.

#### customers

Contact records of the people who request services. Customers are not application users and cannot
authenticate.

| Attribute | Type | Nullability | Notes |
|---|---|---|---|
| `id` | Identifier | Required | Primary key |
| `name` | Text | Required | Not assumed to be unique |
| `phone` | Text | Required | Not assumed to be unique |
| `email` | Text | Optional | |
| `created_at` | Date and time | Required | |
| `updated_at` | Date and time | Required | |

#### users

People who use the application.

| Attribute | Type | Nullability | Notes |
|---|---|---|---|
| `id` | Identifier | Required | Primary key |
| `name` | Text | Required | |
| `role` | Text | Required | Preliminary roles are in [FR-011](requirements.md#fr-011-role-based-access-control). The stored values are `administrator`, `administrative_operator` and `field_technician` ([DEC-012](decisions.md#dec-012-role-based-authorization)). The database does not restrict them |
| `is_active` | Boolean | Required | False when the account is deactivated |
| `created_at` | Date and time | Required | |
| `updated_at` | Date and time | Required | |

#### user_credentials

What a user needs to sign in. It is separate from `users`, because not every user can sign in.

| Attribute | Type | Nullability | Notes |
|---|---|---|---|
| `user_id` | Identifier | Required | Primary key, and foreign key to `users` |
| `username` | Text | Required | Unique. 3 to 50 characters, in lowercase |
| `password_hash` | Text | Required | scrypt hash with its parameters and salt. Never the password |
| `created_at` | Date and time | Required | |
| `updated_at` | Date and time | Required | |

#### user_sessions

Open sessions. Those that have ended are deleted the next time that someone signs in.

| Attribute | Type | Nullability | Notes |
|---|---|---|---|
| `id` | Identifier | Required | Primary key |
| `token_hash` | Text | Required | Unique. SHA-256 hash of the token. Never the token |
| `user_id` | Identifier | Required | Foreign key to `users` |
| `created_at` | Date and time | Required | |
| `last_activity_at` | Date and time | Required | Updated once a minute at most |
| `expires_at` | Date and time | Required | 12 hours after signing in |

#### service_orders

Service orders, including the contact information and service address used for each one.

| Attribute | Type | Nullability | Notes |
|---|---|---|---|
| `id` | Identifier | Required | Primary key, for internal use |
| `order_number` | Text | Required | Unique (BR-004). Format `SRV-00001` (DEC-008) |
| `customer_id` | Identifier | Required | Foreign key to `customers` |
| `customer_name` | Text | Required | Preserved for this order |
| `contact_phone` | Text | Required | Preserved for this order |
| `contact_email` | Text | Optional | Preserved for this order |
| `municipality` | Text | Required | Component of address matching (BR-006) |
| `original_address` | Text | Required | As entered (BR-005) |
| `normalized_address` | Text | Required | Component of address matching. Initial normalization in DEC-008. Complete rules TBD (OQ-10) |
| `address_complement` | Text | Optional | Component of address matching, such as an apartment |
| `service_category` | Text | Required | Valid values in DEC-008 |
| `description` | Text | Required | The customer's original problem description (BR-001). Separate from `completion_notes` |
| `priority` | Text | Required | Valid values in DEC-008 |
| `status` | Text | Required | Proposed statuses are in BR-010. New orders are stored as `pending`. The other stored values are TBD |
| `technician_id` | Identifier | Optional | Foreign key to `users`. Empty when no technician is assigned |
| `scheduled_date` | Date | Optional | Needed to confirm an assignment (BR-003). In America/Bogota (DEC-006) |
| `scheduled_start_time` | Time | Optional | Needed to confirm an assignment (BR-003). In America/Bogota (DEC-006) |
| `estimated_duration` | Duration | Optional | Needed to confirm an assignment (BR-003). Stored in minutes, and greater than zero when provided (DEC-006) |
| `additional_notes` | Text | Optional | |
| `completion_notes` | Text | Optional until completion | Description of the work performed. Can be empty during creation and execution, but is required before the order changes to Completed (FR-013, BR-039) |
| `created_at` | Date and time | Required | |
| `updated_at` | Date and time | Required | |

#### order_history

Audit entries for service orders. The history is append-only through the application (BR-047).

| Attribute | Type | Nullability | Notes |
|---|---|---|---|
| `id` | Identifier | Required | Primary key |
| `order_id` | Identifier | Required | Foreign key to `service_orders` |
| `user_id` | Identifier | Required | Foreign key to `users`. The responsible user (BR-045) |
| `action` | Text | Required | Valid values TBD |
| `previous_values` | Structured data | Optional | Recorded where applicable (BR-046). Stored as JSON (DEC-006). Content TBD |
| `new_values` | Structured data | Optional | Recorded where applicable (BR-046). Stored as JSON (DEC-006). Content TBD |
| `reason` | Text | Optional | Needed when a rule requires a justification, such as BR-014 and BR-035 |
| `created_at` | Date and time | Required | Date and time of the action |

#### account_events

Audit records of the changes of accounts, separately from `order_history`. The columns and rules are in
[DEC-013](decisions.md#dec-013-user-account-management). The API and the local commands record every action in
the same transaction as the change.

### Physical implementation

The models are in `app/models/`, and the first migration (`36ea922a0e71`) creates the four tables of DEC-003.
The second one (`6e27a0789fee`) adds `user_credentials` and `user_sessions`, and the third one
(`f03e45b68996`) adds `account_events`. Neither changes the other tables. The approved conventions are in
[DEC-006](decisions.md#dec-006-database-conventions).

| Conceptual type | SQLAlchemy type | Notes |
|---|---|---|
| Identifier | `Integer` | Primary keys are assigned by the database |
| Text | `String` | Without a maximum length |
| Boolean | `Boolean` | |
| Date and time | `UtcDateTime` | Based on `DateTime`. Converts to UTC and rejects values without a time zone |
| Date, Time | `Date`, `Time` | Local values in America/Bogota, without conversion |
| Duration | `Integer` | Minutes. Can be empty, but a provided value must be greater than zero |
| Structured data | `JSON` | Can be empty |

- **Engine and sessions:** `app/core/database.py` creates the engine, enables foreign keys on every
  connection and provides the sessions.
- **Constraints:** primary keys, eight foreign keys, required attributes, the unique `order_number`, `username`
  and `token_hash`, a positive `estimated_duration`, the characters and length of `username`, and the actions of
  `account_events`. Constraints
  have explicit names, so later migrations can change them.
- **Timestamps:** the application sets `created_at`, and changes `updated_at` when a record is modified
  through SQLAlchemy. In a new row, both have the same instant (`insert_time()` in `app/models/base.py`), so
  `updated_at` is never earlier. A provided value is copied to the other field. In a new order, `updated_at` is
  slightly later, because the order number is assigned after the insertion.
  - **Several rows:** use `session.add_all()` or `session.execute(insert(Model), rows)`, where each row has its
    own instant. **`insert(Model).values([...])` with several rows is not supported:** its rows share the first
    generated time, and explicit values are not copied. SQLAlchemy documents this limit of
    `current_parameters`, and the application does not use that form.
  - **Not covered:** statements in plain SQL, which do not use these defaults, and a change made after the
    clock of the computer is set back, which can save an earlier `updated_at`.
  - **Records from before Issue #49:** some have an `updated_at` a few microseconds earlier than `created_at`.
    They are kept without changes. The next change of a record corrects it.
- **Deletions:** the database rejects deleting a record that another one refers to. Nothing is deleted
  in cascade.

The database does not restrict empty text, text length, or the values of `role`, `service_category`,
`priority`, `status` and the `action` of `order_history` (DEC-006). The only index besides those of the
primary keys and the unique attributes is the one of `user_sessions.user_id`.

### Data integrity considerations

Some rules can be expressed as database constraints. Others depend on several records or on business
logic, so the service layer applies them.

| Consideration | Applied by |
|---|---|
| Primary keys, foreign keys, required attributes, unique attributes, a positive `estimated_duration`, the characters and length of `username`, and the actions of `account_events` | Database |
| When an assignment is made, the user must be an active and eligible technician (BR-033). A foreign key only guarantees that the user exists | Service layer |
| A confirmed assignment has a technician, date, start time and estimated duration (BR-003) | Service layer |
| An order cannot change to Completed without `completion_notes` (FR-013, BR-039) | Service layer |
| Duplicate detection compares the service address, the service category and the active status of the order. It does not rely only on customer identity (BR-006, BR-007) | Service layer |
| An order change and its history entry are saved together (NFR-004) | Service and repository layers |
| History entries are only added, never modified or deleted through the application (BR-047) | Service and repository layers |

Historical information is preserved as follows:

- **Customer changes:** each order keeps its own contact information and address. Changing a customer
  record must not silently overwrite them.
- **Deactivated accounts:** the user record is kept with `is_active` set to false, so its orders and
  history entries remain valid (BR-031).
- **Orders:** they cannot be permanently deleted through the application (BR-038).

### Limitations

The model does not include storage for the following information. No tables will be added without
approval.

| Information | Related rules | Status |
|---|---|---|
| Photographs | FR-014, BR-040 | TBD or subject to future MVP prioritization |
| Customer signature | FR-015 | Candidate enhancement, pending final MVP prioritization |
| Notifications | BR-032, BR-043 | TBD or subject to future MVP prioritization |
| Advanced scheduling structures | None | TBD or subject to future MVP prioritization |
| Customer confirmation status and reason for dissatisfaction | FR-015, BR-041 to BR-043 | Candidate enhancement, pending final MVP prioritization |
| Link between a follow-up order and the original | BR-044 | Candidate enhancement, pending final MVP prioritization |

SQLite does not enforce foreign keys unless they are enabled for each connection, and it has no
specific types for dates, times or durations. The [physical implementation](#physical-implementation)
takes this into account.

SQLite migrations are not applied as a single operation. If one fails, part of its changes can remain.

### Outstanding questions

- **Customer confirmation:** where are its status and the reason for dissatisfaction stored? They
  must stay independent of `status` (BR-041).
- **Existing customers:** the operator can search for a customer before registering a new one (FR-018).
  How is the customer selected when an order is created?
- **Customer records:** who can update or delete them? No functional requirement covers this.
- **Address matching:** are `municipality` and `address_complement` also normalized, so that
  different spellings match (OQ-10)?
- **Unassigned orders:** when an assignment is removed, is the scheduling information kept?
- **History content:** what do `previous_values` and `new_values` contain for each action, and are they
  empty when an order is created?
- **Time zone data:** Python on Windows does not include the America/Bogota time zone. Converting
  between it and UTC, for example to show local times, needs the `tzdata` package, which is not approved,
  or another approach. Nothing needs this conversion yet.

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

### Authorization

The approved permissions are in [DEC-012](decisions.md#dec-012-role-based-authorization), pending customer
approval (OQ-06). Only administrators and administrative operators can sign in.

| File | Responsibility |
|---|---|
| `app/services/permissions.py` | Roles, their permissions, which ones can sign in, and which accounts each one can see |
| `app/api/authorization.py` | Permission of each operation, and the check that the routers with data use |

The check includes the one of the session. An operation that is not in the table is rejected for every role.

For the accounts there are two different checks. The permission decides if the role can use the operation (403).
The visibility decides which accounts it can see, and is part of the query (404). A role without a rule of
visibility sees none.

### Authentication and sessions

The decision and its values are in [DEC-011](decisions.md#dec-011-authentication-and-sessions), and the roles
that can sign in, in [DEC-012](decisions.md#dec-012-role-based-authorization).

| File | Responsibility |
|---|---|
| `app/core/config.py` | Local or HTTPS mode |
| `app/core/middleware.py` | Checks of the host, client, origin and proxy headers, and response headers |
| `app/core/security.py` | Password hashes and session tokens |
| `app/api/auth.py`, `app/api/dependencies.py` | Authentication endpoints, and the session that the other ones need |
| `app/services/auth.py`, `app/services/passwords.py` | Accounts and sessions, and the rules for new passwords |
| `app/services/login_limits.py` | Limits for repeated attempts |
| `app/repositories/auth.py` | Queries for credentials and sessions |
| `app/data/` | List of weak passwords, with its origin and licenses. It is not served |
| `app/cli.py` | [Commands](../README.md#manage-administrative-accounts) for administrative accounts |

A request passes these checks in order:

| # | Check | Response |
|---|---|---|
| 1 | It has no proxy headers, and has one valid host | 400 |
| 2 | In local mode, it comes from the same computer | 403 |
| 3 | If it can change data, it has the exact origin of the application | 403 |
| 4 | The JSON can be read | 422 |
| 5 | It has an active session, except in the public endpoints | 401 |
| 6 | The role has the permission of the operation, in the endpoints with data | 403 |
| 7 | The fields are valid | 422 |

**Malformed JSON:** FastAPI reads the body before checking the session. Without a session, a request with JSON
that cannot be read gets 422 instead of 401. It does not reach the services or the database, and only reveals
that the JSON is not valid. Valid JSON with invalid fields gets 401.

**Validation errors:** the usual 422 response repeats what was sent, which could be a password. The `/auth/`
and `/users` endpoints only return `Invalid request`.

**Response headers:** every response, except an unexpected error 500, has `X-Content-Type-Options: nosniff`
and `X-Frame-Options: DENY`. All these except the page and its files also have `Cache-Control: no-store`.

**Database errors:** they do not include the values, so that the log never has a password or token hash.

### Security limitations

- **Local mode without encryption:** it is only for the same computer. Its cookie is not `Secure`.
- **Same access for both administrative roles:** an operator can do the same as an administrator in the
  application, except consulting or changing the accounts that are not of technicians. The other roles cannot
  sign in.
- **Account management:** names cannot be edited, and users
  cannot change their own password. A reactivated administrative account needs `reset-password`. There is no
  second authentication factor. Creating accounts and resetting passwords with local commands is temporary
  ([DEC-013](decisions.md#dec-013-user-account-management)).
- **Account IDs:** they are consecutive, so an operator can notice gaps and suppose that other accounts exist,
  but not whose they are. Accepted for this increment.
- **Loss of access during a request:** only the account changes check the session again before saving. A
  request to register a customer or create an order can still finish if the access ends after it was accepted.
- **Busy database:** only the transactions of the account changes return 503. The other writes, such as
  customers, orders, sign-in and the activity of a session, return 500 and save nothing. The activity is saved
  before an account change, at most once a minute, so that request can also return 500. It is a [deployment
  prerequisite](#deployment-prerequisites).
- **Password reset:** it ends the open sessions, but the account stays
  active. It is not a way to deactivate it.
- **Changes made directly in the database:** a new role or state applies to the next request, but the sessions
  are not deleted. If the account is reactivated, or gets its previous role again, a session that has not
  expired works again. Resetting the password before that deletes them, but only for administrators and
  administrative operators.
- **Changes during a request:** the permission is checked before the operation. If the role changes between
  both, that request can still finish.
- **Access to the computer:** whoever can write in the database or run the commands can create administrators
  and operators, or change their passwords. The database and its backups are not encrypted.
- **Attempt limits:** they are in memory, so they disappear with a restart, and several processes would not
  share them. Users behind the same address share its 20 attempts. In local mode, everyone has the same
  address. Someone with many addresses could fill the 10,000 places, and prevent new sign-ins while it
  continues.
- **Weak passwords:** the list is short and local. A leaked password that is not in it is accepted.
- **No record of access:** successful and failed attempts are not recorded.
- **Server log:** Uvicorn writes the address of each request, which includes the text of the customer
  searches.
- **Failed sign-out:** the data is removed from the browser, but the session continues in the server until it
  is confirmed or it expires.
- **Pages kept by the browser:** this behavior was only [tested with simulated
  events](test-strategy.md#authentication-coverage).

### Deployment prerequisites

The application is not ready to be exposed on a network. HTTPS mode was only tested with simulated requests.
Before any deployment:

1. **Hosting and HTTPS:** approve them, and test the complete application with a real certificate. HTTP
   requests are rejected instead of redirected, and the `Strict-Transport-Security` header is not sent.
2. **Address:** set `SERVIHOME_PUBLIC_ORIGIN` to the exact public address, such as `https://example.com`.
3. **Proxy:** requests with proxy headers are rejected. Using a proxy needs a decision about which one to
   trust, because otherwise every user would seem to have the address of the proxy.
4. **Processes:** use only one, or approve a shared storage for the attempt limits.
5. **Memory:** reserve 256 MiB for two password checks at the same time.
6. **Database:** SQLite is not selected for operational use. Define the file permissions, the protected
   backups and how long they are kept. Return the same controlled response in every endpoint when the database
   is busy, because now some of them return 500, and review the messages of the web interface.
7. **Permissions:** get the customer's approval of the permission matrix (OQ-06). Before giving access to
   technicians, limit it to their own orders. Account deactivation already deletes the sessions.
8. **Monitoring:** decide which access events are recorded, and how personal data is kept out of the logs.
9. **Data:** only fictional data is used until the customer approves the system and its privacy conditions
   (NFR-006).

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
- Hosting and connection security for demonstrations are TBD. See the [deployment
  prerequisites](#deployment-prerequisites). Until then, the application only accepts connections from the
  same computer, so it cannot be reached from mobile devices.
