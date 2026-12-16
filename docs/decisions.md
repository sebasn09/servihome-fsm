# Decisions

Log of approved project and architectural decisions.

## Decision log

| ID | Date | Decision | Approved by |
|---|---|---|---|
| [DEC-001](#dec-001-preliminary-technology-stack) | 2026-12-16 | Preliminary technology stack | Sebastián (Lead Engineer) |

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
