
# 3D Print Lab Inventory System — Design Specification

## 1. Project Overview

The 3D Print Lab Inventory System is a full-stack web application designed to manage filament inventory, 3D printers, and print requests for a school 3D printing lab.

The application is intended for a small group of teachers, administrators, and students. Its design prioritizes accurate inventory tracking, straightforward workflows, and an auditable history of inventory changes.

### 1.1 Primary Goals

The system must:

- Track filament at the level of individual spools rather than only tracking material types.
- Track the amount of filament remaining on each spool.
- Allow print requests to be created and managed through a defined workflow.
- Check filament availability before allocating filament to a request.
- Prevent multiple requests from reserving more filament than is available.
- Track which printer a spool is assigned to.
- Maintain a history of inventory changes and important actions.
- Provide a dashboard for viewing relevant lab information.
- Remain simple enough to maintain and operate on a small local network.

### 1.2 Design Principles

The application follows several important principles:

1. **The backend is authoritative.** The frontend must never be trusted to enforce inventory rules by itself.
2. **Inventory history matters.** Changes to physical inventory should be recorded rather than silently overwriting historical information.
3. **Reservations are not physical usage.** Filament allocated to a print request is not considered consumed until usage is recorded.
4. **Derived values should remain consistent.** Current inventory, reserved quantities, and availability should be calculated from their underlying records.
5. **Keep the system understandable.** Avoid unnecessary infrastructure and complexity for a small school lab.
6. **Protect existing data.** Application updates must not accidentally overwrite or delete the production SQLite database.

---

## 2. Application Architecture

### 2.1 Technology Stack

| Component | Technology | Responsibility |
|---|---|---|
| Frontend | React | User interface |
| Frontend language | TypeScript | Type safety and application logic |
| Frontend build tool | Vite | Development server and production builds |
| Backend | Python / FastAPI | API endpoints and business rules |
| ASGI server | Uvicorn | Runs the FastAPI application |
| ORM | SQLAlchemy | Database access and object-relational mapping |
| Database | SQLite | Persistent application data |
| Web server | Nginx | Serves the frontend and proxies API requests |
| Process management | systemd | Runs the backend automatically |
| Browser | Chromium | Local kiosk interface |

### 2.2 High-Level Architecture

The application uses a client-server architecture.

```text
                  User
                   |
                   v
           React / TypeScript
                   |
              HTTP Requests
                   |
                   v
               FastAPI
          +--------+--------+
          |        |        |
          v        v        v
       Routes   Validation  Business
                            Logic
                   |
                   v
               SQLAlchemy
                   |
                   v
                SQLite
```

The frontend handles presentation and user interaction. The backend handles validation, calculations, and database operations.

The frontend communicates with FastAPI through HTTP API requests. SQLAlchemy provides the interface between the backend and SQLite.

### 2.3 Backend Responsibilities

FastAPI is responsible for:

- Receiving and validating API requests.
- Enforcing inventory and reservation rules.
- Calculating current inventory and availability.
- Managing spool and printer information.
- Managing print requests.
- Recording inventory and reservation events.
- Returning data to the frontend.
- Rejecting invalid operations before they modify the database.

The backend must independently validate every operation, even if the frontend already checked whether the operation appeared valid.

A user should not be able to bypass an inventory restriction by manually sending an API request.

### 2.4 Frontend Responsibilities

React and TypeScript are responsible for:

- Displaying inventory and printer information.
- Displaying print requests and their statuses.
- Providing forms for creating and updating records.
- Displaying relevant inventory history.
- Showing loading, empty, and error states.
- Communicating with the backend.
- Providing feedback when an operation succeeds or fails.

The frontend may perform calculations for display purposes, but the backend remains the authoritative source for whether an operation is permitted.

### 2.5 Database Architecture

SQLite is used as the application's persistent database.

SQLAlchemy centralizes database access and provides a consistent way for the backend to interact with stored records.

The application does not currently require a separate database server. SQLite is appropriate for the expected number of users and relatively low volume of simultaneous operations.

A future migration to another database is possible, but would require testing and potentially changes to configuration, database behavior, and schema management.

---

## 3. Domain Model

The application contains several primary entities.

### 3.1 Material

A material represents a type of filament.

```text
Material
├── id
├── name
└── color (optional)
```

Examples include:

- PLA
- PETG
- ABS
- TPU

Materials describe the type of filament. They do not represent individual physical spools.

### 3.2 Spool

A spool represents one physical roll of filament.

```text
Spool
├── id
├── material_id
├── original_filament_weight
├── empty_spool_weight
└── low_stock_threshold
```

Each spool belongs to a material.

Multiple spools may belong to the same material and color while having different remaining weights.

The spool record contains relatively stable information. Its current filament quantity and current printer assignment are derived from inventory events.

The distinction between a material and a spool is important: two spools of the same material are still separate inventory items.

### 3.3 Machine

A machine represents a physical 3D printer.

```text
Machine
├── id
├── name
└── status
```

The machine status is a simple operational field, such as online or offline.

Spool assignment is tracked separately through inventory events.

### 3.4 Print Request

A print request represents a project submitted for printing.

```text
PrintRequest
├── id
├── requested_by
├── project_name
├── material_id
├── amount_required
└── status
```

The request contains information about the project and the amount of filament required.

A request can have one or more filament reservations. This allows a request's allocation to be represented separately from the request itself.

The request status describes its progress through the printing workflow.

Initial status values:

- `Pending`
- `Approved`
- `Printing`
- `Complete`
- `Rejected`

The exact transitions permitted between statuses should be enforced by the backend.

---

## 4. Event-Based Inventory Design

### 4.1 Why Events Are Used

The system uses an event-based approach for inventory tracking.

Instead of treating the current filament weight as the only important value, the application records changes that affect the spool.

For example:

```text
Spool created:       +1000g
Filament used:        -150g
Weight adjustment:    -25g
----------------------------
Current inventory:    825g
```

This provides a history of how the current inventory value was reached.

It also makes it possible to investigate mistakes and understand when inventory changed.

The application uses two separate event streams:

1. Inventory events, which describe physical changes to a spool.
2. Reservation events, which describe filament allocated to print requests.

Keeping these streams separate prevents reserved filament from being confused with filament that has actually been used.

### 4.2 Inventory Events

Inventory events describe changes to a physical spool.

Conceptual structure:

```text
InventoryEvent
├── id
├── spool_id
├── event_type
├── quantity_change
├── machine_id
├── user_id
├── related_event_id
├── related_request_id
├── note
└── created_at
```

Fields such as `quantity_change`, `machine_id`, and related identifiers may be nullable when they do not apply to a particular event type.

#### Inventory Event Types

| Event | Purpose |
|---|---|
| `SPOOL_CREATED` | Records the initial filament quantity when a spool is added. |
| `FILAMENT_USED` | Records filament physically consumed from a spool. |
| `WEIGHT_ADJUSTMENT` | Records a manual change after weighing or checking a spool. |
| `SPOOL_CORRECTION` | Records a correction to an earlier event without deleting the original. |
| `ASSIGNED_TO_MACHINE` | Records that a spool was assigned to a printer. |
| `REMOVED_FROM_MACHINE` | Records that a spool was removed from a printer. |
| `SPOOL_ARCHIVED` | Optional future event for retiring a spool from active inventory. |

A `SPOOL_CREATED` event establishes the starting inventory of a spool.

A `FILAMENT_USED` event normally contains a negative quantity.

A `WEIGHT_ADJUSTMENT` event may increase or decrease the calculated inventory.

A `SPOOL_CORRECTION` event compensates for an incorrect historical event. It should reference the event being corrected.

Machine assignment events do not change filament weight.

### 4.3 Reservation Events

Reservation events describe filament allocated to a print request.

They do not represent physical filament consumption.

Conceptual structure:

```text
ReservationEvent
├── id
├── spool_id
├── print_request_id
├── event_type
├── amount
├── user_id
├── related_event_id
└── created_at
```

#### Reservation Event Types

| Event | Purpose |
|---|---|
| `RESERVATION_CREATED` | Allocates filament from a spool to a print request. |
| `RESERVATION_RELEASED` | Releases a previously active reservation. |
| `RESERVATION_FULFILLED` | Marks a reservation as consumed through the fulfillment process. |

A reservation is associated with both a spool and a print request.

A request may have multiple reservations, including reservations against different spools. Each allocation must be validated independently against the available filament on its spool.

A reservation does not reduce the physical inventory total. It only reduces the amount of filament available for other requests.

---

## 5. Core Inventory Calculations

The following calculations define how the system determines the current state of inventory.

### 5.1 Current Filament

Current filament is calculated by adding all inventory quantity changes for a spool.

```text
Current Filament =
    SUM(quantity_change)
    for all inventory events belonging to the spool
```

Example:

```text
SPOOL_CREATED:       +1000g
FILAMENT_USED:        -150g
WEIGHT_ADJUSTMENT:     -25g

Current Filament = 825g
```

### 5.2 Reserved Filament

Reserved filament is calculated from reservation events.

```text
Reserved Filament =
    SUM(RESERVATION_CREATED amounts)
    - SUM(RESERVATION_RELEASED amounts)
    - SUM(RESERVATION_FULFILLED amounts)
```

Only active reservations count toward the reserved total.

A released or fulfilled reservation no longer reduces available filament.

### 5.3 Available Filament

Available filament represents the quantity that can still be allocated to another request.

```text
Available Filament =
    Current Filament - Reserved Filament
```

Example:

```text
Current Filament:   825g
Reserved Filament:  300g
------------------------
Available Filament: 525g
```

### 5.4 Machine Assignment

The current machine assignment is derived from the latest valid assignment event for a spool.

```text
Current Machine =
    The machine identified by the latest valid
    ASSIGNED_TO_MACHINE or REMOVED_FROM_MACHINE event.
```

An assignment event sets the current machine.

A removal event clears the current machine.

### 5.5 Derived State

The following values should not be treated as independent sources of truth:

- Current filament weight.
- Reserved filament.
- Available filament.
- Current machine assignment.

They should be calculated from the underlying records and events.

This prevents a stored inventory total from disagreeing with the history used to produce it.

---

## 6. Business Rules and Invariants

The backend must enforce the following rules before inserting events or changing records.

### 6.1 Inventory Rules

- Current filament must never fall below zero.
- Filament usage cannot exceed the current physical filament on a spool.
- A weight adjustment must produce a valid resulting inventory quantity.
- A spool's inventory history must remain available for auditing.
- Inventory events must not be silently edited or deleted.

Example:

```text
Current filament: 80g
Attempted usage:  100g
Shortfall:         20g

Result: Reject the operation.
```

### 6.2 Reservation Rules

- A reservation cannot exceed the available filament on its spool.
- A reservation must reference a valid spool and print request.
- A released reservation cannot be released again.
- A fulfilled reservation cannot be fulfilled again.
- A reservation must not be counted as active after it has been released or fulfilled.
- Availability must be checked again when a reservation is fulfilled.

Example:

```text
Current filament:  500g
Existing reserved: 100g
Available:         400g

New reservation:  450g

Result: Reject the reservation.
```

### 6.3 Machine Assignment Rules

- A spool cannot be assigned to two machines simultaneously.
- A spool already assigned to one machine must be removed before it can be assigned to another.
- Removing a spool must clear its current assignment.
- Machine assignment changes must be recorded in the inventory history.

### 6.4 Correction Rules

Historical events should not be silently overwritten.

If an event contains incorrect information, the system should record a compensating correction that references the original event.

The original event remains available for auditing.

The user interface should describe this operation as correcting an event rather than editing or deleting historical inventory.

---

## 7. Reservation and Fulfillment Workflow

### 7.1 Creating a Reservation

When a print request needs filament:

1. The user selects a compatible spool.
2. The backend calculates the spool's current filament.
3. The backend calculates existing active reservations.
4. The backend determines the available filament.
5. The requested amount is compared with availability.
6. If sufficient filament exists, a `RESERVATION_CREATED` event is recorded.
7. If insufficient filament exists, the operation is rejected.

```text
Print Request
     |
     v
Select Spool
     |
     v
Calculate Availability
     |
     v
Enough Filament?
   /       \
  No        Yes
  |          |
Reject    Create Reservation
             |
             v
       Update Derived
        Availability
```

### 7.2 Multiple Spool Allocations

A print request may require more filament than one spool can provide.

The reservation model supports allocating filament from more than one compatible spool by creating separate reservation records for the same request.

For example:

```text
Print Request: 600g

Spool A: 400g reserved
Spool B: 200g reserved

Total reserved: 600g
```

Each spool must independently have enough available filament for its allocation.

The sum of active allocations should be visible when determining whether the request has enough filament reserved.

### 7.3 Reservation Release

A reservation may need to be released if a request is cancelled, changed, or no longer requires the allocated filament.

When a reservation is released:

1. The backend verifies that the reservation is active.
2. A `RESERVATION_RELEASED` event is recorded.
3. The reservation is no longer included in the active reserved total.
4. Available filament is recalculated.

Releasing a reservation does not change physical filament inventory.

### 7.4 Reservation Fulfillment

Fulfillment is the point where planned filament usage becomes physical inventory usage.

The operation must update both event streams.

When a reservation is fulfilled:

1. Verify that the reservation exists.
2. Verify that the reservation is still active.
3. Recalculate the spool's current filament and availability.
4. Verify that the reserved amount can still be consumed.
5. Create a `FILAMENT_USED` inventory event with a negative quantity.
6. Create a `RESERVATION_FULFILLED` event.
7. Commit both events together in one database transaction.

Both events must succeed or neither should be saved.

#### Fulfillment Example

Before fulfillment:

```text
Physical filament: 643g
Reserved filament: 400g
Available filament: 243g
```

After fulfilling the 400g reservation:

```text
Physical filament: 243g
Reserved filament:   0g
Available filament: 243g
```

The reservation no longer reduces availability because the corresponding physical usage has now been recorded.

This prevents the same filament from being counted twice.

---

## 8. Transaction and Concurrency Rules

Inventory validation and database writes must be handled safely.

### 8.1 Transaction Boundaries

The backend must not perform an availability check and then insert an event as two unrelated operations.

The validation and resulting database changes should occur within a single transaction.

Otherwise, two requests could both read the same available quantity and both attempt to reserve it.

Example:

```text
Available filament: 500g

Request A checks availability: 500g
Request B checks availability: 500g

Request A reserves: 400g
Request B reserves: 400g

Without safe transaction handling:
Total reserved = 800g
```

This would over-commit the spool.

### 8.2 Required Behavior

- Validate the current state before inserting events.
- Keep related writes in the same transaction.
- Roll back the transaction if any part of the operation fails.
- Recalculate availability when creating and fulfilling reservations.
- Prevent duplicate fulfillment.
- Test concurrent reservation attempts.

SQLite is suitable for the expected initial workload, but write contention and transaction behavior must still be tested.

### 8.3 Fulfillment Atomicity

The following operations must be atomic:

```text
RESERVATION_FULFILLED
          +
FILAMENT_USED
          |
          v
     One Transaction
          |
      +---+---+
      |       |
    Commit  Rollback
```

A fulfillment must never leave the reservation marked as fulfilled without recording its corresponding physical filament usage.

---

## 9. Print Request Lifecycle

Print requests have a status that describes their progress.

Initial status model:

```text
Pending
   |
   v
Approved
   |
   v
Printing
   |
   v
Complete
```

A request may also be rejected.

The backend should validate status changes rather than accepting arbitrary status values from the frontend.

### 9.1 Status Responsibilities

| Status | Meaning |
|---|---|
| `Pending` | The request has been submitted and is awaiting review. |
| `Approved` | The request has been accepted for printing. |
| `Printing` | The print is currently in progress. |
| `Complete` | The print has finished. |
| `Rejected` | The request was not accepted. |

Reservation handling should remain separate from request status.

For example, changing a request's status should not automatically consume filament unless the corresponding fulfillment operation is explicitly performed.

The application should also ensure that active reservations are handled appropriately when a request is rejected or otherwise cancelled.

---

## 10. API Design

The frontend communicates with FastAPI through REST API operations.

The following represents the logical API operations in the design. It is not a guarantee that every route below currently exists with exactly this path or method.

The running application's FastAPI OpenAPI documentation at `/docs` is the source of truth for the implemented API.

### 10.1 Spool Operations

| Method | Logical Route | Purpose |
|---|---|---|
| POST | `/spools` | Create a spool and record its initial inventory. |
| GET | `/spools` | Retrieve spools and their derived inventory state. |
| GET | `/spools/{id}` | Retrieve spool details and history. |
| POST | `/spools/{id}/weight` | Record a usage or weight adjustment. |
| POST | `/spools/{id}/correct` | Record a correction. |
| POST | `/spools/{id}/assign` | Assign a spool to a machine. |
| POST | `/spools/{id}/unassign` | Remove a spool from a machine. |

### 10.2 Machine Operations

| Method | Logical Route | Purpose |
|---|---|---|
| POST | `/machines` | Create a machine. |
| GET | `/machines` | Retrieve machines and their current assignments. |

### 10.3 Print Request Operations

| Method | Logical Route | Purpose |
|---|---|---|
| POST | `/requests` | Create a print request. |
| GET | `/requests` | Retrieve print requests. |
| POST | `/requests/{id}/reserve` | Allocate filament to a request. |
| POST | `/requests/{id}/release` | Release an active reservation. |
| POST | `/requests/{id}/fulfill` | Fulfill a reservation and record physical usage. |

### 10.4 API Validation

Every operation that changes inventory or reservations must be validated by the backend.

The API should return useful error information when an operation fails.

Examples include:

- Insufficient available filament.
- Spool does not exist.
- Machine does not exist.
- Spool is already assigned.
- Reservation is no longer active.
- Reservation has already been fulfilled.
- Requested quantity is invalid.

The frontend should display these errors in a way that helps the user understand what needs to be corrected.

---

## 11. User Interface Design

The frontend is built with React and TypeScript.

Its purpose is to make inventory and print-request operations understandable to students and teachers without requiring them to interact directly with the database or API.

### 11.1 Main Application Areas

The application includes the following functional areas:

- **Dashboard:** Provides an overview of lab inventory and operations.
- **Inventory:** Displays individual filament spools and their current derived state.
- **Machines:** Displays available printers and their current spool assignments.
- **Print Requests:** Displays requests and their workflow statuses.
- **Inventory History:** Allows users to review recorded inventory changes.

The exact layout and components may change as the application develops.

### 11.2 Inventory Display

Inventory information should make it possible to understand:

- Which material and color a spool contains.
- How much filament remains.
- How much filament is reserved.
- How much filament is available.
- Whether the spool is assigned to a machine.
- Whether the spool has reached its low-stock threshold.

The displayed values must come from the backend's derived state.

### 11.3 Error and Loading States

The frontend should not assume that every API request succeeds.

It should provide appropriate feedback for:

- Loading data.
- Empty inventory or request lists.
- Failed API requests.
- Invalid form submissions.
- Insufficient filament.
- Failed reservation operations.
- Successful inventory changes.

This is particularly important because the application may be accessed from multiple devices on the local network.

---

## 12. Authentication and User Identification

The initial design is intended for a small school lab.

It uses a simple named-user selection and an administrator credential for teacher-only operations rather than a full user-account system.

The named-user selection provides context for recording who performed an operation.

It should not be treated as equivalent to secure authentication.

Teacher-only actions must be protected by the backend, not merely hidden or disabled in the frontend.

If the application becomes accessible to a wider audience or is exposed beyond the intended local network, its authentication and authorization model should be reviewed and strengthened.

---

## 13. Data Integrity and Persistence

### 13.1 Persistent Storage

SQLite stores the application's persistent data.

The database must retain information across:

- Browser refreshes.
- Backend restarts.
- Raspberry Pi restarts.
- Frontend updates.
- Application redeployments.

The live database must be stored separately from generated frontend files and source-code updates.

### 13.2 Data That Must Be Preserved

The following information is important to the operation of the system:

- Materials.
- Spools.
- Machines.
- Print requests.
- Inventory events.
- Reservation events.
- Historical relationships between requests, spools, and events.

Losing the event history would make it impossible to reconstruct inventory accurately.

### 13.3 Database Backups

The production database should be backed up regularly.

Backups should be stored separately from the live database, and important backups should be copied off the Raspberry Pi.

A backup procedure should be tested by restoring a backup to a separate database file or test environment.

Deployment-specific backup and restoration commands belong in `DEPLOYMENT.md`.

### 13.4 Source Control

The following should not be committed to the repository:

- The live SQLite database.
- Database backups containing production data.
- Virtual environments.
- Frontend dependency directories.
- Generated frontend build files when they are not intentionally tracked.
- Local environment files containing credentials or secrets.

---

## 14. Testing Requirements

Testing should focus on the business rules and inventory invariants.

The following cases define important expected behavior.

### 14.1 Inventory Tests

- [ ] Creating a 1,000g spool produces 1,000g of current inventory.
- [ ] Recording 100g of usage leaves 900g.
- [ ] Recording usage greater than the remaining quantity is rejected.
- [ ] A weight adjustment correctly changes derived inventory.
- [ ] Correcting an event changes the derived inventory without deleting the original.
- [ ] Current inventory cannot become negative.

### 14.2 Machine Tests

- [ ] Assigning a spool to a printer succeeds.
- [ ] Assigning the same spool to a second printer is rejected while it remains assigned.
- [ ] Removing a spool clears its assignment.
- [ ] A removed spool can be assigned to another printer.
- [ ] Machine assignment history is preserved.

### 14.3 Reservation Tests

- [ ] Creating a reservation within available inventory succeeds.
- [ ] Creating a reservation greater than available inventory is rejected.
- [ ] Multiple reservations cannot collectively exceed available inventory.
- [ ] Releasing an active reservation restores availability.
- [ ] A released reservation cannot be released again.
- [ ] A fulfilled reservation cannot be fulfilled again.
- [ ] A fulfilled reservation is no longer counted as reserved filament.
- [ ] A request can have multiple spool allocations when sufficient compatible inventory exists.

### 14.4 Fulfillment Tests

- [ ] Fulfillment creates a corresponding `FILAMENT_USED` event.
- [ ] Fulfillment creates a corresponding `RESERVATION_FULFILLED` event.
- [ ] Both events are committed atomically.
- [ ] If either operation fails, neither event is persisted.
- [ ] Fulfillment rechecks availability before consuming filament.
- [ ] Fulfillment cannot happen twice for the same reservation.

### 14.5 Request Tests

- [ ] A new request receives the correct initial status.
- [ ] Invalid status transitions are rejected.
- [ ] Rejected requests do not continue to consume active reservations.
- [ ] Request status changes do not silently consume physical inventory.

### 14.6 Concurrency Tests

- [ ] Two simultaneous reservation attempts cannot overbook the same spool.
- [ ] Simultaneous fulfillment attempts cannot fulfill the same reservation twice.
- [ ] Database transactions roll back correctly when an operation fails.

### 14.7 Deployment Tests

Deployment-specific verification is maintained in `DEPLOYMENT.md`.

The production application should be checked after updates to confirm that:

- The frontend loads.
- API requests succeed.
- Inventory data is still present.
- Existing requests and reservations remain available.
- The backend starts correctly.
- The database remains writable.

---

## 15. Release Strategy

The project follows a usable-release-driven approach.

The goal is to maintain a working application while improving it through testing and real lab use.

The following sequence describes the intended feature progression rather than requiring every feature to be completed before the application can be used.

| Release | Focus | Description |
|---|---|---|
| 0.1 | Foundation | Database structure, event model, inventory calculations, and core validation. |
| 0.2 | Inventory | View, search, and add spools; assign and remove spools; display low-stock information. |
| 0.3 | Print Requests | Create requests and manage filament reservations. |
| 0.4 | QR Workflow | Make spool details accessible through printed QR codes. |
| 0.5 | History and Dashboard | Improve history views, dashboard information, and interface feedback. |
| 1.0 | Teacher Handoff | Deploy a usable application to the Raspberry Pi for local lab use. |

Version 1.0 is deployed on the Raspberry Pi and serves as the working foundation for continued improvements.

Future changes should be tested before being deployed to the production system.

---

## 16. Future Improvements

The following are possible improvements to consider as the application develops. They should not be treated as implemented features unless they are confirmed in the application.

### 16.1 Improved Filament Allocation

Improve the process of allocating filament to print requests.

Potential improvements include:

- Allowing another compatible spool to be selected when the originally reserved spool is unavailable.
- Allowing a request's allocation to be split across multiple spools.
- Recalculating availability when a reservation changes.
- Clearly notifying the user when an allocation changes.
- Preventing the system from silently changing a request's allocation.

Any replacement or additional allocation must be recorded through the reservation event system.

### 16.2 Improved Inventory History

Potential improvements include:

- Better filtering and searching of inventory events.
- Clearer correction history.
- More detailed explanations of why inventory changed.
- Easier navigation between a spool, its events, and related print requests.

### 16.3 Improved Request Management

Potential improvements include:

- More detailed request status handling.
- Better visibility into which spools are allocated to a request.
- Clearer handling of rejected or cancelled requests.
- Better feedback when a request does not have enough filament reserved.

### 16.4 Reporting and Dashboard Improvements

Potential improvements include:

- More detailed low-stock reporting.
- Inventory summaries by material and color.
- Better visibility into printer assignments.
- More useful request activity summaries.

### 16.5 Authentication Improvements

If the application requires more users or broader network access, consider a stronger user-account and role-based permission system.

Any changes should preserve the simplicity appropriate for the lab's actual requirements.

---

## 17. Production Deployment Reference

The production application runs on a Raspberry Pi 3 Model B.

The deployment uses:

- Raspberry Pi OS 32-bit.
- Python 3.13.4.
- Nginx to serve the production frontend and proxy API requests.
- Uvicorn to run FastAPI.
- systemd to manage the backend service.
- SQLite for persistent application data.
- Chromium kiosk mode for the local workstation interface.

The React frontend is built on a separate development computer and transferred to the Raspberry Pi.

The backend is accessed through Nginx and listens on the Pi's loopback interface.

The application is intended for local lab network use, not direct public-internet exposure.

The detailed deployment architecture, installation steps, Nginx configuration, systemd service, frontend update procedure, troubleshooting, and database maintenance instructions are maintained in:

**`DEPLOYMENT.md`**

This separation keeps the design specification focused on application behavior and data integrity while keeping operating-system and deployment instructions in their own document.

---

## 18. Source of Truth

This document describes the intended architecture, domain model, and business rules of the application.

For implementation details, use the following sources:

| Information | Source of Truth |
|---|---|
| Application architecture and design principles | `DESIGN.md` |
| Raspberry Pi setup and deployment | `DEPLOYMENT.md` |
| Project overview and development setup | `README.md` |
| Actual API routes and request schemas | FastAPI `/docs` |
| Actual database structure | SQLAlchemy models and database schema |
| Actual frontend behavior | React application source |
| Actual backend behavior | FastAPI application source |

If a design description and the running application disagree, verify the implementation before changing the documentation.

The design should be updated whenever a significant architectural or business-rule change is made.
