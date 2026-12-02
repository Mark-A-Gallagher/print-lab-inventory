
# 3D Print Lab Inventory System

A full-stack inventory and print-request management system designed for a school 3D printing lab.

The application manages individual filament spools, 3D printers, print requests, filament reservations, and inventory history. It is designed to provide teachers and students with a centralized way to monitor lab resources and manage printing operations.

The backend uses an event-sourced inventory model, allowing physical inventory changes and filament reservations to be recorded and audited independently.

## Project Status

**Version 1.0 — Deployed on Raspberry Pi**

The application is deployed on a Raspberry Pi 3 Model B and is intended for local use within the school's 3D printing lab.

The Raspberry Pi hosts the backend, serves the production frontend through Nginx, stores application data in SQLite, and runs the application automatically through systemd.

The application can also be accessed through Chromium in kiosk mode on the Raspberry Pi itself.

## Features

- **Filament Inventory Management** — Manage individual filament spools, including material, color, starting weight, remaining weight, and stock levels.
- **Inventory History** — Maintain an auditable history of inventory changes using an event-sourced architecture.
- **Print Request Management** — Create and manage print requests throughout their lifecycle.
- **Filament Reservations** — Allocate filament to print requests while preventing over-reservation.
- **Printer Management** — Manage 3D printers and their current spool assignments.
- **Inventory Validation** — Enforce backend business rules to prevent invalid inventory operations.
- **Dashboard** — View an overview of inventory and lab operations.

> Features listed above describe the core application. Additional functionality may vary between releases.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| ASGI Server | Uvicorn |
| Database | SQLite |
| ORM | SQLAlchemy |
| Frontend | React, TypeScript |
| Build Tool | Vite |
| Web Server / Reverse Proxy | Nginx |
| Process Management | systemd |
| Browser / Kiosk Interface | Chromium |
| API Communication | REST API |

## Application Architecture

The application follows a client-server architecture.

- **Frontend:** React and TypeScript provide the user interface.
- **Backend:** FastAPI handles API requests, validation, business logic, and inventory calculations.
- **Database:** SQLite stores application records and event histories.
- **ORM:** SQLAlchemy manages database interactions.
- **Web Server:** Nginx serves the production frontend and forwards API requests.
- **Application Server:** Uvicorn runs the FastAPI application as a systemd-managed service.

### Event-Sourced Inventory

Inventory changes are recorded as events rather than directly modifying current inventory totals.

This allows the application to calculate current filament quantities from the recorded history of each spool.

Reservations are maintained separately from physical inventory changes. This distinction prevents reserved filament from being treated as filament that has already been consumed.

The approach provides:
- Traceable inventory changes.
- Historical records of adjustments and usage.
- Separation between physical inventory and reservations.
- More reliable inventory calculations.

See [DESIGN.md](DESIGN.md) for the detailed architecture and business rules.

## Production Deployment

The production application runs on a Raspberry Pi 3 Model B.

| Component | Specification |
|---|---|
| Device | Raspberry Pi 3 Model B |
| Processor | Quad-core ARM Cortex-A53 |
| Memory | 1 GB RAM |
| Storage | 64 GB microSD card |
| Operating System | Raspberry Pi OS 32-bit |
| Architecture | armv7l |
| Python | 3.13.4 |

The frontend is built on a separate development computer to avoid unnecessary compilation overhead on the Raspberry Pi.

Nginx serves the generated frontend files, while Uvicorn runs the backend locally. SQLite stores application data on the Raspberry Pi.

The backend is managed by systemd, allowing it to run in the background and start automatically after a reboot.

The application is intended for local network use and is not configured for direct public-internet exposure.

See [DEPLOYMENT.md](DEPLOYMENT.md) for installation, updating, troubleshooting, and maintenance instructions.

## Getting Started: Local Development

These instructions are intended for development on a separate computer.

### Prerequisites

- Python 3.10 or a compatible version supported by the backend dependencies.
- Node.js and npm.
- Git.

### 1. Clone the Repository

```bash
git clone https://github.com/Mark-A-Gallagher/print-lab-inventory.git
cd print-lab-inventory
```

### 2. Start the Backend

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it.

**Windows (PowerShell):**

```powershell
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the development server:

```bash
uvicorn app.main:app --reload
```

The backend normally runs at:

`http://localhost:8000`

Interactive API documentation:

`http://localhost:8000/docs`

### 3. Start the Frontend

Open a second terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the Vite development server:

```bash
npm run dev
```

Vite will display the frontend's local development address, normally:

`http://localhost:5173`

## Data Persistence

Application data is stored in a local SQLite database on the Raspberry Pi.

The database persists when the application or Raspberry Pi is shut down, provided the database file and storage remain intact.

The database should be backed up regularly. Never replace or delete the production database when updating application code.

## Documentation

| Document | Description |
|---|---|
| [DESIGN.md](DESIGN.md) | Application architecture, data model, event streams, inventory rules, and system design. |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Raspberry Pi installation, production deployment, updating, troubleshooting, and maintenance. |

## Operational Notes

- Do not commit the production SQLite database, virtual environments, credentials, or environment files.
- Back up the production database regularly.
- Test application changes before deploying them to the Raspberry Pi.
- Build the production frontend on a separate development computer.
- Restart the backend service after deploying backend changes.
- Reload Nginx when its configuration changes.
- Local network access depends on the school's network configuration and device isolation policies.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
