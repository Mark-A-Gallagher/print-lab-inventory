
# Raspberry Pi Deployment Guide
## 3D Print Lab Inventory System

This document explains how the 3D Print Lab Inventory System is deployed, configured, operated, updated, and maintained on a Raspberry Pi 3 Model B.

It covers the production environment, backend installation, frontend deployment, Nginx configuration, systemd service management, Chromium kiosk mode, database persistence, backups, and troubleshooting.

The guide is intended to make it possible to reproduce and maintain the deployment without relying on undocumented setup steps.

**Important:** Some values, including the Linux username, home directory, IP address, database path, and configuration-file locations, depend on the actual Raspberry Pi installation. Verify these values before copying commands that contain example paths.

---

# 1. Deployment Overview

The Raspberry Pi serves two purposes:

1. Hosts the 3D Print Lab Inventory System on the local network.
2. Operates as a dedicated workstation that opens the application in Chromium kiosk mode.

## 1.1 Hardware and Software

| Component | Specification |
|---|---|
| Device | Raspberry Pi 3 Model B |
| Processor | Quad-core ARM Cortex-A53 |
| RAM | 1 GB |
| Storage | 64 GB microSD card |
| Operating System | Raspberry Pi OS 32-bit with Desktop |
| Architecture | `armv7l` |
| Python | 3.13.4 during initial setup |

The existing 32-bit operating system was retained. Reinstalling the operating system or switching to a 64-bit installation was not necessary for the deployment.

## 1.2 Deployment Components

| Component | Responsibility |
|---|---|
| Raspberry Pi OS | Operating system, networking, and desktop |
| Git | Retrieves project source code |
| Python Virtual Environment | Isolates backend dependencies |
| FastAPI | Backend API and business logic |
| Uvicorn | Runs the FastAPI application |
| SQLAlchemy | Database interaction |
| SQLite | Persistent application data |
| React | Frontend interface |
| TypeScript | Frontend application logic |
| Vite | Frontend development and production builds |
| Nginx | Serves frontend and forwards API requests |
| systemd | Manages backend service |
| Chromium | Displays the application in kiosk mode |

## 1.3 Production Architecture

```text
                User's Browser
                 / Chromium
                      |
                      v
                    Nginx
                   Port 80
                      |
             +--------+--------+
             |                 |
             v                 v
       React Frontend       API Requests
       Production Build          |
                                 v
                              Uvicorn
                                 |
                                 v
                              FastAPI
                                 |
                                 v
                             SQLAlchemy
                                 |
                                 v
                               SQLite
```

Nginx is the browser-facing web server.

It serves the compiled React frontend and forwards API requests to Uvicorn.

Uvicorn runs FastAPI locally on:

```text
127.0.0.1:8000
```

SQLite stores the application's persistent data locally on the Raspberry Pi.

The backend runs as a systemd-managed service and starts automatically during system boot.

---

# 2. Raspberry Pi Operating System Setup

## 2.1 Initial Setup

Install Raspberry Pi OS with Desktop on the 64 GB microSD card.

Complete the initial setup, including:

- Creating the Linux user.
- Connecting the Raspberry Pi to the network.
- Configuring the desktop environment.
- Installing available operating system updates.

A monitor, keyboard, and mouse are useful during initial setup.

## 2.2 Verify System Information

Open a terminal and run:

```bash
uname -m
python3 --version
```

The initial deployment reported:

```text
armv7l
Python 3.13.4
```

The `armv7l` architecture indicates a 32-bit ARM userspace.

## 2.3 Update the Operating System

Update the package lists:

```bash
sudo apt update
```

Install available system updates:

```bash
sudo apt full-upgrade -y
```

## 2.4 Install Required Packages

Install the tools required for the deployment:

```bash
sudo apt install -y git python3 python3-venv python3-pip python3-dev build-essential nginx sqlite3 curl
```

These packages provide:

- Git for repository management.
- Python for the backend.
- Virtual environment support.
- Python package installation.
- Build tools for dependencies.
- Nginx for frontend hosting.
- SQLite utilities for database maintenance.
- Curl for API and network testing.

Package availability can vary between Raspberry Pi OS releases.

---

# 3. Retrieve the Project from GitHub

## 3.1 Clone the Repository

Navigate to the home directory:

```bash
cd ~
```

Clone the repository:

```bash
git clone https://github.com/Mark-A-Gallagher/print-lab-inventory.git
```

Enter the project directory:

```bash
cd ~/print-lab-inventory
```

Repository:

https://github.com/Mark-A-Gallagher/print-lab-inventory

## 3.2 Verify the Repository

Check the current directory:

```bash
pwd
```

List the project files:

```bash
ls -la
```

The repository should contain directories similar to:

```text
print-lab-inventory/
├── backend/
├── frontend/
├── README.md
├── DESIGN.md
└── DEPLOYMENT.md
```

The exact repository structure may change as the project develops.

## 3.3 GitHub Connection Problems

During the original setup, GitHub access failed with a connection error involving port 443.

This can occur when a school or managed network restricts outbound HTTPS connections.

Test connectivity:

```bash
curl -I https://github.com
```

Test Git access:

```bash
git ls-remote https://github.com/Mark-A-Gallagher/print-lab-inventory.git
```

If these commands fail, possible solutions include:

- Using another network that permits GitHub access.
- Downloading the repository as a ZIP file on another computer.
- Transferring the ZIP file to the Raspberry Pi using USB.
- Asking the school's IT administrator about GitHub access.

Do not repeatedly reinstall Git or Python when the underlying problem is network connectivity.

## 3.4 Updating an Existing Git Checkout

If the repository is already installed, do not clone it again.

Navigate to the existing project directory:

```bash
cd ~/print-lab-inventory
```

Check the current Git status:

```bash
git status
```

If the working tree is clean, retrieve the latest changes:

```bash
git pull origin main
```

If local changes are present, review them before pulling. Do not overwrite configuration files, credentials, or other local changes blindly.

---

# 4. Python Backend Installation

The backend uses a Python virtual environment to isolate its dependencies from the operating system.

## 4.1 Navigate to the Backend

```bash
cd ~/print-lab-inventory/backend
```

## 4.2 Create a Virtual Environment

```bash
python3 -m venv .venv
```

## 4.3 Activate the Environment

```bash
source .venv/bin/activate
```

When activated, the terminal prompt should normally display:

```text
(.venv)
```

## 4.4 Install Dependencies

Upgrade pip:

```bash
python -m pip install --upgrade pip
```

Install the project requirements:

```bash
python -m pip install -r requirements.txt
```

## 4.5 Reactivate the Environment

Whenever a new terminal is opened and backend commands are needed:

```bash
cd ~/print-lab-inventory/backend
source .venv/bin/activate
```

To exit:

```bash
deactivate
```

## 4.6 Run the Backend Manually

For development or troubleshooting, start Uvicorn manually:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API documentation should be available at:

```text
http://127.0.0.1:8000/docs
```

Stop the foreground server using:

```text
Ctrl + C
```

The production backend is managed through systemd instead of requiring a terminal to remain open.

---

# 5. Frontend Production Build

## 5.1 Why the Frontend Is Built on Another Computer

The Raspberry Pi 3 Model B has only 1 GB of RAM.

Compiling the React application directly on the Pi creates unnecessary CPU and memory usage.

For this reason, the production frontend is built on a separate development computer and transferred to the Raspberry Pi.

## 5.2 Build the Frontend

On the development computer, navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Build the production application:

```bash
npm run build
```

Vite generates the production files in:

```text
frontend/dist/
```

## 5.3 Verify the Build

Confirm that the production directory exists:

```bash
ls dist
```

It should contain files similar to:

```text
index.html
assets/
```

## 5.4 Frontend API Configuration

Before building, verify that the frontend uses the correct API paths for the production environment.

When Nginx serves both the frontend and backend through the same origin, relative API paths are generally preferable.

For example, a request to:

```text
/spools
```

can be handled by Nginx and forwarded to FastAPI.

If the frontend instead sends requests directly to a different hostname or port, browser CORS rules apply.

Do not change the API base URL without checking the current frontend configuration and Nginx routes.

## 5.5 Transfer the Production Build

The production build can be transferred using USB or SCP.

Example using SCP:

```bash
scp -r dist/. <username>@<raspberry-pi-ip>:~/frontend-dist/
```

Replace:

- `<username>` with the Raspberry Pi Linux username.
- `<raspberry-pi-ip>` with the current Raspberry Pi IP address.

The development computer must be able to reach the Raspberry Pi over SSH for SCP to work.

---

# 6. CORS Configuration

## 6.1 The `http://localhost` Problem

During the original deployment, the frontend loaded successfully, but API requests failed with a browser CORS error.

The browser reported that the preflight request did not receive an `Access-Control-Allow-Origin` header.

The important detail is that browser origins include:

- Scheme.
- Host.
- Port.

These are different origins:

```text
http://localhost
http://localhost:5173
http://localhost:8000
```

When the application was opened at:

```text
http://localhost
```

the browser sent that exact origin with its API request.

FastAPI initially did not include that origin in its CORS configuration.

## 6.2 The Working Correction

The correction was to add:

```python
"http://localhost"
```

to the existing FastAPI CORS middleware configuration.

A typical configuration looks like:

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

Preserve the origins already required by the application.

The important addition for the Raspberry Pi deployment was:

```python
"http://localhost"
```

Do not add a trailing slash.

## 6.3 Restart FastAPI

After modifying the CORS configuration, restart the backend.

For a manually running server, stop it using `Ctrl + C` and start it again.

For the production systemd service:

```bash
sudo systemctl restart printlab
```

## 6.4 Important CORS Distinction

CORS is a browser security mechanism.

It does not:

- Start a stopped backend.
- Fix an incorrect API address.
- Fix a missing Nginx proxy route.
- Resolve network connectivity problems.

If the frontend and API are served under the same origin through Nginx, CORS may not be necessary for those requests.

The `http://localhost` entry documents the correction used during the original deployment.

---

# 7. Nginx Configuration

Nginx serves the production frontend and forwards API requests to FastAPI.

## 7.1 Create the Frontend Directory

```bash
sudo mkdir -p /var/www/printlab
```

## 7.2 Copy the Production Build

If the build is already present in the Raspberry Pi repository:

```bash
sudo cp -r ~/print-lab-inventory/frontend/dist/. /var/www/printlab/
```

If the build was transferred to `~/frontend-dist/`:

```bash
sudo cp -r ~/frontend-dist/. /var/www/printlab/
```

## 7.3 Set Permissions

```bash
sudo chown -R www-data:www-data /var/www/printlab
```

Nginx must be able to read the production frontend files.

## 7.4 Create the Nginx Configuration

Open the configuration file:

```bash
sudo nano /etc/nginx/sites-available/printlab
```

The production configuration should serve the React frontend and forward the API routes to Uvicorn.

An example configuration is:

```nginx
server {
    listen 80;
    server_name _;

    root /var/www/printlab;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /spools {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /machines {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /requests {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /health {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

**Important:** This is an example based on the route groups documented for the application. Verify every actual API route against the backend's OpenAPI documentation and the current frontend API calls.

If the application uses additional route prefixes, add them before deploying.

Do not remove working routes or replace a working production configuration without checking it first.

## 7.5 Enable the Site

```bash
sudo ln -s /etc/nginx/sites-available/printlab /etc/nginx/sites-enabled/printlab
```

If the default Nginx site is enabled and conflicts with the application configuration, remove its symlink:

```bash
sudo rm /etc/nginx/sites-enabled/default
```

Only do this if the default site is actually enabled and needs to be removed.

## 7.6 Test Nginx

Always test the configuration before reloading:

```bash
sudo nginx -t
```

If the test succeeds:

```bash
sudo systemctl enable nginx
sudo systemctl restart nginx
```

The application should now be accessible at:

```text
http://localhost
```

---

# 8. FastAPI systemd Service

## 8.1 Purpose

Running Uvicorn manually requires a terminal to remain open.

For production, the backend runs as a systemd-managed service.

This provides:

- Background execution.
- Automatic startup after reboot.
- Service status monitoring.
- Automatic restart after certain failures.
- Centralized logs.

## 8.2 Identify the Linux Username

Run:

```bash
whoami
```

Check the home directory:

```bash
echo "$HOME"
```

The examples below use `pi` and `/home/pi` as placeholders.

Replace them with the actual Raspberry Pi username and home directory.

## 8.3 Create the Service File

```bash
sudo nano /etc/systemd/system/printlab.service
```

Example configuration:

```ini
[Unit]
Description=3D Print Lab Inventory Backend
After=network.target

[Service]
User=pi
Group=pi
WorkingDirectory=/home/pi/print-lab-inventory/backend
ExecStart=/home/pi/print-lab-inventory/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Replace the example username and paths with the actual installation values.

The single-worker configuration is intentional because the Raspberry Pi has limited memory.

## 8.4 Reload systemd

```bash
sudo systemctl daemon-reload
```

## 8.5 Enable and Start the Service

Enable automatic startup:

```bash
sudo systemctl enable printlab
```

Start the backend:

```bash
sudo systemctl start printlab
```

## 8.6 Check Service Status

```bash
sudo systemctl status printlab
```

## 8.7 View Logs

Display recent logs:

```bash
sudo journalctl -u printlab -n 50 --no-pager
```

Follow logs live:

```bash
sudo journalctl -u printlab -f
```

## 8.8 Restart the Backend

After changing backend code or configuration:

```bash
sudo systemctl restart printlab
```

Check the status afterward:

```bash
sudo systemctl status printlab
```

The service name must match the configured service file.

---

# 9. Chromium Kiosk Mode

## 9.1 Purpose

The Raspberry Pi operates as a dedicated inventory workstation.

Chromium kiosk mode opens the application in a full-screen browser window.

This removes the need for someone to manually open a browser and enter the application address.

## 9.2 Check the Desktop Environment

Raspberry Pi OS versions may use different desktop environments and startup mechanisms.

Check the installed release:

```bash
cat /etc/os-release
```

Check the desktop session:

```bash
echo "$XDG_CURRENT_DESKTOP"
echo "$XDG_SESSION_TYPE"
```

## 9.3 Check Chromium

Determine which Chromium executable is installed:

```bash
command -v chromium
```

Or:

```bash
command -v chromium-browser
```

## 9.4 Kiosk Launch Command

Depending on the installed executable, the launch command may be:

```bash
chromium --kiosk --noerrdialogs --disable-infobars http://localhost
```

Or:

```bash
chromium-browser --kiosk --noerrdialogs --disable-infobars http://localhost
```

Use the executable that actually exists on the Raspberry Pi.

## 9.5 Automatic Startup

The desktop should be configured to log in automatically to the intended local user and launch Chromium once the graphical session is ready.

The exact autostart configuration depends on the installed Raspberry Pi OS version and desktop environment.

Do not assume that older LXDE autostart instructions apply to newer labwc-based desktop environments.

After configuring autostart:

1. Save the configuration.
2. Reboot the Raspberry Pi.
3. Verify that the desktop loads.
4. Confirm Chromium opens automatically.
5. Confirm the application appears in kiosk mode.

Kiosk mode is a display feature, not an authentication or authorization mechanism.

---

# 10. Updating the Application

This is the normal procedure for deploying new features and bug fixes after updating the GitHub repository.

The backend and frontend have separate deployment steps.

The most important rule is that application updates must not overwrite the production SQLite database.

## 10.1 Before Updating

Before deploying an update:

1. Confirm the current application is working.
2. Identify the actual production database path.
3. Back up the database.
4. Confirm that the intended source-code changes are available.
5. Check whether the update includes database schema changes.
6. Review any new backend dependencies.

Do not assume that replacing source files automatically updates the database safely.

## 10.2 Back Up the Database

First identify the actual SQLite database path from the backend configuration.

Do not guess the filename or location.

Stop the backend:

```bash
sudo systemctl stop printlab
```

Create a backup directory:

```bash
mkdir -p ~/printlab-backups
```

Once the real database path has been confirmed, use SQLite's backup command:

```bash
sqlite3 /path/to/actual/database.db ".backup '/home/pi/printlab-backups/pre-update-backup.db'"
```

Replace the example paths with the actual locations.

Verify the backup:

```bash
ls -lh ~/printlab-backups/
```

Keep the backup until the update has been successfully verified.

## 10.3 Retrieve the Updated Code

Navigate to the project directory:

```bash
cd ~/print-lab-inventory
```

Check the Git status:

```bash
git status
```

If the working tree is clean:

```bash
git pull origin main
```

If there are local changes, review and preserve them before pulling.

If GitHub is inaccessible from the school network, download the updated repository on another computer and transfer the required files using an approved method.

Do not delete the existing project directory and clone a new copy over it.

## 10.4 Update Backend Dependencies

Navigate to the backend:

```bash
cd ~/print-lab-inventory/backend
```

Activate the virtual environment:

```bash
source .venv/bin/activate
```

Install updated dependencies:

```bash
python -m pip install -r requirements.txt
```

If no dependencies have changed, reinstalling packages may not be necessary.

If the update introduces database migrations, follow the migration instructions supplied with that release before starting the application.

## 10.5 Deploy Backend Changes

The updated backend source files must be present in the Raspberry Pi project directory.

Preserve:

- The production SQLite database.
- Production credentials.
- Environment-specific configuration.
- Any required local configuration files.

Review the backend configuration before restarting the service.

## 10.6 Build the New Frontend

On the development computer, navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Generate the production build:

```bash
npm run build
```

The production files will be created in:

```text
frontend/dist/
```

## 10.7 Transfer the New Frontend

Transfer the build to the Raspberry Pi:

```bash
scp -r dist/. <username>@<raspberry-pi-ip>:~/frontend-dist/
```

Replace the placeholders with the actual Linux username and Raspberry Pi IP address.

Verify that the transferred directory contains the new build before continuing.

## 10.8 Replace the Production Frontend

The production frontend is served from:

```text
/var/www/printlab/
```

Create a backup of the existing frontend:

```bash
sudo cp -a /var/www/printlab /var/www/printlab-backup
```

Synchronize the new build:

```bash
sudo rsync -a --delete ~/frontend-dist/ /var/www/printlab/
```

Set ownership:

```bash
sudo chown -R www-data:www-data /var/www/printlab
```

**Important:** The `--delete` option removes destination files that are not present in the new build.

Only use it after confirming that:

- The destination is `/var/www/printlab/`.
- The source is the correct `frontend-dist/` directory.
- The new build is complete.

Never use this command against the project directory or database directory.

## 10.9 Restart the Backend

Start the backend:

```bash
sudo systemctl start printlab
```

Check its status:

```bash
sudo systemctl status printlab
```

Inspect recent logs:

```bash
sudo journalctl -u printlab -n 50 --no-pager
```

## 10.10 Reload Nginx if Necessary

If the Nginx configuration was changed:

```bash
sudo nginx -t
```

If the test succeeds:

```bash
sudo systemctl reload nginx
```

If only frontend static files were replaced, an Nginx reload is normally unnecessary.

## 10.11 Verify the Update

Open:

```text
http://localhost
```

Verify that:

- The frontend loads successfully.
- API requests work.
- Existing inventory is still present.
- Spool weights are correct.
- Reservations are still present.
- Print requests are accessible.
- Machine assignments are correct.
- Updated features work.
- No unexpected backend errors appear.

If the browser displays an older version of the frontend, perform a hard refresh.

## 10.12 Reboot Verification

After the application has been tested:

```bash
sudo reboot
```

After restarting, verify that:

- Nginx starts automatically.
- The backend starts automatically.
- Chromium opens in kiosk mode.
- The application loads.
- Existing inventory data remains available.

## 10.13 Important Update Rules

- Never delete the production database during a code update.
- Always back up the database before deploying changes.
- Do not overwrite production credentials or environment configuration.
- Build the frontend on the development computer.
- Restart the backend after deploying backend changes.
- Test Nginx configuration changes before reloading.
- Apply database migrations only when required by the update.
- Verify inventory, reservations, and print requests after deployment.

---

# 11. Deployment Verification

Testing each component independently makes troubleshooting easier.

## 11.1 Check the Backend

```bash
sudo systemctl status printlab
```

## 11.2 Test the Backend Locally

If the application implements a `/health` endpoint:

```bash
curl http://127.0.0.1:8000/health
```

If that endpoint does not exist, use an actual API route or the interactive API documentation.

## 11.3 Check the API Documentation

Open:

```text
http://127.0.0.1:8000/docs
```

This provides the current FastAPI endpoint definitions and helps verify that the backend is responding.

## 11.4 Check Nginx

Test the configuration:

```bash
sudo nginx -t
```

Check the service:

```bash
sudo systemctl status nginx
```

## 11.5 Test the Frontend

On the Raspberry Pi, open:

```text
http://localhost
```

The React application should load through Nginx.

## 11.6 Access from Another Device

Find the Raspberry Pi's current IP address:

```bash
hostname -I
```

From another device permitted on the same network, open:

```text
http://<raspberry-pi-ip-address>
```

Replace the placeholder with the actual address.

School networks may restrict communication between devices, so local access on the Pi does not guarantee access from every other device.

## 11.7 Reboot Test

Restart the Raspberry Pi:

```bash
sudo reboot
```

Verify:

- Nginx is running.
- FastAPI is running.
- The frontend loads.
- Chromium launches in kiosk mode.
- Existing database records remain available.

---

# 12. Common Troubleshooting

## 12.1 GitHub Connection Fails on Port 443

Example:

```text
Failed to connect to github.com port 443
```

Possible cause:

The network may restrict outbound HTTPS connections.

Test:

```bash
curl -I https://github.com
```

And:

```bash
git ls-remote https://github.com/Mark-A-Gallagher/print-lab-inventory.git
```

Possible solutions:

- Use another permitted network.
- Download the repository as a ZIP on another computer.
- Transfer the project using USB.
- Ask school IT to review the network restriction.

## 12.2 Python Virtual Environment Is Not Active

Activate it:

```bash
cd ~/print-lab-inventory/backend
source .venv/bin/activate
```

If the command fails, verify that `.venv` exists in the backend directory.

## 12.3 Frontend Loads but API Requests Fail

Possible causes:

- Backend service is stopped.
- Frontend API address is incorrect.
- Nginx is missing an API proxy route.
- FastAPI CORS configuration is incorrect.
- An API endpoint has changed.

Troubleshooting:

1. Open browser developer tools.
2. Inspect the Console and Network tabs.
3. Identify the exact failed request URL.
4. Check the backend service.
5. Inspect the Nginx configuration.
6. Check FastAPI logs.
7. Verify CORS if the browser reports a preflight error.

A CORS error and a connection-refused error are different problems.

## 12.4 CORS Error on `http://localhost`

Confirm that the FastAPI CORS configuration includes:

```python
"http://localhost"
```

After modifying the backend:

```bash
sudo systemctl restart printlab
```

## 12.5 Backend Service Will Not Start

Check:

```bash
sudo systemctl status printlab
```

View detailed logs:

```bash
sudo journalctl -u printlab -n 100 --no-pager
```

Common causes:

- Incorrect service username.
- Incorrect working directory.
- Incorrect virtual environment path.
- Missing Python dependencies.
- Invalid Python code.
- Incorrect database configuration.
- Missing environment variables.
- Database permission problems.

## 12.6 Nginx Returns a 502 Bad Gateway

A 502 response generally means Nginx cannot communicate successfully with the backend.

Check:

```bash
sudo systemctl status printlab
```

Inspect logs:

```bash
sudo journalctl -u printlab -n 100 --no-pager
```

Verify that Uvicorn is listening on:

```text
127.0.0.1:8000
```

Check the Nginx proxy configuration and confirm that the backend service is running.

## 12.7 Nginx Configuration Errors

Test the configuration:

```bash
sudo nginx -t
```

Review the site configuration:

```bash
sudo nano /etc/nginx/sites-available/printlab
```

After correcting the problem:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

## 12.8 Frontend Shows an Old Version

Possible causes:

- Old frontend files were not replaced.
- The production build was not regenerated.
- The build was transferred to the wrong directory.
- The browser has cached old assets.

Check the deployed files:

```bash
ls -lah /var/www/printlab/
```

Rebuild and transfer the frontend if necessary.

Perform a hard refresh in the browser.

## 12.9 Application Data Appears Missing

Do not immediately create a new database or delete existing files.

First:

1. Stop the backend.
2. Inspect the database configuration.
3. Verify the database file path.
4. Check whether a different working directory is being used.
5. Check file permissions.
6. Inspect the backend logs.

The database may still exist, but the application may be pointing to a different file.

Preserve the original database before attempting recovery.

## 12.10 Chromium Does Not Start Automatically

Check the operating system:

```bash
cat /etc/os-release
```

Check the desktop environment:

```bash
echo "$XDG_CURRENT_DESKTOP"
```

Verify that the kiosk command uses the installed Chromium executable.

Review the desktop autostart configuration and confirm that Chromium launches after the graphical session is ready.

---

# 13. Database Persistence and Backups

## 13.1 Database Persistence

Application data is stored in SQLite.

Turning off the Raspberry Pi does not normally erase SQLite data.

The database remains on the microSD card after:

- Shutting down the application.
- Restarting the backend.
- Restarting the Raspberry Pi.
- Powering off the Raspberry Pi.

However, data persistence depends on the database file and storage remaining intact.

Unexpected power loss, microSD failure, filesystem corruption, or accidental deletion can cause data loss.

Always shut down the Raspberry Pi properly whenever possible.

## 13.2 Locate the Production Database

The SQLite database path is determined by the backend configuration.

Do not assume that the database is stored in the repository root or that it uses a particular filename.

Inspect the backend configuration and confirm the database file used by the running application.

The development configuration has used a SQLite URL resembling:

```text
sqlite:///./data/lab_inventory.db
```

The resolved production location depends on the application's working directory and configuration.

## 13.3 Create a Database Backup

Create a backup directory:

```bash
mkdir -p ~/printlab-backups
```

Stop the backend:

```bash
sudo systemctl stop printlab
```

After confirming the actual database path, create a backup:

```bash
sqlite3 /path/to/lab_inventory.db ".backup '/home/pi/printlab-backups/lab_inventory_backup.db'"
```

Replace the example paths with the actual database and home-directory paths.

Verify the backup:

```bash
ls -lh ~/printlab-backups/
```

Restart the backend:

```bash
sudo systemctl start printlab
```

## 13.4 Store Backups Outside the Raspberry Pi

A backup stored only on the same microSD card does not protect against card failure.

Copy important backups to another device or storage location.

Possible destinations include:

- A development computer.
- An external USB drive.
- An approved school storage location.

## 13.5 Restore a Database Backup

Restoration should only be performed when necessary.

Before restoring:

1. Stop the backend.
2. Identify the current production database.
3. Preserve a copy of the current database.
4. Confirm that the backup is valid.
5. Restore into the intended database location.
6. Verify ownership and permissions.
7. Start the backend.
8. Check inventory, reservations, and print requests.

Stop the backend:

```bash
sudo systemctl stop printlab
```

Preserve the current database:

```bash
cp /path/to/lab_inventory.db /path/to/lab_inventory_before_restore.db
```

Restore the backup only after confirming both paths:

```bash
cp /home/pi/printlab-backups/lab_inventory_backup.db /path/to/lab_inventory.db
```

Restart:

```bash
sudo systemctl start printlab
```

Check:

```bash
sudo systemctl status printlab
```

Verify the restored data through the application.

Never restore a backup over the live database without preserving the existing file first.

## 13.6 Test Backup Restoration

Periodically test backups using a separate test database.

A successful backup command alone does not prove that the database can be restored and used correctly.

---

# 14. Security and Network Considerations

The application is designed for local school network use.

Important considerations:

- Do not expose the backend port directly to the public internet.
- Keep Uvicorn bound to `127.0.0.1` when using Nginx as the reverse proxy.
- Do not commit administrator credentials, tokens, or `.env` files.
- Do not commit the production SQLite database.
- Follow school network and IT policies.
- Restrict administrative functionality to authorized users.
- Do not treat Chromium kiosk mode as an authentication mechanism.
- Store important database backups outside the Raspberry Pi.
- Review access controls before allowing additional devices to connect.

A local network should not automatically be considered a fully trusted network.

---

# 15. Maintenance Checklist

## Routine Maintenance

- [ ] Verify that the application loads.
- [ ] Check that the backend service is running.
- [ ] Check that Nginx is running.
- [ ] Verify that inventory information is correct.
- [ ] Confirm that print requests are accessible.
- [ ] Review backend logs if unexpected behavior occurs.
- [ ] Create database backups.
- [ ] Copy important backups off the Raspberry Pi.

## Before Deploying Updates

- [ ] Confirm the intended source-code revision.
- [ ] Back up the production database.
- [ ] Check for dependency changes.
- [ ] Check for database schema changes.
- [ ] Build the frontend on a separate computer.
- [ ] Transfer the production build.
- [ ] Update backend files carefully.
- [ ] Restart the backend.
- [ ] Verify API functionality.
- [ ] Verify inventory and reservations.
- [ ] Verify frontend functionality.

## After Deploying Updates

- [ ] Confirm the application loads.
- [ ] Check backend logs.
- [ ] Confirm existing data remains present.
- [ ] Verify new functionality.
- [ ] Confirm automatic startup still works.
- [ ] Verify that the Raspberry Pi can be rebooted without losing application data.

---

# 16. Deployment Summary

The 3D Print Lab Inventory System runs on a Raspberry Pi 3 Model B using Raspberry Pi OS 32-bit.

The production architecture consists of:

- React and TypeScript for the frontend.
- FastAPI for backend application logic.
- Uvicorn for running the backend.
- SQLAlchemy for database interaction.
- SQLite for persistent application data.
- Nginx for frontend hosting and API reverse proxying.
- systemd for managing the backend process.
- Chromium for the kiosk interface.

The frontend is built on a separate development computer and transferred to the Raspberry Pi to reduce resource usage.

The backend starts automatically through systemd, while Nginx serves the application to the local network.

The SQLite database persists independently of application code updates and must be backed up regularly.

This deployment provides a maintainable local hosting solution for the school's 3D printing laboratory.
