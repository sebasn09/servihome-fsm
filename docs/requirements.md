# Requirements

**Status:** Functional and non-functional requirements are documented as preliminary proposals,
pending customer approval.

Only requirements provided or approved by the team belong here. Rules the system must enforce
are kept in [business-rules.md](business-rules.md).

## How to read this document

**Source** states where a requirement comes from:

| Source | Meaning |
|---|---|
| **Customer discovery** | Requested by the customer during discovery. This is not a formal approval. |
| **Internal** | Proposed or decided by the project team. The customer has not approved it. |
| **Mixed** | The customer requested the capability, and the team proposed some of its details. |

**Priority** is TBD unless marked "High (preliminary)". FR-003, FR-006 and FR-007 have that mark
because they directly address a high
[customer priority](project-overview.md#customer-priorities). FR-016 and FR-017 have it because the
Lead Engineer proposed it. The customer has not approved the priority of any requirement.

**Acceptance criteria** marked *(pending)* depend on the referenced open question and may change.

**Administrative users** are the Administrator and the Administrative operator
(see [FR-011](#fr-011-role-based-access-control)).

## Functional requirements

| ID | Requirement | Priority | Source | Status |
|---|---|---|---|---|
| [FR-001](#fr-001-service-order-creation) | Service order creation | TBD | Customer discovery | Pending customer approval |
| [FR-002](#fr-002-mandatory-field-validation) | Mandatory field validation | TBD | Internal | Pending customer approval |
| [FR-003](#fr-003-duplicate-order-detection) | Duplicate order detection | High (preliminary) | Mixed | Pending customer approval |
| [FR-004](#fr-004-unique-service-order-identifier) | Unique service order identifier | TBD | Internal | Pending customer approval |
| [FR-005](#fr-005-technician-assignment) | Technician assignment | TBD | Customer discovery | Pending customer approval |
| [FR-006](#fr-006-service-status-management) | Service status management | High (preliminary) | Customer discovery | Pending customer approval |
| [FR-007](#fr-007-administrative-portal) | Administrative portal | High (preliminary) | Internal | Pending customer approval |
| [FR-008](#fr-008-mobile-friendly-technician-portal) | Mobile-friendly technician portal | TBD | Mixed | Pending customer approval |
| [FR-009](#fr-009-excel-export) | Excel export | TBD | Customer discovery | Pending customer approval |
| [FR-010](#fr-010-technician-availability-validation) | Technician availability validation | TBD | Internal | Pending customer approval |
| [FR-011](#fr-011-role-based-access-control) | Role-based access control | TBD | Internal | Pending customer approval |
| [FR-012](#fr-012-order-modification-history) | Order modification history | TBD | Internal | Pending customer approval |
| [FR-013](#fr-013-service-completion-notes) | Service completion notes | TBD | Internal | Pending customer approval |
| [FR-014](#fr-014-photographic-evidence) | Photographic evidence | TBD | Internal | Pending customer approval |
| [FR-015](#fr-015-customer-confirmation) | Customer confirmation | TBD | Internal | Pending customer approval |
| [FR-016](#fr-016-user-authentication-and-account-management) | User authentication and account management | High (preliminary) | Internal | Pending customer approval |
| [FR-017](#fr-017-service-order-management) | Service order management | High (preliminary) | Internal | Pending customer approval |
| [FR-018](#fr-018-customer-registration-and-lookup) | Customer registration and lookup | TBD | Internal | Pending customer approval |

### FR-001: Service order creation

| | |
|---|---|
| **Source** | Customer discovery |
| **Traceability** | [Requested MVP](project-overview.md#initial-customer-requested-mvp): manual service order creation |
| **Priority** | TBD |
| **Approval status** | Customer-requested, pending formal customer approval |
| **Related requirements** | FR-002, FR-003, FR-004, FR-011 |
| **Open questions** | OQ-11, OQ-12 |

**Description:** Authorized administrative users can manually create service orders containing
customer information, service details, address, priority and scheduling information.

**Acceptance criteria:**

- **AC-001-1:** An administrative user can create an order with customer information, service
  details, address, priority and scheduling information.
- **AC-001-2:** When the created order is opened, it shows the information that was entered.
- **AC-001-3:** A user without administrative permissions cannot create an order.

### FR-002: Mandatory field validation

| | |
|---|---|
| **Source** | Internal engineering proposal |
| **Traceability** | Supports FR-001 |
| **Priority** | TBD |
| **Approval status** | Internal proposal, pending customer approval |
| **Related requirements** | FR-001 |
| **Open questions** | OQ-01 |

**Description:** The system validates required information before creating a service order and
informs the operator when mandatory information is missing or invalid. Scheduling information is optional when
an order is created (BR-002). The fields and values used in the initial increment are in
[DEC-008](decisions.md#dec-008-service-order-creation), pending customer approval. Requests with fields that
are not part of the creation contract are also rejected.

**Acceptance criteria:**

- **AC-002-1** *(pending OQ-01)*: If a mandatory field is missing, the order is not created and
  the operator is told which field is missing.
- **AC-002-2** *(pending OQ-01)*: If a mandatory field is invalid, the order is not created and
  the operator is told which field is invalid.
- **AC-002-3** *(pending OQ-01)*: When all mandatory fields are present and valid, this validation
  does not prevent creation.

### FR-003: Duplicate order detection

| | |
|---|---|
| **Source** | Customer discovery and internal engineering decisions |
| **Traceability** | [Requested MVP](project-overview.md#initial-customer-requested-mvp): possible duplicate detection and warnings. [Customer priority](project-overview.md#customer-priorities): prevent duplicate service orders |
| **Priority** | High (preliminary) |
| **Approval status** | Capability customer-requested. Detailed detection rules are internal, pending customer approval |
| **Related requirements** | FR-001, FR-006, FR-017 |
| **Open questions** | OQ-02, OQ-10, OQ-11, OQ-20, OQ-27 |

**Description:** The system detects potentially duplicated service orders and warns the operator,
who makes the final decision.

Preliminary detection conditions, which must all be met
([IED-01](#internal-engineering-decisions)):

- The normalized addresses match.
- The service categories match.
- The existing order is still active. Completed and canceled orders are excluded
  ([IED-02](#internal-engineering-decisions)). Pending, Assigned, On the way and In progress are active
  (BR-007).

The address has three components: municipality, normalized primary address and complement. A missing
complement can also cause a warning (BR-006, BR-007), but when is TBD (BQ-02).

Common Colombian address variations are normalized using `Cll` for Calle and `Cr` for Carrera.

**Acceptance criteria:**

- **AC-003-1** *(pending OQ-02)*: When a new order meets all the detection conditions against an
  existing order, the operator is warned before the new order is created.
- **AC-003-2:** When all three detection conditions are met, different customer names do not prevent
  the warning.
- **AC-003-3:** A completed or canceled order does not trigger the warning by itself. Other matching
  active orders can still trigger it.
- **AC-003-4** *(pending OQ-10)*: Addresses that differ only in the use of "Calle" or `Cll`, or of
  "Carrera" or `Cr`, are treated as matching.
- **AC-003-5:** Both the original address, as entered, and the normalized address are preserved.
- **AC-003-6:** If the operator cancels the registration after a warning, no order is created.
- **AC-003-7:** If the operator proceeds after a warning, the order is created. A potential
  duplicate alone never blocks creation.

### FR-004: Unique service order identifier

| | |
|---|---|
| **Source** | Internal engineering proposal |
| **Traceability** | Supports FR-001 |
| **Priority** | TBD |
| **Approval status** | Internal proposal, pending customer approval |
| **Related requirements** | FR-001 |
| **Open questions** | OQ-03 |

**Description:** The system assigns a unique identifier to each successfully created service order.
The format approved internally is `SRV-00001`, with a minimum of five digits
([DEC-008](decisions.md#dec-008-service-order-creation)). It is pending customer approval.

**Acceptance criteria:**

- **AC-004-1:** Every successfully created order has an identifier assigned by the system.
- **AC-004-2:** No two orders have the same identifier, including orders created at the same time.
- **AC-004-3** *(pending OQ-03)*: Identifiers follow the approved format.

### FR-005: Technician assignment

| | |
|---|---|
| **Source** | Customer discovery |
| **Traceability** | [Requested MVP](project-overview.md#initial-customer-requested-mvp): technician assignment. [Problem](project-overview.md#problem-statement): incorrect technician dispatches |
| **Priority** | TBD |
| **Approval status** | Customer-requested, pending formal customer approval |
| **Related requirements** | FR-001, FR-006, FR-008, FR-010, FR-011, FR-017 |
| **Open questions** | OQ-04, OQ-12, OQ-28, OQ-31 |

**Description:** Authorized administrative users can assign and reassign service orders to field
technicians.

**Acceptance criteria:**

- **AC-005-1:** An administrative user can assign an order to a field technician.
- **AC-005-2:** An administrative user can reassign an order to a different field technician.
- **AC-005-3:** After an assignment or reassignment, the order shows the current technician.
- **AC-005-4:** A field technician cannot assign or reassign orders.

### FR-006: Service status management

| | |
|---|---|
| **Source** | Customer discovery |
| **Traceability** | [Requested MVP](project-overview.md#initial-customer-requested-mvp): service status tracking. [Customer priority](project-overview.md#customer-priorities): provide visibility into current service statuses. The [status list](project-overview.md#service-statuses) comes from the original customer conversation (OQ-19) |
| **Priority** | High (preliminary) |
| **Approval status** | Customer-requested, pending formal customer approval |
| **Related requirements** | FR-003, FR-007, FR-008, FR-011, FR-012, FR-013, FR-014, FR-015, FR-017 |
| **Open questions** | OQ-04, OQ-14, OQ-19, OQ-25, OQ-32 |

**Description:** Authorized users can consult and update service order statuses. The statuses are:

- Pending
- Assigned
- On the way
- In progress
- Completed
- Canceled
- Rescheduled

This is the list that the customer described. The team proposes to remove Rescheduled, because rescheduling is
an event and not a status (BR-010, BR-015). The customer has not approved it (BQ-12). The proposed transitions
are in [business-rules.md](business-rules.md#transition-matrix).

**Acceptance criteria:**

- **AC-006-1:** An authorized user can consult the current status of an order.
- **AC-006-2** *(pending OQ-14)*: An authorized user can update the status of an order.
- **AC-006-3** *(pending OQ-32)*: An order can only have one of the listed statuses.
- **AC-006-4:** After an update, users with access to the order see the new status when they
  consult it.
- **AC-006-5** *(pending OQ-04)*: Status transitions that are not allowed are rejected.

### FR-007: Administrative portal

| | |
|---|---|
| **Source** | Internal: preliminary solution proposal addressing customer needs |
| **Traceability** | [Customer priorities](project-overview.md#customer-priorities): centralize service orders, provide visibility into current service statuses |
| **Priority** | High (preliminary) |
| **Approval status** | Internal proposal, pending customer approval |
| **Related requirements** | FR-001, FR-005, FR-006, FR-011, FR-015 |
| **Open questions** | OQ-22, OQ-25 |

**Description:** Authorized administrative users can access centralized service order information,
including assigned technicians, current statuses and service details.

**Acceptance criteria:**

- **AC-007-1:** An administrative user can access all service orders from one place.
- **AC-007-2:** For each order, the user can see the assigned technician, if any, the current
  status and the service details.
- **AC-007-3:** A field technician cannot access the administrative portal.

### FR-008: Mobile-friendly technician portal

| | |
|---|---|
| **Source** | Customer discovery and internal engineering proposal |
| **Traceability** | [Requested MVP](project-overview.md#initial-customer-requested-mvp): mobile-friendly access for field technicians. [Expectation](project-overview.md#customer-expectations): avoid purchasing additional mobile devices |
| **Priority** | TBD |
| **Approval status** | Mobile-friendly access customer-requested. Solution details are internal, pending customer approval |
| **Related requirements** | FR-005, FR-006, FR-011, FR-013, FR-014, FR-015, FR-016 |
| **Open questions** | OQ-09, OQ-14, OQ-17, OQ-28 |

**Description:** Field technicians can access their assigned service orders from mobile devices,
update service statuses and record service information. They only have access to their own assigned
orders, and lose access to an order when it is reassigned to another technician
([IED-04](#internal-engineering-decisions)). Exceptions for historical access, if required, are TBD.

A mobile-responsive web interface is a preliminary technical proposal, not an approved decision.
Native mobile applications are not confirmed as part of the MVP.

**Acceptance criteria:**

- **AC-008-1:** A technician can consult their assigned orders from a mobile device.
- **AC-008-2** *(pending OQ-14)*: A technician can update the status of an assigned order from a
  mobile device.
- **AC-008-3** *(pending OQ-17)*: A technician can record service information on an assigned order
  from a mobile device.
- **AC-008-4:** A technician cannot consult or update an order assigned to another technician or
  not assigned to anyone.
- **AC-008-5** *(pending OQ-28)*: After an order is reassigned, the previous technician no longer has access
  to it.

### FR-009: Excel export

| | |
|---|---|
| **Source** | Customer discovery |
| **Traceability** | [Requested MVP](project-overview.md#initial-customer-requested-mvp): Excel export |
| **Priority** | TBD |
| **Approval status** | Customer-requested, pending formal customer approval |
| **Related requirements** | FR-007, FR-011 |
| **Open questions** | OQ-16 |

**Description:** Authorized administrative users can export service order records to an
Excel-compatible format. This requirement does not imply historical data migration or monthly
reporting.

**Acceptance criteria:**

- **AC-009-1:** An administrative user can export service order records to a file that opens in
  Excel.
- **AC-009-2** *(pending OQ-16)*: The exported values match the records in the system at the time
  of the export.
- **AC-009-3:** A field technician cannot export service order records.

### FR-010: Technician availability validation

| | |
|---|---|
| **Source** | Internal engineering decision |
| **Traceability** | [Problems](project-overview.md#problem-statement): incorrect technician dispatches, manual and time-consuming coordination |
| **Priority** | TBD |
| **Approval status** | Internal decision, pending customer approval |
| **Related requirements** | FR-001, FR-005, FR-017 |
| **Open questions** | OQ-05, OQ-12, OQ-13, OQ-20 |

**Description:** The system validates potential scheduling conflicts using the scheduled date,
start time and estimated service duration. It notifies the operator when a proposed assignment
overlaps with an existing active assignment of the same technician.

A conflict prevents the assignment, without an override, and consecutive intervals are allowed (BR-020 to
BR-022). These rules are internal, pending customer approval.

Route optimization and travel time calculations are not included in the preliminary proposal.

**Acceptance criteria:**

- **AC-010-1** *(pending OQ-13)*: When a proposed assignment overlaps with an active assignment of
  the same technician, the operator is notified.
- **AC-010-2:** When there is no overlap, no conflict is reported.
- **AC-010-3:** An overlap with an assignment of a different technician is not reported as a
  conflict.
- **AC-010-4:** The validation also applies to reassignments.
- **AC-010-5** *(pending customer approval of BR-021)*: After a conflict is notified, the assignment is
  prevented.

### FR-011: Role-based access control

| | |
|---|---|
| **Source** | Internal engineering decision |
| **Traceability** | [Users and stakeholders](project-overview.md#users-and-stakeholders): system user roles and permissions are TBD |
| **Priority** | TBD |
| **Approval status** | Internal decision, pending customer approval |
| **Related requirements** | All requirements that restrict access by role, including FR-016 and FR-017 |
| **Open questions** | OQ-06, OQ-20, OQ-21, OQ-33 |

**Description:** The system supports three preliminary user roles:

| Role | User | Preliminary access |
|---|---|---|
| Administrator | Carlos | Administrative permissions |
| Administrative operator | Laura | Administrative permissions. The same as the Administrator's for customers and orders, but fewer for account management (BR-027, BR-028). Pending customer approval |
| Field technician | Field technicians | Access to and updates of their own assigned orders only |

The separate Administrator and Administrative operator roles are intentional.

The permissions of the six implemented operations with customers and orders are approved internally in
[DEC-012](decisions.md#dec-012-role-based-authorization). The complete preliminary matrix is in
[business-rules.md](business-rules.md#permission-matrix).

Permission enforcement must not depend exclusively on the user interface. The final permission matrix is TBD
(OQ-06).

**Acceptance criteria:**

- **AC-011-1:** Each user's access is determined by one of the three roles.
- **AC-011-2:** A field technician can only access and update their own assigned orders.
- **AC-011-3:** An action that a role does not permit is rejected even when it is attempted without
  using the user interface.
- **AC-011-4** *(pending OQ-06)*: Each role can perform exactly the actions in the approved
  permission matrix, including any restriction on permanent order deletion.

### FR-012: Order modification history

| | |
|---|---|
| **Source** | Internal engineering proposal |
| **Traceability** | No direct customer request recorded |
| **Priority** | TBD |
| **Approval status** | Internal proposal, pending customer approval |
| **Related requirements** | FR-005, FR-006, FR-011, FR-016, FR-017 |
| **Open questions** | OQ-15, OQ-33 |

**Description:** The system maintains a history of relevant service order modifications, including
the responsible user, date, time and changes performed.

**Acceptance criteria:**

- **AC-012-1** *(pending OQ-15)*: Each relevant modification adds an entry to the order's history.
- **AC-012-2:** Each entry records the responsible user, date, time and changes performed.
- **AC-012-3:** Later modifications do not remove earlier entries.

### FR-013: Service completion notes

| | |
|---|---|
| **Source** | Internal engineering proposal |
| **Traceability** | No direct customer request recorded |
| **Priority** | TBD |
| **Approval status** | Internal proposal, pending customer approval |
| **Related requirements** | FR-006, FR-008, FR-014, FR-015 |
| **Open questions** | OQ-14 |

**Description:** Technicians must provide a description of the work performed before completing a
service order.

**Acceptance criteria:**

- **AC-013-1:** A technician cannot complete an order without a description of the work performed.
- **AC-013-2:** When a description is provided and the other completion requirements are met, the
  technician can complete the order.
- **AC-013-3:** The description is kept with the order and is visible to administrative users.

### FR-014: Photographic evidence

| | |
|---|---|
| **Source** | Internal engineering proposal |
| **Traceability** | No direct customer request recorded |
| **Priority** | TBD |
| **Approval status** | Internal proposal, pending customer approval |
| **Related requirements** | FR-006, FR-008, FR-013, FR-015 |
| **Open questions** | OQ-07, OQ-14 |

**Description:** Technicians can attach photographic evidence of the completed service. At least
one photograph is proposed as a completion requirement. Exceptions, supported file formats and
storage limits are TBD.

**Acceptance criteria:**

- **AC-014-1:** A technician can attach one or more photographs to an assigned order.
- **AC-014-2:** Attached photographs are kept with the order and are visible to administrative
  users.
- **AC-014-3** *(pending OQ-07)*: A technician cannot complete an order without at least one
  photograph, except in approved cases.
- **AC-014-4** *(pending OQ-07)*: Files that exceed the approved limits or use an unsupported format
  are rejected, and the technician is told why.

### FR-015: Customer confirmation

| | |
|---|---|
| **Source** | Internal engineering decision |
| **Traceability** | No direct customer request recorded |
| **Priority** | TBD |
| **Approval status** | Internal decision, pending customer approval |
| **Related requirements** | FR-006, FR-007, FR-008, FR-013, FR-014 |
| **Open questions** | OQ-08, OQ-18, OQ-20 |

**Description:** Technicians can record customer acknowledgment through a handwritten signature
captured on screen. Service completion and customer confirmation are separate concepts: a missing
signature does not prevent technical completion, and customer confirmation is independent of the
service order status ([IED-03](#internal-engineering-decisions)).

If the customer is unavailable to sign:

- The technician can complete the technical work when the other completion requirements are met.
- Customer confirmation stays pending.
- Pending confirmations are visible to administrative users for follow-up.

The confirmation mechanism, exception handling and any legal requirements are pending customer
approval.

**Acceptance criteria:**

- **AC-015-1** *(pending OQ-08)*: A technician can capture a customer's handwritten signature on
  screen, and it is kept with the order.
- **AC-015-2:** When the other completion requirements are met, a technician can complete an order
  without a signature.
- **AC-015-3:** An order completed without a signature shows its customer confirmation as pending.
- **AC-015-4:** Administrative users can identify the orders with pending customer confirmation.
- **AC-015-5:** When a signature is recorded, the customer confirmation is no longer pending.

### FR-016: User authentication and account management

| | |
|---|---|
| **Source** | Internal engineering proposal identified during requirements gap analysis |
| **Traceability** | Addresses OQ-24. No direct customer request recorded |
| **Priority** | High (preliminary) |
| **Approval status** | Approved by the Lead Engineer as an internal MVP proposal, pending customer approval |
| **Related requirements** | FR-008, FR-011, FR-012 |
| **Open questions** | OQ-06, OQ-29, OQ-31, OQ-33 |

**Description:** Registered users can authenticate and sign out, and each authenticated user is
associated with their assigned role. Authorized administrative users can create, manage and
deactivate user accounts. Unauthenticated users cannot access protected functionality, and
deactivated accounts cannot access the system.

The authentication and account recovery mechanisms are defined internally in
[DEC-011](decisions.md#dec-011-authentication-and-sessions) and
[DEC-012](decisions.md#dec-012-role-based-authorization), only for administrators and administrative
operators. Who can manage each account is defined internally in
[DEC-013](decisions.md#dec-013-user-account-management) and BR-027 to BR-033. It also defines the
credentials after a reactivation, and the record of account changes. For now, only
consulting accounts and creating technicians are implemented, in the API.

**Acceptance criteria:**

- **AC-016-1** *(pending OQ-29)*: A registered user with an active account can authenticate
  with valid credentials.
- **AC-016-2** *(pending OQ-29)*: A person who is not a registered user cannot authenticate.
- **AC-016-3:** After signing out, the user must authenticate again to access protected
  functionality.
- **AC-016-4:** Attempts to access protected functionality without authentication are rejected.
- **AC-016-5** *(pending OQ-06)*: An authorized administrative user can create, manage and
  deactivate user accounts.
- **AC-016-6** *(pending OQ-06)*: A user without account management permissions cannot create,
  manage or deactivate user accounts.
- **AC-016-7:** A deactivated account cannot authenticate or access protected functionality.
- **AC-016-8:** An authenticated user has the access defined for their assigned role.
- **AC-016-9** *(pending OQ-29)*: An authentication attempt with invalid credentials is rejected,
  even when the account exists and is active.

### FR-017: Service order management

| | |
|---|---|
| **Source** | Internal engineering proposal identified during requirements gap analysis |
| **Traceability** | Addresses OQ-23. No direct customer request recorded |
| **Priority** | High (preliminary) |
| **Approval status** | Approved by the Lead Engineer as an internal MVP proposal, pending customer approval |
| **Related requirements** | FR-003, FR-005, FR-006, FR-010, FR-011, FR-012 |
| **Open questions** | OQ-04, OQ-05, OQ-06, OQ-27, OQ-30, OQ-32, OQ-33 |

**Description:** Authorized users can edit, cancel and reschedule existing service orders. Order
history is preserved when modifications occur, relevant duplicate detection and scheduling rules
are reevaluated when applicable, and role-based permissions are enforced for each operation.

The preliminary [modification policy](business-rules.md#modification-policy) is internal, pending customer
approval. Its open details are in OQ-30.

**Acceptance criteria:**

- **AC-017-1** *(pending OQ-30)*: An authorized user can edit an existing order, and the order then
  shows the updated information.
- **AC-017-2** *(pending OQ-30)*: An authorized user can cancel an order, and its status becomes
  Canceled.
- **AC-017-3** *(pending OQ-04)*: An authorized user can reschedule an order, and the order then
  shows the new scheduling information.
- **AC-017-4:** Editing, canceling or rescheduling an order adds an entry to its history, and
  earlier entries are preserved.
- **AC-017-5** *(pending OQ-27, OQ-30)*: When an edit makes an order meet the duplicate detection
  conditions against another order, the operator is warned.
- **AC-017-6** *(pending OQ-05, OQ-30)*: When a modification makes an assigned order overlap with
  another active assignment of the same technician, the operator is notified.
- **AC-017-7** *(pending OQ-06)*: If a user without permission for an operation attempts it, the
  operation is rejected and the order does not change.

### FR-018: Customer registration and lookup

| | |
|---|---|
| **Source** | Internal engineering proposal |
| **Traceability** | Supports FR-001. Defined by [MQ-01](mvp-scope.md#resolved-internally). No direct customer request recorded |
| **Priority** | TBD |
| **Approval status** | Approved by the Lead Engineer internally, pending customer approval |
| **Related requirements** | FR-001, FR-011 |
| **Open questions** | OQ-06, OQ-34 |

**Description:** Customers can be registered, listed, searched and retrieved by ID. The name and phone
number are mandatory, and the email is optional. Names and phone numbers are not unique, and customers
are never merged automatically.

Editing and deleting customers are not included. Administrators and administrative operators can use this
functionality, and field technicians cannot ([DEC-012](decisions.md#dec-012-role-based-authorization)). Customer
approval is pending (OQ-06).

**Acceptance criteria:**

- **AC-018-1:** A customer can be registered with a name and a phone number. An email that is missing or
  only contains spaces is recorded as having no email.
- **AC-018-2:** If the name or the phone number is missing or only contains spaces, the customer is not
  registered and the missing field is identified.
- **AC-018-3:** The registered customers can be listed, in order of registration.
- **AC-018-4:** Customers can be searched by part of their name or phone number. An empty search shows
  every customer.
- **AC-018-5:** A customer can be retrieved by ID. An ID that does not exist is reported as not found.
- **AC-018-6:** Customers with the same name or phone number are registered separately, and existing
  customers do not change.

## Non-functional requirements

All six requirements are approved internally as preliminary MVP proposals, pending customer
approval. Their priorities are TBD. Criteria marked *(pending)* depend on the items listed under
"Still TBD".

| ID | Requirement | Priority | Source | Status |
|---|---|---|---|---|
| [NFR-001](#nfr-001-security) | Security | TBD | Internal | Pending customer approval |
| [NFR-002](#nfr-002-performance) | Performance | TBD | Internal | Pending customer approval |
| [NFR-003](#nfr-003-usability) | Usability | TBD | Internal | Pending customer approval |
| [NFR-004](#nfr-004-reliability) | Reliability | TBD | Internal | Pending customer approval |
| [NFR-005](#nfr-005-maintainability) | Maintainability | TBD | Internal | Pending customer approval |
| [NFR-006](#nfr-006-privacy) | Privacy | TBD | Internal | Pending customer approval |

### NFR-001: Security

| | |
|---|---|
| **Source and approval** | Internal proposal, approved internally as a preliminary MVP proposal. Pending customer approval |
| **Dependencies** | FR-011, FR-016, BR-024 to BR-026, BR-030 |
| **Assumptions** | None |
| **Still TBD** | Final permission matrix (OQ-06). Customer approval of the authentication mechanisms (OQ-29) |

**Description:** User credentials, sessions and service order information are protected. Access
permissions are enforced independently of the user interface. Passwords are not stored in plaintext,
and credentials and secrets are not exposed in the repository.

**Acceptance criteria:**

- **AC-N001-1:** No password is stored in plaintext.
- **AC-N001-2:** The repository, including its history, contains no credentials or secrets.
- **AC-N001-3:** Requests for service order information are rejected when the user has no valid
  session or no permission, even when they are made without using the user interface.
- **AC-N001-4:** A session can no longer be used after the user signs out or the account is
  deactivated.

### NFR-002: Performance

| | |
|---|---|
| **Source and approval** | Internal proposal, approved internally as a preliminary MVP proposal. Pending customer approval |
| **Dependencies** | FR-001, FR-005, FR-006, FR-007, FR-017 |
| **Assumptions** | Ten concurrent users is a test workload, not a measured customer need |
| **Still TBD** | Test environment, dataset and measurement methodology, including which operations are "typical" |

**Description:** Typical service order operations have a target response time under two seconds with
a test workload of ten concurrent users. This is a preliminary engineering target.

**Acceptance criteria:**

- **AC-N002-1** *(pending)*: With ten concurrent users, the measured response time of typical service
  order operations is under two seconds.
- **AC-N002-2:** The test results state the environment, dataset and methodology used.

### NFR-003: Usability

| | |
|---|---|
| **Source and approval** | Internal proposal, approved internally as a preliminary MVP proposal. Pending customer approval |
| **Dependencies** | FR-007, FR-008 |
| **Assumptions** | Users have a browser and connectivity to the application server. Internet access is not necessarily required for local development or local network demonstrations |
| **Still TBD** | Customer approval of a mobile-responsive web interface (OQ-09). Supported browsers. List of critical workflows |

**Description:** The interface is responsive and accessible from desktop and mobile browsers, without
installing additional software. Critical workflows remain usable on mobile devices.

**Acceptance criteria:**

- **AC-N003-1** *(pending)*: The system can be used from the supported desktop and mobile browsers
  without installing additional software.
- **AC-N003-2** *(pending)*: Each critical workflow can be completed from a mobile device.

### NFR-004: Reliability

| | |
|---|---|
| **Source and approval** | Internal proposal, approved internally as a preliminary MVP proposal. Pending customer approval |
| **Dependencies** | FR-001, FR-006, FR-012, FR-017, BR-045, BR-046 |
| **Assumptions** | None |
| **Still TBD** | None |

**Description:** Data consistency is preserved when operations fail. Failed operations do not leave
partially saved or inconsistent service order records.

**Acceptance criteria:**

- **AC-N004-1:** If creating an order fails, no partial order is saved.
- **AC-N004-2:** If modifying an order fails, the order keeps its previous values, and its history
  does not show the failed modification as completed.

### NFR-005: Maintainability

| | |
|---|---|
| **Source and approval** | Internal proposal, approved internally as a preliminary MVP proposal. Pending customer approval |
| **Dependencies** | [architecture.md](architecture.md), [test-strategy.md](test-strategy.md) |
| **Assumptions** | None |
| **Still TBD** | Module structure. List of critical business workflows. Test approach |

**Description:** The project maintains a modular codebase, project documentation and automated tests
covering critical business workflows.

**Acceptance criteria:**

- **AC-N005-1** *(pending)*: The code follows the module structure defined in the approved
  architecture.
- **AC-N005-2:** The project documentation is updated together with the changes that affect it.
- **AC-N005-3** *(pending)*: Every critical business workflow is covered by at least one automated
  test.

### NFR-006: Privacy

| | |
|---|---|
| **Source and approval** | Internal proposal, approved internally as a preliminary MVP proposal. Pending customer approval |
| **Dependencies** | NFR-001, [prototype evaluation](project-overview.md#prototype-evaluation) |
| **Assumptions** | None |
| **Still TBD** | None |

**Description:** Public repositories and demonstration environments use fictional customer data
exclusively. Real personal information and production credentials are not exposed.

**Acceptance criteria:**

- **AC-N006-1:** All customer data in public repositories and demonstration environments is
  fictional.
- **AC-N006-2:** Public repositories and demonstration environments contain no real personal
  information or production credentials.

## Internal engineering decisions

These decisions were confirmed by the Lead Engineer and are pending formal customer approval. They
replace the assumptions used in the first draft (A-01 to A-04). They will be consolidated in a
separate documentation task (OQ-20).

| ID | Decision | Replaces | Affects | Still TBD |
|---|---|---|---|---|
| IED-01 | All three duplicate detection conditions must be satisfied simultaneously. | A-01 | FR-003 | None |
| IED-02 | Completed and canceled orders are excluded from active duplicate detection. | A-02 | FR-003 | None. The other statuses are active (BR-007) |
| IED-03 | Customer confirmation must remain independent of the service order status. | A-03 | FR-006, FR-015 | None |
| IED-04 | A technician must lose access to an order when it is reassigned to another technician. | A-04 | FR-005, FR-008 | Historical access exceptions, if required (OQ-28) |

## Open questions

The [open questions in the project overview](project-overview.md#open-questions), including
historical data access and the scope of monthly reports, also remain open.

Questions keep their original ID when their state changes. "Partially resolved" means that the team has an
internal answer. It is not a customer approval. The `BQ` questions are in
[business-rules.md](business-rules.md#open-questions), and the `MQ` ones in
[mvp-scope.md](mvp-scope.md#blocking-decisions).

| State | Questions |
|---|---|
| **Resolved** | OQ-23, OQ-24 |
| **Partially resolved** | OQ-01, OQ-03 to OQ-07, OQ-10 to OQ-15, OQ-18 to OQ-22, OQ-25, OQ-27, OQ-29 to OQ-32 |
| **Open** | OQ-02, OQ-08, OQ-09, OQ-16, OQ-17, OQ-26, OQ-28, OQ-33, OQ-34 |

### Pending definition or approval

| ID | Question | Affects | Answer |
|---|---|---|---|
| OQ-02 | Does the customer approve the detailed duplicate detection rules? | FR-003 | TBD |
| OQ-08 | Does the customer approve the on-screen signature and exception handling? Do any legal requirements apply? | FR-015 | TBD |
| OQ-09 | Is a mobile-responsive web interface approved, and are native applications confirmed as excluded? | FR-008 | TBD |
| OQ-28 | Are exceptions needed so that a technician can consult orders that were reassigned to someone else? | FR-005, FR-008 | TBD |
| OQ-34 | Should the customer search ignore accents and the case of accented letters, so that "elida" or "élida" finds "Élida"? The Lead Engineer approved the current behavior for the initial MVP increment: only the case of unaccented letters is ignored. | FR-018 | TBD |

### Ambiguities

| ID | Question | Affects | Answer |
|---|---|---|---|
| OQ-16 | Which records and fields are exported, and can the operator filter them? | FR-009 | TBD |
| OQ-17 | Does "service information" include anything besides notes, photographs and customer confirmation? | FR-008 | TBD |

### Inconsistencies

| ID | Finding | Question | Affects | Answer |
|---|---|---|---|---|
| OQ-33 | FR-016 and FR-017 have a high preliminary priority, but the priorities of FR-011 and FR-012, which they rely on, are TBD. | Should the priorities be aligned? | FR-011, FR-012, FR-016, FR-017 | TBD |

### Missing information

| ID | Gap | Question | Affects | Answer |
|---|---|---|---|---|
| OQ-26 | The final MVP scope is undefined, and most requirements are internal proposals. It stays open until the customer approves the final scope. | Which internal proposals belong in the MVP? | FR-002, FR-004, FR-007, FR-010 to FR-017 | TBD |

### Partially resolved questions

| ID | Original finding | Lead Engineer's answer | Still open | Affects |
|---|---|---|---|---|
| OQ-01 | Which fields are mandatory, and what makes each one invalid? | The fields and their validation are defined for the initial increment in [DEC-008](decisions.md#dec-008-service-order-creation). | Customer approval. | FR-002 |
| OQ-03 | What is the final service order identifier format? | `SRV-00001`, with a minimum of five digits (DEC-008). | Customer approval. | FR-004 |
| OQ-04 | Which status transitions are allowed, and how does rescheduling work? | The normal transitions and rescheduling are defined (BR-010 to BR-018). | Customer approval. Exceptional transitions (BQ-03) and services already underway (BQ-04). | FR-005, FR-006, FR-017 |
| OQ-05 | Should a scheduling conflict prevent the assignment or allow an authorized override? If so, who can authorize it? | A conflict prevents the assignment, without an override. It is resolved by rescheduling or choosing another technician (BR-021, BR-022). | Customer approval. | FR-010, FR-017 |
| OQ-06 | What is the final permission matrix, including equivalent permissions for Carlos and Laura and restrictions on permanent deletion? | The permissions of the six implemented operations are approved in [DEC-012](decisions.md#dec-012-role-based-authorization). Technicians have none until their access can be limited to their own orders. The rules of account management are in [DEC-013](decisions.md#dec-013-user-account-management). | Customer approval. The actions that are TBD in the [preliminary matrix](business-rules.md#permission-matrix). | FR-011, FR-016, FR-017 |
| OQ-07 | Is at least one photograph mandatory? What are the exceptions, supported formats and storage limits? | Photographs are required (BR-040), but not in the MVP (MQ-08). | Customer approval. Exceptions, formats and storage limits. | FR-014 |
| OQ-10 | Which address variations must be recognized besides Calle and Carrera? How are different units at the same address, such as apartments, treated? | The initial increment only normalizes repeated spaces, and Calle, Cll, Carrera and Cr when they are the first word of the address. The address complement is a separate field (DEC-008). | Other street types and abbreviations, such as Cra or Kr. Street types after the first word. Normalization of the municipality and complement. | FR-003 |
| OQ-11 | What are the valid service categories and order priorities? | Five categories and four priorities are approved internally (DEC-008). | Customer approval. | FR-001, FR-003 |
| OQ-12 | Is scheduling information required when an order is created? Does it include the estimated duration, and what happens if an order is assigned without it? | Scheduling is optional when an order is created. The date, start time and estimated duration are required to assign it (BR-002, BR-003). | Customer approval. | FR-001, FR-005, FR-010 |
| OQ-13 | Which statuses make an assignment active? Does an assignment that starts exactly when another ends count as an overlap? | Consecutive intervals do not overlap (BR-020). | Customer approval. Statuses that make an assignment active. | FR-010 |
| OQ-14 | Which statuses can each role set? Can administrative users complete an order, and do the notes and photograph requirements then apply? | Technicians perform the transitions from On the way to Completed. Administrative users assign orders and manage exceptions (BR-011, BR-013). | Customer approval. Whether administrative users can perform the transitions of the technician, or waive a requirement (BQ-05). | FR-006, FR-008, FR-013, FR-014 |
| OQ-15 | Which modifications are relevant to the history, and who can consult it? | The recorded data and the protection of the entries are defined (BR-045 to BR-049). | Customer approval. Relevant modifications (BQ-07), who can consult the history, and who can add corrections. | FR-012 |
| OQ-18 | How is a pending confirmation resolved after the technician leaves? Is a customer who refuses to sign treated like one who is unavailable? | A rejection is different from an absence, and neither automatically prevents the technical completion (BR-042, BR-043). | Customer approval. Later changes of the confirmation, and refusals without dissatisfaction (BQ-13). | FR-015 |
| OQ-19 | The seven statuses are attributed to discovery, but the project overview does not record them. | The statuses come from the original customer conversation, and are recorded in the [overview](project-overview.md#service-statuses). | Customer approval to remove Rescheduled (BQ-12). | FR-006 |
| OQ-20 | Four requirements cite internal engineering decisions, but `decisions.md` recorded none. | [decisions.md](decisions.md#internal-decisions-recorded-in-the-requirements) now lists them. | Customer approval. | FR-003, FR-010, FR-011, FR-015 |
| OQ-21 | Three roles are proposed, but two may have the same permissions. The 8 technicians and Laura account for 9 of the 12 employees. | Separate roles for Carlos and Laura are intentional, even with potentially equivalent permissions. | Final permissions (OQ-06) and access for other employees. | FR-011 |
| OQ-22 | The administrative portal is an internal proposal, but it addresses two high customer priorities. | The classification as an internal solution proposal is correct. | Customer approval of the portal. | FR-007 |
| OQ-25 | Customers frequently call to request updates, but no requirement gives them status information. | Customer-facing status tracking is a candidate for Phase 2. | Customer confirmation. | FR-006, FR-007 |
| OQ-27 | Which statuses, besides completed and canceled, count as active or inactive for duplicate detection? | Pending, Assigned, On the way and In progress are active (BR-007). | Customer approval, as part of OQ-02. | FR-003, FR-017 |
| OQ-29 | Which authentication and account recovery mechanisms will be used? How is the first administrative account created? | Username, password and sessions stored in the database. The first administrator, the operators and the recovery of a password use local commands ([DEC-011](decisions.md#dec-011-authentication-and-sessions), [DEC-012](decisions.md#dec-012-role-based-authorization)). | Customer approval. Access and account recovery for technicians. Replacement of the local commands, which are temporary (DEC-013). | FR-016 |
| OQ-30 | Which information can be modified, and in which statuses? What restricts cancellation? Which changes trigger a new duplicate or scheduling check, and what can the operator do after a warning? | A preliminary modification and cancellation policy exists (BR-034 to BR-038). | Customer approval. Fields that each role can change (BQ-06), changes that trigger a check (BQ-07), options after a warning caused by an edit, and whether technicians can reschedule. | FR-017 |
| OQ-31 | The effect of deactivating a technician's account on their assigned orders is undefined. What happens to those orders? | Orders and their status do not change, administrative users are notified, and new assignments are prevented (BR-031 to BR-033). The notifications are not part of account management ([DEC-013](decisions.md#dec-013-user-account-management)). | Customer approval. Services already underway (BQ-04) and notification details (BQ-11). | FR-005, FR-016 |
| OQ-32 | "Rescheduled" is a service status, but FR-017 also defines rescheduling as an operation. An order has a single status, so "Rescheduled" would replace its previous one, such as "Assigned". Does a rescheduled order keep this status, or does it return to another one? | Rescheduling is an event in the history, not a status. An order that is still validly assigned stays Assigned (BR-015, BR-016). | Customer approval to remove a status that they described (BQ-12). Services already underway (BQ-04). | FR-006, FR-017 |

### Resolved questions

| ID | Original finding | Resolution | Remaining details |
|---|---|---|---|
| OQ-23 | No requirement covered editing, canceling or rescheduling an existing order, although order history and statuses refer to these actions. It affected FR-001, FR-006 and FR-012. | Addressed through [FR-017](#fr-017-service-order-management). | OQ-04, OQ-05, OQ-06, OQ-30 |
| OQ-24 | No requirement covered user accounts or sign-in, although access control and history depend on identifying users. It affected FR-011 and FR-012. | Addressed through [FR-016](#fr-016-user-authentication-and-account-management). | OQ-06, OQ-29 |
