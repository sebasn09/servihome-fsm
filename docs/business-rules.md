# Business Rules

**Status:** Draft, pending final Lead Engineer approval. The rules come from the internal Business
Rules Workshop and its review. None has been approved by the customer.

Only rules provided or approved by the team belong here. System capabilities are kept in
[requirements.md](requirements.md).

## How to read this document

**Source and status** of each rule:

| Label | Meaning |
|---|---|
| **Workshop** | Internal rule established during the Business Rules Workshop. Pending customer approval. |
| **Workshop, partly TBD** | As above, but some details are undefined or only proposed. The last column says which. |
| **Architect proposal, approved internally** | Proposed by the Solutions Architect and approved by the Lead Engineer. Pending customer approval. |

**Open questions** use two prefixes: `OQ` questions are defined in
[requirements.md](requirements.md#open-questions), and `BQ` questions are raised
[in this document](#new-open-questions).

**Administrative users** are the Administrator and the Administrative operator. The **operator** is
the administrative user performing the operation.

## Rule summary

| Block | Category | Rules | Count |
|---|---|---|---|
| 1 | [Order creation and validation](#block-1-order-creation-and-validation) | BR-001 to BR-004 | 4 |
| 2 | [Address normalization and duplicate detection](#block-2-address-normalization-and-duplicate-detection) | BR-005 to BR-009 | 5 |
| 3 | [Service order lifecycle](#block-3-service-order-lifecycle) | BR-010 to BR-018 | 9 |
| 4 | [Technician assignment and availability](#block-4-technician-assignment-and-availability) | BR-019 to BR-023 | 5 |
| 5 | [Roles and permissions](#block-5-roles-and-permissions) | BR-024 to BR-033 | 10 |
| 6 | [Order modification and cancellation](#block-6-order-modification-and-cancellation) | BR-034 to BR-038 | 5 |
| 7 | [Service completion and customer confirmation](#block-7-service-completion-and-customer-confirmation) | BR-039 to BR-044 | 6 |
| 8 | [Audit history and data integrity](#block-8-audit-history-and-data-integrity) | BR-045 to BR-049 | 5 |
| | **Total** | | **49** |

## Block 1: Order creation and validation

| ID | Rule | Related requirements | Source and status | Open questions and exceptions |
|---|---|---|---|---|
| BR-001 | Creating an order requires customer name, contact phone, service address, municipality, service category, problem description and priority. | FR-001, FR-002: AC-001-1, AC-002-1 to AC-002-3 | Workshop, partly TBD | Validation criteria, categories and priorities are approved internally for the initial increment ([DEC-008](decisions.md#dec-008-service-order-creation)), pending customer approval (OQ-01, OQ-11). Municipality was added after the workshop (BQ-01). |
| BR-002 | An order can be created without scheduling information or an assigned technician, and remains Pending. Email and additional notes are optional. | FR-001, FR-006: AC-001-1 | Workshop | OQ-12 |
| BR-003 | Confirming an assignment requires a technician, scheduled date, start time and estimated duration. | FR-005, FR-010: AC-005-1, AC-010-1 | Workshop | OQ-12 |
| BR-004 | Each successfully created order receives a unique identifier. | FR-004: AC-004-1 to AC-004-3 | Workshop, partly TBD | The format `SRV-00001` is approved internally (DEC-008), pending customer approval (OQ-03). |

## Block 2: Address normalization and duplicate detection

| ID | Rule | Related requirements | Source and status | Open questions and exceptions |
|---|---|---|---|---|
| BR-005 | Common Colombian address variations are normalized using `Cll` for Calle and `Cr` for Carrera. The original address is preserved. Municipality is part of address validation and normalization. | FR-002, FR-003: AC-002-1, AC-003-4, AC-003-5 | Workshop, partly TBD | The initial increment only normalizes Calle and Carrera, and only as the first word of the address (DEC-008). The complete normalization rules and additional address types are TBD (OQ-10). BQ-01 |
| BR-006 | Duplicate detection compares the address and the service category. Address matching uses three components: municipality, normalized primary address and address complement. Distinct, explicitly identified units are not treated as identical addresses. | FR-003: AC-003-1, AC-003-4 | Workshop, partly TBD | Matching depends on the normalization rules that are still TBD (OQ-10). OQ-02, BQ-01 |
| BR-007 | The operator is warned about possible duplicates among active orders: Pending, Assigned, On the way and In progress. If an address complement is missing, matching municipality, primary address and service category may trigger a warning for a potential match. Different customer names do not prevent warnings. | FR-003, FR-017: AC-003-1, AC-003-2, AC-017-5 | Workshop, partly TBD | When "may" applies is undefined (BQ-02). OQ-02, OQ-27 |
| BR-008 | After a duplicate warning, the operator decides whether to proceed with the registration or cancel it. | FR-003: AC-003-6, AC-003-7 | Workshop | The options after a warning caused by an edit are undefined (OQ-30). |
| BR-009 | Completed and Canceled orders are excluded from duplicate detection. | FR-003: AC-003-3 | Workshop | OQ-27 |

Municipality and address complement are components of the address, not additional duplicate detection
conditions. The three conditions in [IED-01](requirements.md#internal-engineering-decisions) still
apply: matching address, matching service category and an active existing order.

When the other two conditions are met, and the municipality and primary address match, the result
depends on the address complement:

| Address complements | Address result | Warning |
|---|---|---|
| Same | Matching address | Yes |
| Different, explicitly identified units | Different addresses | No |
| Missing | Potential match, because the address information is incomplete | May be shown (BQ-02) |

## Block 3: Service order lifecycle

| ID | Rule | Related requirements | Source and status | Open questions and exceptions |
|---|---|---|---|---|
| BR-010 | Each order has one operational status. The proposed statuses are Pending, Assigned, On the way, In progress, Completed and Canceled. | FR-006: AC-006-1, AC-006-3 | Workshop, partly TBD | The status list is a proposal and omits Rescheduled (OQ-19, OQ-32, BQ-12). |
| BR-011 | Technicians must follow authorized status transitions. The normal workflow is Pending → Assigned → On the way → In progress → Completed. Pending to Assigned is an administrative operation. | FR-005, FR-006, FR-008: AC-006-2, AC-006-5, AC-008-2 | Workshop | OQ-04, OQ-14 |
| BR-012 | Unauthorized status transitions are rejected. | FR-006: AC-006-5 | Workshop | Exception: BR-013. OQ-04 |
| BR-013 | Authorized administrative users may manage exceptional transitions with a justification. Exceptions do not automatically bypass completion requirements. | FR-006, FR-011, FR-013, FR-014: AC-006-5 | Workshop, partly TBD | The allowed exceptional transitions are TBD (BQ-03). Explicit waivers are undefined (BQ-05). OQ-14 |
| BR-014 | Exceptional transitions and their justification are recorded in the order history. | FR-012: AC-012-1, AC-012-2 | Workshop | None |
| BR-015 | Rescheduling is a historical event, not an independent operational status. | FR-006, FR-012, FR-017: AC-006-3, AC-017-3, AC-017-4 | Workshop | Changes the customer's status list (OQ-32, BQ-12). See [impact](#impact-of-removing-rescheduled-as-a-status). |
| BR-016 | A rescheduled order with a valid technician assignment keeps the Assigned status. | FR-006, FR-017: AC-017-3 | Workshop | Rescheduling after the technician is on the way is open for customer consultation (BQ-04). OQ-32 |
| BR-017 | When an order's assignment is removed and no replacement is available, the order returns to Pending. | FR-005, FR-006: AC-005-3 | Workshop | Removal after the technician is on the way is open for customer consultation (BQ-04). |
| BR-018 | Technician availability is revalidated when an order is rescheduled. | FR-010, FR-017: AC-010-1, AC-017-6 | Workshop | OQ-13 |

### Transition matrix

| From \ To | Pending | Assigned | On the way | In progress | Completed | Canceled |
|---|---|---|---|---|---|---|
| **Pending** | – | Normal | No | No | No | Cancel |
| **Assigned** | Unassign | – | Normal | No | No | Cancel |
| **On the way** | No | No | – | Normal | No | Cancel, justified |
| **In progress** | No | No | No | – | Normal | Cancel, justified |
| **Completed** | No | No | No | No | – | No |
| **Canceled** | No | No | No | No | No | – |

| Transition | Performed by | Conditions | Rules |
|---|---|---|---|
| Pending → Assigned | Administrative users | Technician, date, start time and estimated duration are defined, and there is no scheduling conflict | BR-003, BR-011, BR-019, BR-021 |
| Assigned → On the way | Assigned technician | None defined | BR-011 |
| On the way → In progress | Assigned technician | None defined | BR-011 |
| In progress → Completed | Assigned technician | Completion requirements are met. A customer's absence or rejection does not automatically prevent it | BR-011, BR-039 to BR-043 |
| Assigned → Pending | Administrative users | The assignment is removed and no replacement is available | BR-017 |
| Any cancellation in the matrix | Administrative users | Follows the preliminary [modification policy](#modification-policy) | BR-034, BR-035 |

"No" means that the transition is rejected (BR-012) unless it is later approved as an exceptional
transition (BR-013). Exceptional transitions are TBD (BQ-03). Whether administrative users can also
perform the technician's transitions is TBD (OQ-14).

### Impact of removing Rescheduled as a status

BR-010 and BR-015 leave six operational statuses, while
[FR-006](requirements.md#fr-006-service-status-management) lists seven.

| Item | Impact |
|---|---|
| FR-006 | "Rescheduled" would need to be removed from the status list. Rescheduling would be covered by FR-012 and FR-017. |
| AC-006-3 | It requires one of the *listed* statuses, so it would still accept "Rescheduled" until the FR-006 list changes. Its wording can stay the same. |
| OQ-19, OQ-32 | The Lead Engineer confirmed that the seven statuses come from the original customer conversation. Removing one changes information given by the customer and needs the customer's approval (BQ-12). |

## Block 4: Technician assignment and availability

| ID | Rule | Related requirements | Source and status | Open questions and exceptions |
|---|---|---|---|---|
| BR-019 | Technician availability is validated before an assignment is confirmed. | FR-005, FR-010: AC-010-1, AC-010-4 | Workshop | None |
| BR-020 | Overlapping scheduled service intervals are detected for the same technician. Consecutive intervals with no mathematical overlap are allowed. | FR-010: AC-010-1 to AC-010-3 | Workshop, partly TBD | The statuses considered are TBD (OQ-13). BQ-08 |
| BR-021 | Assignments with unresolved scheduling conflicts are prevented. | FR-010: AC-010-5 | Workshop | No override is defined (OQ-05). |
| BR-022 | Administrative users can resolve conflicts through rescheduling or reassignment. | FR-005, FR-010, FR-017: AC-005-2, AC-010-4, AC-017-3 | Workshop | OQ-05 |
| BR-023 | Availability is revalidated after relevant modifications. | FR-010, FR-017: AC-017-6 | Workshop, partly TBD | The relevant modifications are undefined (BQ-07, OQ-30). |

**Scheduling boundary (BQ-08):** consecutive service intervals are allowed when they have no
mathematical overlap. For example, a service can start at the exact time that the previous one ends.
For the MVP, administrative users must manually consider the travel time between services.

Automatic travel time calculation and route optimization remain outside the preliminary scope.

## Block 5: Roles and permissions

| ID | Rule | Related requirements | Source and status | Open questions and exceptions |
|---|---|---|---|---|
| BR-024 | Access is controlled by role. | FR-011, FR-016: AC-011-1, AC-011-4, AC-016-8 | Workshop | OQ-06, OQ-21 |
| BR-025 | Technicians can only access their assigned orders. Reassignment removes the previous technician's access. | FR-008, FR-011: AC-008-4, AC-008-5, AC-011-2 | Workshop | Historical access exceptions are TBD (OQ-28). |
| BR-026 | Permissions are enforced independently of the user interface. | FR-011: AC-011-3 | Workshop | None |
| BR-027 | Only authorized Administrators can manage accounts with the Administrator role. | FR-011, FR-016: AC-016-5, AC-016-6 | Workshop, partly TBD | What "authorized" adds to the role is undefined (BQ-09). |
| BR-028 | Administrative operators can manage operational accounts, but cannot grant Administrator privileges or manage Administrator accounts. | FR-011, FR-016: AC-016-5, AC-016-6 | Workshop, partly TBD | "Operational accounts" is undefined (BQ-09). Differs from FR-011 ([follow-up](#requirementsmd)). |
| BR-029 | The last active account with the Administrator role cannot be deactivated. | FR-016: AC-016-5 | Architect proposal, approved internally | Changing the role of that account is not covered (BQ-10). |
| BR-030 | Deactivating an account prevents further access, including through existing sessions. | FR-016: AC-016-7 | Workshop | None |
| BR-031 | Orders and historical records associated with deactivated accounts are preserved. | FR-012, FR-016: AC-012-3 | Workshop | None |
| BR-032 | Administrative users are notified about active orders assigned to a deactivated technician. The statuses of those orders are not changed automatically. | FR-005, FR-016 | Workshop, partly TBD | Notification details are TBD (BQ-11). Handling of services already underway is open for customer consultation (BQ-04). OQ-31 |
| BR-033 | Deactivated technicians cannot receive new assignments. | FR-005, FR-016: AC-005-1, AC-005-2 | Workshop | OQ-31 |

### Permission matrix

This matrix is **preliminary** and pending customer approval (OQ-06). "Own" means only the orders
assigned to that technician. "TBD" means that no rule or requirement defines the permission.

Only a part of it is implemented: creating and consulting orders, and registering and consulting customers, for
the two administrative roles ([DEC-012](decisions.md#dec-012-role-based-authorization)). Field technicians
cannot sign in yet. The other rows are not implemented.

| Action | Administrator | Administrative operator | Field technician | Basis |
|---|---|---|---|---|
| **Customers** | | | | |
| Register customers | Yes | Yes | No | FR-018, DEC-012 |
| List, search and consult customers | Yes | Yes | No | FR-018, DEC-012 |
| **Orders** | | | | |
| Create orders | Yes | Yes | No | FR-001 |
| Decide after a duplicate warning | Yes | Yes | No | BR-008 |
| Consult orders | All | All | Own | FR-007, BR-025 |
| Assign, reassign or remove an assignment | Yes | Yes | No | FR-005, BR-011 |
| Reschedule orders | Yes | Yes | TBD | BR-022, OQ-30 |
| Edit orders, according to their status | Yes | Yes | No | BR-034 |
| Cancel orders, according to their status | Yes | Yes | No | BR-034 |
| Correct administrative data in completed orders | Yes, justified | Yes, justified | No | BR-036 |
| Create follow-up orders | Yes | Yes | No | BR-044 |
| Export orders | Yes | Yes | No | FR-009 |
| Permanently delete orders | No | No | No | BR-038 |
| **Service execution** | | | | |
| Perform the technician's normal transitions | TBD | TBD | Own | BR-011, OQ-14 |
| Manage exceptional transitions | Yes, justified | Yes, justified | No | BR-013 |
| Record the work description and photographs | TBD | TBD | Own | FR-013, FR-014, OQ-14 |
| Record the customer confirmation | TBD | TBD | Own | FR-015, OQ-18 |
| **Accounts** | | | | |
| Manage Administrator accounts | Yes | No | No | BR-027, BR-028 |
| Grant Administrator privileges | Yes | No | No | BR-027, BR-028 |
| Manage operational accounts | Yes | Yes | No | FR-016, BR-028 |
| Deactivate the last active Administrator | No | No | No | BR-028, BR-029 |
| **Audit history** | | | | |
| Consult the history | TBD | TBD | TBD | BR-049, OQ-15 |
| Add a justified correction entry | TBD | TBD | TBD | BR-048, OQ-15 |
| Modify or delete existing entries | No | No | No | BR-047 |

## Block 6: Order modification and cancellation

| ID | Rule | Related requirements | Source and status | Open questions and exceptions |
|---|---|---|---|---|
| BR-034 | Order modifications are restricted according to the current status and the user's permissions. | FR-011, FR-017: AC-017-1, AC-017-2, AC-017-7 | Workshop, partly TBD | The policy below is preliminary. Field-level permissions are TBD (BQ-06, OQ-30). |
| BR-035 | Exceptional modifications require a justification. | FR-012, FR-017: AC-017-4 | Workshop | OQ-30 |
| BR-036 | Authorized, justified corrections to non-operational administrative data are permitted in completed orders. | FR-017: AC-017-1, AC-017-4 | Workshop, partly TBD | "Non-operational administrative data" is undefined (BQ-06). |
| BR-037 | The original service evidence, customer confirmation and service execution history are preserved. | FR-012, FR-013, FR-014, FR-015: AC-012-3, AC-013-3, AC-014-2, AC-015-1 | Workshop | Permissions to update a confirmation later are TBD (BQ-13). |
| BR-038 | Canceled orders are retained. Orders cannot be permanently deleted through the application. | FR-011, FR-017: AC-011-4, AC-017-2 | Workshop | OQ-06 |

### Modification policy

This policy is **preliminary**.

| Status | Administrative editing | Cancellation |
|---|---|---|
| **Pending** | Permitted | Permitted |
| **Assigned** | Permitted | Permitted |
| **On the way** | Requires justification | Requires justification |
| **In progress** | Restricted. Details TBD (BQ-06) | Requires justification |
| **Completed** | Only authorized administrative corrections (BR-036) | Not permitted |
| **Canceled** | No ordinary editing | Not applicable: already canceled |

Relevant edits trigger duplicate detection (BR-007) and scheduling validation (BR-023) where
applicable.

## Block 7: Service completion and customer confirmation

| ID | Rule | Related requirements | Source and status | Open questions and exceptions |
|---|---|---|---|---|
| BR-039 | Technical completion requires a description of the work performed. | FR-013: AC-013-1, AC-013-2 | Workshop | OQ-14, BQ-05 |
| BR-040 | Technical completion requires photographic evidence, subject to customer-approved exceptions. | FR-014: AC-014-1, AC-014-3, AC-014-4 | Workshop, partly TBD | Exceptions, file formats and storage limits are TBD (OQ-07). OQ-14, BQ-05 |
| BR-041 | Operational service status, including technical completion, and customer confirmation are maintained independently. | FR-006, FR-015: AC-015-2, AC-015-3 | Workshop | None |
| BR-042 | Technical completion without a customer signature is allowed when the customer is unavailable and all other completion requirements are met. Confirmation remains Pending. | FR-015: AC-015-2 to AC-015-4 | Workshop | Completion after a rejection is covered by BR-043. OQ-08, OQ-18 |
| BR-043 | Customer rejection is distinguished from customer absence. A rejection does not automatically prevent technical completion when the technician reports that the work is finished and the completion requirements are met. The reason for dissatisfaction is recorded separately for administrative investigation, and administrative users are notified. The proposed confirmation statuses are Pending, Confirmed and Rejected. | FR-015: AC-015-2 to AC-015-5 | Workshop, partly TBD | The confirmation statuses are a proposal. Permissions to update a confirmation later are TBD (BQ-13). Notification details are TBD (BQ-11). OQ-08, OQ-18 |
| BR-044 | After reviewing an inconformity, administrative users can create a follow-up order linked to the original. Follow-up orders are not created automatically, and completed orders are not reopened automatically. | FR-001, FR-015 | Workshop | Whether a completed order can be reopened manually is undefined (BQ-03). |

### Future enhancements

These are not part of the current MVP proposal:

- Technical supervisor role.
- Formal complaint investigation.
- Warranty and rework management.
- Technician quality metrics.

The administrative investigation in BR-043 is separate from the formal complaint investigation
listed here.

## Block 8: Audit history and data integrity

| ID | Rule | Related requirements | Source and status | Open questions and exceptions |
|---|---|---|---|---|
| BR-045 | Relevant modifications are recorded with the responsible user, date and time. | FR-012: AC-012-1, AC-012-2 | Workshop, partly TBD | The relevant modifications are undefined (BQ-07, OQ-15). |
| BR-046 | Previous and updated values are recorded where applicable. | FR-012: AC-012-2 | Workshop | OQ-15 |
| BR-047 | No user, including Administrators, can modify or delete existing audit entries through the application. | FR-011, FR-012: AC-012-3 | Workshop | None |
| BR-048 | Inaccurate audit information is corrected through additional justified entries. The original entry is preserved. | FR-012: AC-012-3 | Workshop | Who can add these entries is undefined (OQ-15). |
| BR-049 | Access to the audit history is restricted according to user permissions. | FR-011, FR-012: AC-011-4 | Workshop, partly TBD | The final history-access matrix is TBD (OQ-15). |

## Open questions

### New open questions

"Answered internally" means that the Lead Engineer has decided. Customer approval is still pending.

| ID | Question | Rules | State | Answer |
|---|---|---|---|---|
| BQ-01 | Is municipality a mandatory field? | BR-001, BR-005, BR-006 | Answered internally | Yes. It is mandatory when creating an order and is part of address validation and normalization. |
| BQ-02 | Is the warning always shown when an address complement is missing? Does it matter if it is missing from one order or both? | BR-007 | Open | TBD |
| BQ-03 | Which exceptional transitions are allowed? Can a Completed or Canceled order be reopened? | BR-013, BR-044 | Open | TBD |
| BQ-04 | What happens to the status if an order is rescheduled, reassigned or unassigned when it is On the way or In progress? | BR-016, BR-017, BR-032 | Open, for customer consultation | TBD |
| BQ-05 | Exceptions do not *automatically* bypass completion requirements. Can an administrative user explicitly waive one? | BR-013, BR-039, BR-040 | Open | TBD |
| BQ-06 | Which fields can each role edit in each status? What counts as "non-operational administrative data"? | BR-034, BR-036 | Open | TBD |
| BQ-07 | Which modifications are "relevant" for availability checks and for the audit history? | BR-023, BR-045 | Open | TBD |
| BQ-08 | Are consecutive intervals with no overlap acceptable? | BR-020 | Answered internally | Yes. For the MVP, administrative users must manually consider the travel time between services. |
| BQ-09 | Which roles are "operational accounts"? Can an Administrative operator manage other operators? Are all Administrators "authorized"? | BR-027, BR-028 | Open | TBD |
| BQ-10 | Is the protection of the last active Administrator confirmed? Does it also cover changing that account's role? | BR-029 | Partly answered internally | The protection against deactivation is approved. Role changes: TBD |
| BQ-11 | Which administrative users are notified, and how? | BR-032, BR-043 | Open | TBD |
| BQ-12 | Does the customer approve removing Rescheduled from the statuses they described? | BR-010, BR-015 | Open, pending customer approval | TBD |
| BQ-13 | Can the technician complete an order when the customer rejects the service? Who can change a Pending or Rejected confirmation after completion? How is a refusal to sign without dissatisfaction recorded? | BR-037, BR-043 | Partly answered internally | A rejection does not automatically prevent technical completion. Update permissions and refusals without dissatisfaction: TBD |

### Status of the questions in requirements.md

No question becomes fully resolved, because every rule is pending customer approval. The remaining
work listed below is in addition to that approval.

| State | Questions |
|---|---|
| **Resolved before this document** | OQ-23, OQ-24 |
| **Newly partially resolved** | OQ-01, OQ-04, OQ-05, OQ-06, OQ-07, OQ-10, OQ-12, OQ-13, OQ-14, OQ-15, OQ-18, OQ-27, OQ-30, OQ-31, OQ-32 |
| **Still partially resolved** | OQ-19, OQ-20, OQ-21, OQ-22, OQ-25 |
| **Partially resolved later, in [decisions.md](decisions.md)** | OQ-03 and OQ-11 (DEC-008), OQ-29 (DEC-011, DEC-012) |
| **Open** | OQ-02, OQ-08, OQ-09, OQ-16, OQ-17, OQ-26, OQ-28, OQ-33 |

| ID | Rules | Current answer | Remaining work |
|---|---|---|---|
| OQ-01 | BR-001, BR-002 | The mandatory fields, including municipality, and the optional fields are listed. | Validation criteria. |
| OQ-02 | BR-005 to BR-009 | The detection rules are more detailed and keep the three conditions. | The customer's approval is the question itself. |
| OQ-03 | BR-004 | Uniqueness is confirmed, and the format is approved internally (DEC-008). | None |
| OQ-04 | BR-010 to BR-018 | The normal transitions and rescheduling are defined. | Exceptional transitions (BQ-03). Services already underway (BQ-04). |
| OQ-05 | BR-021, BR-022 | Conflicts prevent the assignment. They are resolved by rescheduling or reassigning, with no override. | None |
| OQ-06 | BR-024 to BR-029, BR-038 | A preliminary matrix exists, operators have fewer account permissions, the last active Administrator is protected, and permanent deletion is not permitted. The permissions of the six implemented operations are approved internally (DEC-012). | TBD entries in the matrix. BQ-06, BQ-09, BQ-10. |
| OQ-07 | BR-040 | Photographic evidence is required. | Exceptions, file formats and storage limits. |
| OQ-08 | BR-042, BR-043 | Internal rules exist for absence and rejection. | Approval of the on-screen signature. Legal requirements. |
| OQ-10 | BR-005, BR-006, BR-007 | Address matching uses municipality, primary address and complement. Distinct, explicitly identified units are different addresses. | Complete normalization rules and address types. BQ-02. |
| OQ-12 | BR-002, BR-003 | Scheduling is optional at creation. Scheduling information, including the estimated duration, is required to confirm an assignment. | None |
| OQ-13 | BR-020 | Consecutive intervals are allowed (BQ-08). | Statuses that make an assignment active for scheduling. |
| OQ-14 | BR-011, BR-013, BR-039, BR-040 | Technicians perform the transitions from On the way to Completed. Administrative users assign orders and manage exceptions, which do not automatically bypass completion requirements. | Whether administrative users can perform the technician's transitions. BQ-05. |
| OQ-15 | BR-045 to BR-049 | The recorded data and the protection of entries are defined. | Relevant modifications (BQ-07). History-access matrix. Who can add corrections. |
| OQ-18 | BR-042, BR-043 | Rejection is treated differently from absence. Neither automatically prevents technical completion. | Who can update a Pending or Rejected confirmation later, and refusals without dissatisfaction (BQ-13). |
| OQ-19 | BR-010, BR-015 | Six statuses are proposed, instead of the seven described by the customer. | The overview still lacks the status list. BQ-12. |
| OQ-20 | All | More internal decisions now need to be consolidated. | Consolidation in `decisions.md`. |
| OQ-21 | BR-027, BR-028 | The two administrative roles now differ in account management. | Access for other employees. BQ-09. |
| OQ-26 | BR-044 | Four enhancements are outside the current MVP proposal. | Customer approval of the final MVP scope. |
| OQ-27 | BR-007, BR-009, BR-010 | The Lead Engineer confirmed that Pending, Assigned, On the way and In progress are active for duplicate detection. Completed and Canceled are excluded. | None |
| OQ-28 | BR-025 | Reassignment removes access. | Whether exceptions are needed. |
| OQ-30 | BR-007, BR-023, BR-034 to BR-038 | A preliminary modification and cancellation policy exists. | Field-level permissions (BQ-06). Changes that trigger checks (BQ-07). Options after a warning caused by an edit. Whether technicians can reschedule. |
| OQ-31 | BR-031 to BR-033 | Orders keep their status, administrative users are notified, and new assignments are prevented. | Services already underway (BQ-04). Notification details (BQ-11). |
| OQ-32 | BR-015, BR-016 | Rescheduling is a historical event, and a validly assigned order stays Assigned. | Customer approval of the status change (BQ-12). Services already underway (BQ-04). |

The workshop rules do not address OQ-09, OQ-11, OQ-16, OQ-17, OQ-22, OQ-25, OQ-29 or OQ-33.

## Documentation follow-ups

These updates are outside the scope of this document and have not been made.

### requirements.md

| Item | Required update |
|---|---|
| FR-001, FR-002 | Reference the mandatory fields in BR-001, including municipality, and state that scheduling information is optional at creation (BR-002). |
| FR-003, AC-003-1, IED-02 | Define address matching by its three components, and describe potential matches caused by incomplete addresses (BR-006, BR-007). Record the confirmed active statuses, which are still TBD there. |
| FR-006 | Remove "Rescheduled", if approved, and reference the transition matrix. AC-006-3 and AC-006-5 depend on it. |
| FR-010, AC-010-5 | They leave an override open. BR-021 prevents the assignment. Also state that consecutive intervals are allowed (BR-020). |
| FR-014, AC-014-3 | The photograph is a proposal there and a requirement in BR-040. |
| FR-015 | Add the proposed Rejected confirmation status, the reason for dissatisfaction, and technical completion after a rejection (BR-043). |
| FR-016 | Add the account rules in BR-027 to BR-033. |
| FR-017 | Reference the modification policy. |
| Administrative notifications | Not covered by any requirement. Needed for BR-032 and BR-043. |
| Linked follow-up orders | Not covered by any requirement. Needed for BR-044. |
| Open questions | Update their states and add or link the `BQ` questions. |

### Other documents

| Document | Required update |
|---|---|
| `decisions.md` | Consolidate IED-01 to IED-04 and the confirmed workshop and review decisions (OQ-20). |
| `project-overview.md` | Record the statuses described by the customer (OQ-19). |
| `README.md` | The status still says that requirements are not documented. |
