# Project Overview

## Project information

| | |
|---|---|
| **Name** | ServiHome Field Service Management System |
| **Project ID** | PRJ-001 |
| **Repository** | `servihome-fsm` |
| **Led by** | Sebastián Patiño ([@sebasn09](https://github.com/sebasn09)), Project Lead and Lead Engineer |

## Background

The project is based on a simulated customer engagement. The intention is to develop a real,
functional software product for learning and portfolio purposes.

All customer information in this document is fictional.

## How to read this document

Each section on the customer engagement states the source of its content:

| Source | Meaning |
|---|---|
| **Customer statement** | Reported or requested by the customer during initial discovery. It is not an approved requirement. |
| **Preliminary** | Recorded during discovery, but not confirmed as final. |
| **Internal** | Observation, proposal or assumption made by the project team. The customer has not approved it. |

Additional requirements proposed internally after discovery are pending customer approval. They
are documented separately and are not part of this document.

## Customer

*Source: customer statement*

| | |
|---|---|
| **Company** | ServiHome Solutions |
| **Industry** | Residential maintenance and repair services |
| **Business owner** | Carlos Méndez |
| **Administrative operator** | Laura |
| **Total employees** | 12 |
| **Field technicians** | 8 |
| **Average daily service requests** | 20–35 |

## Current operational workflow

*Source: customer statement*

1. Customers request services through WhatsApp, telephone calls and email.
2. Laura manually registers service requests in Excel.
3. Laura assigns orders to technicians and coordinates their schedules.
4. Technicians communicate service updates through WhatsApp.
5. Laura manually updates service statuses in Excel.

Monthly reports are also generated to review technician activity.

### Service statuses

*Source: customer statement, recorded later by the Lead Engineer*

The customer described seven statuses: Pending, Assigned, On the way, In progress, Completed, Canceled and
Rescheduled. The team proposes to remove Rescheduled, and the customer has not approved it
([BQ-12](business-rules.md#open-questions)).

## Problem statement

*Source: customer statement*

- Different members of the same household submit duplicate service requests.
- Address formatting is inconsistent.
- Service requests are occasionally lost.
- Technicians are dispatched incorrectly.
- Visibility into service status is limited.
- Customers frequently call to request updates.
- The operation depends excessively on the administrative operator.
- Coordination is manual and time-consuming.

## Existing data

*Source: customer statement*

- Approximately 8,400 historical records have accumulated over three years.
- Some historical records have missing phone numbers.
- Addresses are not consistently formatted.
- Excel cell colors are used to identify urgent and pending services.
- The customer is concerned about losing historical information during migration.

## Goals

### Project goals

*Source: internal*

- Develop a real, functional software product.
- Serve as a learning and portfolio project.

### Customer priorities

*Source: customer statement*

| Priority | Item |
|---|---|
| High | Prevent duplicate service orders |
| High | Centralize service orders |
| High | Provide visibility into current service statuses |
| Medium | Automate incoming WhatsApp requests |
| Medium | Generate monthly reports |
| Low | Migrate historical records |

Measurable success criteria: TBD

## Customer expectations

*Source: customer statement*

- Keep the solution simple and easy to use.
- Avoid replacing Laura's role.
- Avoid purchasing additional mobile devices.
- Introduce changes gradually.
- Preserve access to historical information.

## Scope

The preliminary MVP scope is approved internally
([DEC-004](decisions.md#dec-004-preliminary-mvp-scope)) and described in [mvp-scope.md](mvp-scope.md). The final
scope is TBD until the customer approves it (OQ-26).

### Initial customer-requested MVP

*Source: customer statement*

- Manual service order creation.
- Possible duplicate detection and warnings.
- Technician assignment.
- Service status tracking.
- Excel export.
- Mobile-friendly access for field technicians.

### Customer-confirmed exclusions

*Source: customer statement*

- WhatsApp integration is excluded from the initial prototype and postponed to a second phase.
  The customer agreed to this during the discovery meeting: "For now, we can leave WhatsApp
  integration for a second stage."

### Preliminary exclusions

*Source: preliminary*

The customer has not explicitly confirmed these exclusions.

- Artificial intelligence integration.
- Native mobile applications.
- Full historical data migration.

### Prototype evaluation

*Source: customer statement*

The customer is willing to evaluate a prototype using fictional data with Laura and two field
technicians.

## Users and stakeholders

*Source: customer statement*

| Stakeholder | Current involvement |
|---|---|
| Carlos Méndez | Business owner |
| Laura | Administrative operator: registers requests, assigns orders, coordinates schedules and updates statuses |
| Field technicians (8) | Receive assigned orders and communicate service updates |
| ServiHome Solutions' customers | Request services and ask for status updates |

System user roles: Administrator, Administrative operator and Field technician. Their permissions are
preliminary, pending customer approval ([matrix](business-rules.md#permission-matrix)).

## Project team

| Member | Role | Responsibilities |
|---|---|---|
| Sebastián | Lead Engineer | Requirements, technical decisions, implementation and validation |
| ChatGPT | Solutions Architect | Architecture, research and technical guidance |
| Claude | Software Developer | Implementation, refactoring and documentation |

## Constraints and assumptions

### Constraints

- Budget: TBD
- Timeline: TBD
- Other constraints: TBD

The [customer expectations](#customer-expectations) have not been confirmed as formal
constraints.

### Assumptions

No assumptions have been approved.

## Open questions

### Identified during discovery

| Topic | Answer |
|---|---|
| Current financial impact of duplicate orders | TBD |
| Time spent on manual administrative tasks | TBD |
| Available project budget | TBD |
| Desired implementation timeline | TBD |
| Historical Excel data quality | TBD |
| Measurable MVP success criteria | TBD |
| Final approval of additional MVP functionality | TBD |

### Raised while documenting the findings

*Source: internal*

| Question | Why it matters | Answer |
|---|---|---|
| What do the 8,400 historical records cover, and how many days per year does the company operate? | The record count over three years appears low compared with the reported 20–35 daily requests. Neither the coverage of the records nor the operating days are known, so the difference is unexplained. | TBD |
| How should access to historical information be preserved? | The customer expects to keep access, but migration is low priority and full migration is preliminarily excluded. | TBD |
| Does the customer agree to the remaining preliminary exclusions? | Only the postponement of WhatsApp integration has been explicitly confirmed. | TBD |
| Are monthly reports part of the MVP? | They are a medium customer priority, but appear in neither the requested MVP nor the exclusions. | TBD |

## Milestones

TBD

## Glossary

TBD
