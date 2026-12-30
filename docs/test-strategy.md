# Test Strategy

**Status:** Preliminary strategy for the initial MVP. The [implemented tests](#implemented-tests) cover the
health check, the database foundation, customer registration and lookup (FR-018), [part of the service order
requirements](#service-order-coverage), [authentication and permissions for the administrative
roles](#authentication-coverage), [account management](#coverage-of-account-management), and the [web
interface](#web-interface-validation). No other requirement is covered yet.

## Objectives

- Detect defects early in the workflows that carry the most risk for the customer.
- Show which requirements and business rules each test covers.
- Keep testing lightweight, and extend it together with each implemented feature.

## Scope

Testing is risk-based: it focuses first on the
[critical workflows](#critical-workflow-coverage). Detailed test cases are created when each feature
is developed. This document does not list cases for all 97 acceptance criteria in
[requirements.md](requirements.md).

There is no code coverage target. Coverage is judged by the risks, requirements and business rules
that are tested.

## Test levels and responsibilities

| Level | Tool | What it checks | Responsible |
|---|---|---|---|
| **Unit** | Pytest | Business logic in the service layer, such as address normalization and status transitions | Developer of the feature |
| **Integration and database** | Pytest | Services and repositories working with a test database: constraints, saved data and failed operations | Developer of the feature |
| **API** | Pytest and HTTPX | Endpoints: input validation, authentication, permissions and responses | Developer of the feature |
| **End-to-end** | Playwright | Complete workflows in the browser, including mobile screen sizes | Developer of the feature |
| **Manual and exploratory** | None | Usability, unexpected behavior and situations that are not automated | Lead Engineer |

Each behavior is tested at the lowest level that can check it reliably. End-to-end tests are limited to
the main paths of the critical workflows, because they are slower and need more maintenance.

### Testing principles

- Include positive, negative and boundary scenarios.
- Keep automated tests reproducible and independent: each test prepares its own data and does not rely
  on the order of execution.
- Consider unauthorized access, invalid state transitions, simultaneous operations and failed
  database operations.
- Add automated tests incrementally, alongside each implemented feature.

### Implemented tests

| Area | Test cases | Level | What they check |
|---|---|---|---|
| **Health check** | TC-HEALTH-001 to TC-HEALTH-003 | API | Successful response, expected JSON and an undefined endpoint |
| **Migrations** | TC-DB-001, TC-DB-002, TC-DB-006, TC-DB-007 | Integration and database | Migration of an empty database, the approved tables, downgrade and upgrade, and that the models match the migrations |
| **Foreign keys** | TC-DB-003, TC-DB-008, TC-DB-009 | Integration and database | Invalid references and the deletion of a referenced user are rejected, and every connection enforces foreign keys |
| **Authentication migration** | TC-DB-016 | Integration and database | The existing data is the same after upgrading and downgrading, and existing users have no credentials |
| **Username restrictions** | TC-DB-017 to TC-DB-019 | Integration and database | Characters, length and uniqueness, also without the application. A NUL character cannot hide other text |
| **Account events migration** | TC-DB-020 | Integration and database | With fictional users, customers, orders and history, the existing definitions, data and relationships are the same after upgrading and downgrading, and no events are invented |
| **Account events restrictions** | TC-DB-021 to TC-DB-023 | Integration and database | Only the six approved actions, for users who exist and cannot be deleted |
| **Order number** | TC-DB-004 | Integration and database | A repeated `order_number` is rejected |
| **Persistence** | TC-DB-005 | Integration and database | Saved data is available from a new connection |
| **Audit timestamps** | TC-DB-010, TC-DB-011 | Integration and database | Conversion to UTC, and rejection of values without a time zone |
| **Order of the audit timestamps** | TC-DB-024 to TC-DB-032 | API, integration and database | Issue #49, with a controlled clock: one instant in each new row of the four models, also when several are inserted or a value is provided. Only a real change moves `updated_at`. The stored values and the API responses agree |
| **Estimated duration** | TC-DB-012 to TC-DB-015 | Integration and database | Empty and positive values are accepted. Zero and negative values are rejected |
| **Customers** | TC-018-01 to TC-018-12, TC-018-14 | API | FR-018: registration, optional and trimmed email, mandatory fields, persistence, listing, search, retrieval by ID and repeated information. The ID tests include the limits of the 64-bit range that SQLite supports: 404 inside it, and 422 outside it |
| **Order creation and lookup** | TC-001-01 to TC-001-09, TC-001-11 | API | Creation, saved data, initial state, copy of the customer's information, rejection of unknown fields and of those controlled by the backend, listing and retrieval by ID, including the limits of the 64-bit range |
| **Order validation** | TC-002-01 to TC-002-06 | API | Mandatory fields, invalid values, unknown customers, approved values, and trimmed or blank text |
| **Order number** | TC-004-01 to TC-004-04 | API, integration and database | Format, orders created at the same time, and that incomplete orders are not visible |
| **Address normalization** | TC-003-05, TC-003-09, TC-003-13 to TC-003-16 | Unit, API | Approved street types only as the first word, repeated spaces, words that must not change, and preservation of the original address |
| **Failed order creation** | TC-001-10 | Integration and database | NFR-004: nothing is saved when a step fails, and the next order can be created |
| **Failed registration** | TC-018-13 | Integration and database | NFR-004: nothing is saved when a registration fails |
| **Administrator commands** | TC-016-01 to TC-016-13 | Integration and database | Creation, password reset and the end of its sessions in one transaction, rejected data, and a password that is never visible |
| **Sign-in and sessions** | TC-016-14 to TC-016-28 | API | Sign-in, cookie, the same response for every rejection, both time limits, sign-out, and changes in the account before or during the sign-in |
| **Permissions of each role** | TC-011-01 to TC-011-08 | API | The approved matrix in the eleven operations with data. Every operation has a permission and really enforces it, and one that is not declared is rejected. Rejections reveal and save nothing |
| **Operators and role changes** | TC-016-38 to TC-016-43 | API | Sign-in and work of an operator, other roles, and role changes before, during and after the sign-in |
| **Operator commands** | TC-016-44 to TC-016-48 | Integration and database | Creation, rejected data, and a reset that does not change the state or the role |
| **Account consultation** | TC-016-49 to TC-016-52, TC-016-59 | API | What each role sees, the same response for a hidden account and a missing one, and responses and records without secrets |
| **Technician creation** | TC-016-53 to TC-016-58, TC-016-63 | API | One account without credentials and one audit record in each creation. Rejected data, a failed audit, an account that cannot be read or a database without the migration save nothing |
| **Audit of the commands** | TC-016-60 to TC-016-62 | Integration and database | One record without an actor in each creation. A failed audit or a missing table saves nothing, and is not explained as a repeated username |
| **Audit of the password reset** | TC-016-64 to TC-016-66 | Integration and database | One record without an actor in each reset. A failed audit or a busy database changes nothing |
| **Changes of state and role** | TC-016-67 to TC-016-74 | API | What each role can change, credentials and sessions after each change, inactive accounts, repeated changes that keep every value, and rejections that save nothing |
| **Orders of a deactivated technician** | TC-016-75 | API | BR-031: the orders and their history do not change |
| **Failed account changes** | TC-016-76, TC-016-77 | API, integration and database | A failure in any step undoes all of them, and the connection still works. The last active administrator is protected |
| **Simultaneous account changes** | TC-016-78 to TC-016-82 | API, integration and database | Deterministic: each test controls when the operations meet, and TC-016-79, TC-016-81 and TC-016-82 prove with another connection that the lock exists. An actor who loses access changes nothing, an active administrator always remains, and a password set before a change of state stops working. TC-016-80 is only a load test, because it does not control the order of its threads |
| **Busy database** | TC-016-83, TC-016-84 | API, integration and database | 503 without saving anything, when another write prevents the start or a reading prevents the commit. The connections still work |
| **Attempt limits** | TC-016-29 to TC-016-37 | Unit, API | Limits for each username and address, the wait, attempts at the same time, and the maximum capacity |
| **Passwords** | TC-N001-01 to TC-N001-16 | Unit | scrypt parameters, damaged or oversized hashes, length, Unicode, the weak password list and patterns |
| **Protection of secrets** | TC-N001-17 to TC-N001-19 | API, integration and database | Passwords and tokens are not in the responses, the log, the database file or its errors |
| **Access without a session** | TC-N001-20, TC-N001-21 | API | Every endpoint that is not public returns 401. Malformed JSON returns 422, and nothing is saved |
| **Request security** | TC-N001-22 to TC-N001-35 | API | Origin, host, other computers, proxy headers, response headers, HTTPS mode and its configuration |
| **API documentation** | TC-API-001 to TC-API-003 | API | The documented 422 and 503 have the same structure as the real responses, also in new account endpoints |
| **Web interface files** | TC-WEB-001 to TC-WEB-005 | API, static check of the files | The page and every file that it uses are served with the right type, files outside `app/static/` are not, the code has no external addresses or HTML insertion, and the API routes are preserved |

The database and API tests apply the migrations to their own temporary SQLite file inside `tests/`,
which is deleted when each test ends.

Execution status ([local and GitHub-hosted results](#continuous-integration) are different evidence):

| Change | Local verification | GitHub-hosted execution |
|---|---|---|
| Issue #28: database foundation | Passed | Passed for the pull request and for `main`. Confirmed by the Lead Engineer |
| Issue #30: customers and adapted health check tests | Passed | Passed for the pull request (run 50562322835) and for `main` (run 50562622352), with 61 tests |
| Issue #32: service order creation and lookup | Passed | Passed for the pull request (run 50566343602) and for `main` (run 50566591686), with 185 tests |
| Issue #34: web interface files | Passed | Passed for the pull request (run 50570988841) and for `main` (run 50571228975), with 212 tests |
| Issue #36: end-to-end tests | Passed, with 36 tests | The 212 tests in `tests/` passed for the pull request (run 51239132173) and for `main` (run 51239645158). The workflow did not include the end-to-end tests yet |
| Issue #38: end-to-end tests in GitHub Actions | Passed, with 212 and 36 tests | Passed for the pull request (run 51243191737) and for `main` (run 51246051554), with 212 and 36 tests. The [failure reporting](#failure-reporting-check) was also checked |
| Issue #41: authentication and sessions | Passed, with 398 and 68 tests | Passed for the pull request (run 51268314530) and for `main` (run 51268948520), with 398 and 68 tests |
| Issue #43: role-based authorization | Passed, with 474 and 78 tests | Passed for the pull request (run 51287953702) and for `main` (run 51289184307), with 474 and 78 tests |
| Issue #47: user account management | Passed, with 673 and 137 tests | Passed for the pull request (run 52635292942) and for `main` (run 52637569739), with 673 and 137 tests |
| Issue #49: order of the audit timestamps | Passed, with 715 and 137 tests | Passed for the pull request (run 52828551244) and for `main` (run 52830123837), with 715 and 137 tests |

The Lead Engineer also confirmed these manual checks of Issue #41, with the development database:

- It was backed up and migrated, and its two customers and three service orders were preserved.
- The first administrator was created, and could sign in.
- Signing out was synchronized between browser tabs.
- `GET /customers` without a session returned 401.

**Reported by the Lead Engineer on 2026-12-29, not verified by the team in another way:** the accounts of Carlos
and Laura were created manually in that database, with the local commands in PowerShell, and signing in through
the web portal worked. No credentials are recorded here.

The manual checks of the migration `f03e45b68996`, of account management and of Issue #49 are in the [closure of
Sprint 2](../PROJECT_STATUS.md#sprint-2-closure).

### Service order coverage

Passing these tests does not mean that the customer has approved the criteria. Those marked as pending in
[requirements.md](requirements.md) keep that mark.

| Criterion | State | Test cases |
|---|---|---|
| AC-001-1 | Partial. The priority and service details are covered, but scheduling information is not accepted yet | TC-001-01 |
| AC-001-2 | Covered through the API | TC-001-01, TC-001-07 |
| AC-001-3 | Covered. Without a session, or with another role, it is not possible to create orders | TC-011-05, TC-011-07, TC-016-25, TC-N001-20 |
| AC-002-1 to AC-002-3 | Covered with the internal rules in DEC-008 | TC-002-01 to TC-002-06 |
| AC-003-4 | Partial. Only the normalization is covered, not the comparison between orders | TC-003-05 |
| AC-003-5 | Covered | TC-003-09 |
| AC-004-1, AC-004-2 | Covered | TC-001-01, TC-004-01 to TC-004-04 |
| AC-004-3 | Covered with the internal format in DEC-008 | TC-004-01 |
| AC-007-1, AC-007-2 | Partial. The API and the web interface list every order, but there is no assignment or status change | TC-001-06 and [end-to-end tests](#web-interface-validation) |
| AC-007-3 | Covered, because technicians cannot sign in. It must be checked again when technicians have access | TC-016-39, TC-E2E-46 |

### Coverage of account management

The API part of [DEC-013](decisions.md#dec-013-user-account-management) has its tests in the
[implemented tests](#implemented-tests): transactions, credentials, sessions, audit, simultaneous changes and
migration. The "Usuarios" section has its own in the [end-to-end tests](#web-interface-validation).

### Authentication coverage

Only administrators and administrative operators can sign in for now
([DEC-012](decisions.md#dec-012-role-based-authorization)). As with the orders, passing these tests does not
mean that the customer has approved the criteria.

| Criterion | State | Test cases |
|---|---|---|
| AC-011-1 | Partial. The role decides the access, but technicians have none yet | TC-011-05 |
| AC-011-2 | Not covered. Technicians have no access to their orders yet | None |
| AC-011-3 | Covered for the eleven current operations | TC-011-02 to TC-011-07 |
| AC-011-4 | Partial. The eleven current operations follow DEC-012 and DEC-013. The final matrix is pending (OQ-06) | TC-011-05, TC-011-06 |
| AC-016-1 | Partial. Only for administrators and administrative operators | TC-016-14, TC-016-38, TC-E2E-23, TC-E2E-45 |
| AC-016-2, AC-016-9 | Covered | TC-016-16, TC-E2E-25 |
| AC-016-3 | Covered | TC-016-22, TC-E2E-28 |
| AC-016-4 | Covered. The test includes every endpoint, also future ones | TC-N001-20 |
| AC-016-5, AC-016-6 | Partial. Covered in the API and the interface for DEC-013. The final matrix is pending (OQ-06), and new administrative accounts need the local commands | TC-E2E-54 to TC-E2E-62, TC-016-49 to TC-016-56, TC-016-67 to TC-016-74, TC-011-05 |
| AC-016-8 | Partial. Only for the administrative roles | TC-011-05, TC-E2E-45 |
| AC-016-7, BR-030 | Covered | TC-016-16, TC-016-25, TC-016-27, TC-016-67, TC-016-71 |
| AC-N001-1 | Covered | TC-016-01, TC-N001-18 |
| AC-N001-2 | Not automated. Checked in the review of each change | None |
| AC-N001-3 | Covered for the current operations | TC-N001-20, TC-011-02, TC-011-07 |
| AC-N001-4 | Covered | TC-016-22, TC-016-25 |

**Technicians: 401 and 403.** Both results are correct, but they come from different situations:

| Situation | Result | Test cases |
|---|---|---|
| Real application: a technician signs in, or uses a session saved directly in the database | 401 | TC-016-39, TC-011-08, TC-E2E-46 |
| Synthetic user, who replaces the check of the session only inside a test | 403 | TC-011-02, TC-011-05, TC-011-07 |

The 403 shows that the permissions would reject a technician even if the session did not. It does not mean that
technicians can sign in.

**Real and synthetic situations of an operator.** Both administrative roles have every permission, so an
operator cannot get a 403 in normal use:

| Situation | Evidence | Test cases |
|---|---|---|
| An operator signs in with a password, works with customers and orders, and signs out | **Available workflow**, with nothing simulated | TC-E2E-45 |
| An operator without one of the permissions | **Synthetic.** The test removes the permission from its own server, which then really answers 403 | TC-E2E-47 to TC-E2E-50, TC-E2E-52 |

**Browser history and cache.** The evidence is not the same for each situation:

| Situation | Evidence | Test case |
|---|---|---|
| Back and forward inside the application, after signing out | **Verified in real Chromium navigation** | TC-E2E-38 |
| Back from another page after the session ended, when the browser loads the page again | **Verified in real Chromium navigation** | TC-E2E-39 |
| Back to a page that the browser kept complete in memory (*back/forward cache*) | **Only simulated.** Playwright disables this cache, so the test sends the events `pagehide` and `pageshow`. It shows that the page reacts to them, not that a browser behaves in that way | TC-E2E-40 |
| Any of these in Firefox, Safari or a mobile browser | **Not verified** | None |

A separate trial tried to enable that cache in Chromium. The browser loaded the page again instead of using
it, so the trial did not verify it either. To check it manually, use a normal browser: sign in, open another
site in the same tab, sign out from another tab, and go back. The sign-in form must appear without any data.

### Web interface validation

The [end-to-end tests](../README.md#run-the-end-to-end-tests) in `e2e/` use the interface in Chromium with
Playwright ([DEC-009](decisions.md#dec-009-end-to-end-testing-approach)). They are 137 tests, separate from
those in `tests/`: 118 use the browser, and 19 check the test environment. In 45 of the 118, a response or an
event is simulated or delayed.

**With the real server and database** (`test_customers.py`, `test_orders.py`, `test_authentication.py`,
`test_authorization.py` and `test_users.py`):

| Test case | Scenario |
|---|---|
| TC-E2E-01 | Navigation between the views, and empty lists |
| TC-E2E-02 | Registration of a customer, saved data and details after reloading |
| TC-E2E-03, TC-E2E-08 | Mandatory fields of customers and orders. Nothing is sent |
| TC-E2E-04 | Search by name and by phone, and without results |
| TC-E2E-06 | HTML entered as data is shown as text |
| TC-E2E-07 | Creation of an order with its eight fields, saved data and details after reloading |
| TC-E2E-09 | Spanish labels of every category and priority |
| TC-E2E-10 | The selected customer no longer exists (404). The test deletes it from its own database, because the API cannot |
| TC-E2E-12 | The server is stopped. The errors are explained and the values are kept |
| TC-E2E-14 | Registration with the keyboard, closing with Escape and return of the focus |
| TC-E2E-15 | Creation of an order at 375 pixels wide, without horizontal scrolling |
| TC-E2E-23 | Sign-in. The data is only requested afterwards |
| TC-E2E-24 | The browser storage has no password, token or data, and scripts cannot read the cookie |
| TC-E2E-25 to TC-E2E-27 | Rejected credentials, mandatory fields and too many attempts |
| TC-E2E-28 | Sign-out ends the session in the server, and removes the data |
| TC-E2E-29 to TC-E2E-31 | The session ends during a search, during a registration, and without any action. The clock of the page is moved forward in the last one |
| TC-E2E-34 | Signing out or in affects the other tabs |
| TC-E2E-38, TC-E2E-39 | [Browser history](#authentication-coverage) after the session ended |
| TC-E2E-41 | Sign-in and sign-out with the keyboard |
| TC-E2E-42 | Five screen sizes, from 320 to 1280 pixels wide, without horizontal scrolling |
| TC-E2E-45 | Complete work of an administrative operator: sign-in, registration, search and details of customers, creation and details of an order, and sign-out |
| TC-E2E-46 | An operator becomes a technician: the session ends, and signing in again is rejected. The test changes the role in its own database |
| TC-E2E-47 | [Synthetic](#authentication-coverage) rejection of a list and a detail. The session continues |
| TC-E2E-48, TC-E2E-49 | [Synthetic](#authentication-coverage) rejection of a customer and an order. Nothing is saved, the values are kept, and they can be sent again |
| TC-E2E-50 | After a [synthetic](#authentication-coverage) 403, the other tabs continue. A later 401 or sign-out ends all of them |
| TC-E2E-53 | Orders are still the initial view. An operator without technicians sees an empty list |
| TC-E2E-54 | Registration of a technician, its audit record, and details after reloading |
| TC-E2E-55 | A change that is canceled in three ways sends nothing |
| TC-E2E-56 | A technician is deactivated and reactivated. The state persists after reloading, and is audited |
| TC-E2E-57 | Technicians with the same name are distinguished by their number, also in the confirmation |
| TC-E2E-58 | Long names, Unicode and HTML, at 320 and 1280 pixels wide |
| TC-E2E-59 | The own account has no actions, and is the one that the API protects. It is recognized by the username, also with a repeated name |
| TC-E2E-60 | An operator manages technicians, and never sees other accounts or role controls |
| TC-E2E-61 | Deactivating an operator ends their open page. After reactivating, they need a new password |
| TC-E2E-62 | Role changes in both directions, their explanation and their audit records |
| TC-E2E-63 | The session ends with the detail or a confirmation open. Nothing is saved, and the data is removed |
| TC-E2E-64 | Another person changed the account. Canceling shows its current state, and a repeated change is not audited again |
| TC-E2E-65 | 503 with a real lock of the database. Nothing is saved, and the same change works later |
| TC-E2E-66 | A complete change with the keyboard. The confirming button is never focused by itself |
| TC-E2E-67 | Five screen sizes, from 320 to 1280 pixels wide. The account, the first consequence and the buttons are visible without scrolling |
| TC-E2E-74 | Only the confirmation of a deactivation is red. Its text has enough contrast |
| TC-E2E-75 | Ordinary usernames stay in one line with the panel open, and a long one is divided after a separator |
| TC-E2E-76 | A complete change with the keyboard at the page sizes of a 200% zoom |

**With simulated or delayed responses or events** (`test_simulated_responses.py`, marked as `simulated`). They
check the reaction of the interface, not that the server or the browser behave in that way:

| Test case | Scenario | What is simulated |
|---|---|---|
| TC-E2E-05 | An old search does not replace a newer one | The old response, which is also delayed |
| TC-E2E-11 | Responses 422 and 500: message, values kept and a single request | The response to the registration |
| TC-E2E-13 | A repeated submission creates one record | Only the delay. The real server saves the record |
| TC-E2E-32, TC-E2E-33 | The session cannot be checked, at its end or when the page is opened | The failure of the request |
| TC-E2E-35 | A failed sign-out keeps every tab locked, also after reloading | The failure of the request |
| TC-E2E-36 | The data is removed before the server confirms the sign-out | Only the delay |
| TC-E2E-37 | A list, a detail and a registration that arrive after signing out are not shown | The failed sign-out, and the delay of the real responses |
| TC-E2E-40 | A page kept by the browser has no data, and is loaded again | The two events of the browser |
| TC-E2E-43 | A long name of a user, or one with HTML, is shown as text | The session |
| TC-E2E-44 | A sign-in that is accepted after signing out in another tab does not cancel it, or show the data | The delay of the sign-in, and the failed sign-out in one of its two cases |
| TC-E2E-51 | A 403 when signing in or checking the session is not explained as a missing permission | The response |
| TC-E2E-52 | A 403 that arrives after signing out does not change the locked page | The failed sign-out, and the delay. The 403 comes from the server, with a [synthetic](#authentication-coverage) situation |
| TC-E2E-68 | Responses 403, 404, 409 and 422 to an account change: message, updated list and a single request | The response |
| TC-E2E-69 | Unknown result of an account change, with a 500 or without a response. It cannot be sent again until the account is verified, also if the verification fails | The response. In half of its cases, the real server saves the change |
| TC-E2E-70 | Responses 422 and 503 to the registration of a technician. The name is kept | The response |
| TC-E2E-71 | A repeated submission creates one technician, and changes the account once | Only the delay |
| TC-E2E-72 | A late detail does not replace another, and another change cannot start while one is pending | The late detail, and the delay of the change |
| TC-E2E-73 | A change that finishes after signing out does not show data | The failed sign-out, and the response |
| TC-E2E-77 | An unknown role change is verified once, and a late verification does not replace another account | The lost response, and the delay of the verification |
| TC-E2E-78 | Unknown registration of a technician, with a 500 or without a response, at 320 and 1280 pixels wide. The form is locked until the list is loaded and the user decides | The response. In half of its cases, the real server saves the technician |
| TC-E2E-79 | A technician with the same name is not taken as the registration | The lost response |
| TC-E2E-80 | The list is reviewed once, and a late answer does not close another panel | The lost response, and the delay of the list |

**Test environment** (`test_environment.py`, without a browser). A disposable file takes the place of the
development database:

| Test case | Scenario |
|---|---|
| TC-E2E-16, TC-E2E-18 to TC-E2E-20 | Only databases in the temporary folder of the tests can be opened. Any other is refused, as an absolute or relative path, or as a `file:` address |
| TC-E2E-17 | The server starts with an empty database, and frees its port when it stops |
| TC-E2E-21, TC-E2E-22 | A server that fails, or does not start in time, leaves no thread or open port |

Every test with a browser also fails if the page has a script error or sends a request to another address.
The tests wait for conditions, not for fixed times, and find the elements by their accessible role, label or
text, which are the ones that assistive technologies use. Before using a delayed request, they wait until it was
intercepted, with a time limit, because the page can show a change before sending it.

Limitations:

- They use an emulated mobile size, not a real device.
- The protection of the development database does not detect `ATTACH DATABASE`, which nothing uses.

The Lead Engineer also validated manually, for Issue #34, customer registration and search, order creation
and details, mandatory fields, persistence after reloading, and the responsive layout with Chrome DevTools.

These scenarios still need manual verification:

- Other browsers, such as Firefox and Safari, and real mobile devices.
- A page kept in the back/forward cache of a real browser.
- Sign-in with a real password manager.
- HTTPS mode with a real certificate.
- A screen reader and high contrast. The 200% zoom is only tested in "Usuarios", with the size that the page has
  with that zoom, not with the zoom of the browser.
- Long lists and very long texts. With the panel open, between about 1201 and 1240 pixels wide, a name can be
  divided inside a word.
- An unknown result when the server is still processing the request: it could be saved after "Verificar estado"
  or "Revisar lista".

### API testing approach

The API tests call the application with the HTTPX `AsyncClient` and `ASGITransport`
([DEC-007](decisions.md#dec-007-api-testing-approach)). They replace the application's database session
with one for the isolated database.

This approach has limitations:

- **No server or network:** Uvicorn, ports and real connections are not tested. The addresses of other
  computers and the HTTPS mode are simulated.
- **No startup or shutdown code:** `ASGITransport` does not run it. The application has none yet.
- **Unexpected errors:** they are raised in the test, instead of being returned as a response with
  status 500.
- **One backend:** the tests only run with asyncio, not with the other backend that AnyIO supports.

## Critical workflow coverage

These workflows are preliminary, pending final MVP prioritization.

| # | Workflow | Requirements and rules | Main risks to test | Levels |
|---|---|---|---|---|
| 1 | User authentication and role-based permissions | FR-011, FR-016, NFR-001, BR-024 to BR-030 | Access without authentication, with a deactivated account, to another technician's orders, or without using the interface | API, integration, end-to-end |
| 2 | Service order creation and mandatory field validation | FR-001, FR-002, FR-004, BR-001, BR-002, BR-004 | Missing or invalid fields, repeated order numbers, partially saved orders | Unit, API, integration, end-to-end |
| 3 | Potential duplicate detection and operator decisions | FR-003, BR-005 to BR-009 | Missed duplicates, incorrect warnings, creation blocked by a warning | Unit, integration, API, end-to-end |
| 4 | Technician assignment and service status transitions | FR-005, FR-006, FR-010, FR-013, BR-003, BR-010 to BR-023, BR-033, BR-039 | Overlapping services, invalid transitions, inactive technicians, completion without `completion_notes` | Unit, integration, API, end-to-end |
| 5 | Data persistence and order modification history | FR-012, FR-017, NFR-004, BR-034 to BR-038, BR-045 to BR-048 | Changes without history, altered history, inconsistent data after a failure, historical contact information overwritten | Integration, API |
| 6 | Excel export | FR-009 | Values that differ from the system, files that Excel cannot open, export by a technician | Integration, API, manual |

## Requirements traceability

Each test case references the acceptance criteria and business rules that it covers. A test case has
an identifier in the form `TC-<requirement>-<number>`.

### Example: FR-003, duplicate order detection

These are example scenarios, not a complete or executed set of test cases.

| Test case | Type | Scenario | Expected result | Criteria | Rules | Level |
|---|---|---|---|---|---|---|
| TC-003-01 | Positive | New order with the same address and service category as an active order | Warning before creation | AC-003-1 | BR-006, BR-007 | Integration |
| TC-003-02 | Positive | As TC-003-01, with a different customer name | Warning before creation | AC-003-2 | BR-007 | Integration |
| TC-003-03 | Negative | The only matching order is Completed or Canceled | No warning | AC-003-3 | BR-009 | Integration |
| TC-003-04 | Boundary | One matching order is Completed and another is active | Warning before creation | AC-003-3 | BR-007, BR-009 | Integration |
| TC-003-05 | Boundary | Addresses that differ only in "Calle" or `Cll`, or in "Carrera" or `Cr` | Treated as matching | AC-003-4 | BR-005 | Unit |
| TC-003-06 | Negative | Same primary address, with different explicitly identified units | No warning | AC-003-1 | BR-006 | Integration |
| TC-003-07 | Negative | Same address, with a different service category | No warning | AC-003-1 | BR-006 | Integration |
| TC-003-08 | Boundary | Same address and category, with the address complement missing | TBD (BQ-02) | AC-003-1 | BR-007 | Integration |
| TC-003-09 | Positive | An order is created with an address that needs normalization | The original and normalized addresses are both saved | AC-003-5 | BR-005 | Integration |
| TC-003-10 | Positive | The operator cancels after a warning | No order is created | AC-003-6 | BR-008 | End-to-end |
| TC-003-11 | Positive | The operator proceeds after a warning | The order is created | AC-003-7 | BR-008 | End-to-end |
| TC-003-12 | Boundary | Two operators create matching orders at the same time | TBD ([architecture](architecture.md#data-consistency-and-error-handling)) | AC-003-1 | BR-007 | Integration |

AC-003-1 and AC-003-4 are still marked as pending in `requirements.md`, so the expected results that
depend on them are preliminary.

## Test environments and data

| Environment | Purpose | Database |
|---|---|---|
| **Automated tests** | Run on the developer's computer and in GitHub Actions | Isolated SQLite test database |
| **Manual testing** | Exploratory testing by the Lead Engineer | Separate from the automated test database |

- Automated tests never use the development or demonstration databases.
- All test data is fictional. Real customer data and production credentials are never used (NFR-006).
- Test accounts cover the three preliminary roles and a deactivated account. Technician
  accounts are only used to check that they are rejected.
- Test passwords are random in each run, and are not saved in the repository.
- If PostgreSQL is adopted later, the integration and database tests must also run against it, because
  its behavior differs from SQLite.

## Defects and regression

1. **Report:** record the defect in GitHub Issues with the steps to reproduce it, the expected and
   actual results, the environment, and the affected requirement or rule.
2. **Prioritize:** the Lead Engineer decides its priority.
3. **Correct:** reproduce the defect with an automated test where practical, and then correct it.
4. **Verify:** run the new test and the related existing tests. The Lead Engineer confirms the
   correction.
5. **Prevent:** keep the new test as a regression test.

If the expected behavior is not defined, the issue becomes an open question and not a defect.
Screenshots and data attached to a report must be fictional.

## Feature acceptance and quality gates

These gates are preliminary. A feature is ready for acceptance when:

- Its acceptance criteria are covered by automated tests, or by a documented manual check.
- Its tests include the relevant positive, negative and boundary scenarios.
- All automated tests pass, including the existing ones, both locally and in the
  [CI workflow](#continuous-integration).
- It has no known defects that prevent meeting its acceptance criteria, unless the Lead Engineer
  accepts them.
- The affected documentation is updated (AC-N005-2).
- The Lead Engineer has reviewed it.

A criterion marked as pending cannot be reported as verified until its open question is resolved.
Passing these internal gates does not replace customer approval.

## Continuous integration

The [CI workflow](../.github/workflows/ci.yml) is the automated quality gate. It runs in GitHub Actions
for pull requests that target `main` and for pushes to `main`. It has two jobs, which run at the same time
and do not depend on each other:

| Job | Tests | Time limit |
|---|---|---|
| **Python tests** | `tests/` | 10 minutes |
| **End-to-end tests** ([DEC-010](decisions.md#dec-010-end-to-end-tests-in-github-actions)) | `e2e/`, in Chromium without a visible window | 15 minutes, with 5 for the tests |

A job fails if the dependencies or the browser cannot be installed, if the dependencies are not compatible,
or if any of its tests fails.

When end-to-end tests fail, their screenshots and traces are uploaded as an artifact for seven days. Only the
59 tests that use the browser produce them, so a failure in the other 19 shows a warning instead. The
artifact can be missing or incomplete after a time limit, and is not uploaded if the run is canceled. The
[README](../README.md#continuous-integration) explains how to use it.

The traces can include the password and the session of a test account. Both are random, and only exist in the
temporary database of that test.

#### Failure reporting check

For Issue #38, a temporary branch included a test that failed on purpose (run 51244292878). Its pull request
was closed without merging:

| Check | Result |
|---|---|
| **Python tests** | Passed, with 212 tests |
| **End-to-end tests** | Failed as expected: 1 failed and 36 passed |
| **Artifact** | `e2e-failures-1`, created on 2026-12-23 and kept for seven days |

Local and GitHub-hosted results are different evidence:

| Execution | Environment | What it shows |
|---|---|---|
| **Local verification** | The developer's computer and its `.venv` | The change works there. It gives quick feedback before pushing |
| **GitHub-hosted execution** | A clean Windows machine for each run, with Python 3.14.10 | The committed files work without depending on the developer's computer |

A local result does not replace the GitHub-hosted one. The CI gate is met only when the workflow run
for that change has finished successfully in GitHub.

Limitations:

- The end-to-end tests only run on Windows, and without a visible window.
- The workflow reports failures, but does not block a merge by itself. Requiring it needs a change in
  the repository settings, which is TBD.

## Outstanding questions

| Question | Affects |
|---|---|
| 36 of the 97 acceptance criteria are marked as pending. Which can be updated with the decisions already recorded in [business-rules.md](business-rules.md)? | All workflows |
| Which workflows are confirmed for the final MVP (OQ-26)? | All workflows |
| Does the customer approve the validation criteria for each mandatory field (OQ-01)? | Workflow 2 |
| When is a warning shown if the address complement is missing (BQ-02)? | Workflow 3 |
| What should happen when simultaneous operations conflict? | Workflows 3 and 4 |
| Photographic evidence is a completion requirement (BR-040), but its storage is not defined. Is it part of the completion tests for the MVP? | Workflow 4 |
| Which records and fields does the export include (OQ-16)? | Workflow 6 |
| Which tool, environment and dataset will be used to measure performance? None of the approved testing tools was selected for this. | NFR-002 |
| Which browsers and mobile devices must be tested? | NFR-003 |
| Who organizes the prototype evaluation with Laura and two technicians, and what are its success criteria? | Customer evaluation |
