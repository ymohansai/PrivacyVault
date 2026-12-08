# PrivacyVault

### Secure Document Sharing with Permission-Based Access, Immediate Revocation, and Tamper-Evident Auditing

> **Project type:** Full-stack web application\
> **Frontend:** React 19 + Vite\
> **Backend:** Python + Flask\
> **Database:** MySQL 8 (InnoDB)\
> **File storage:** Private local storage for development; S3-compatible
> storage support is included in the codebase.

------------------------------------------------------------------------

## 1. Project title

**PrivacyVault -- A Secure, Permission-Based Document Sharing and
Access-Control System**

## 2. Project description

PrivacyVault is a secure document-sharing web application designed to help
users store, manage, and share confidential documents with clearly
defined access permissions. Document owners can grant recipients either
**VIEW** or **DOWNLOAD** access, update permissions, and revoke access.

The application enforces authorization on the server rather than relying
only on frontend controls. It also maintains document versions, verifies
file integrity using SHA-256 checksums, and records important actions in
a tamper-evident HMAC-SHA256 audit chain.

The system provides separate user and administrator capabilities.
Administrators can monitor platform-level metadata and security events,
but they do not receive a bypass to view or modify users' document
contents.

## 3. Problem statement

Traditional file-sharing methods often make it difficult to control what
recipients can do with confidential documents after access has been
granted. A shared link or file may remain accessible longer than
intended, recipients may have more permissions than necessary, and
owners may not have a reliable way to verify document integrity or
review access-related activity.

The project addresses the following problem:

**How can a document-sharing system ensure that only authorized users
can access a document, enforce different levels of permission, make
revoked access unavailable to subsequent requests, preserve
document-version integrity, and provide verifiable records of important
actions?**

PrivacyVault addresses this by implementing server-side access control,
VIEW/DOWNLOAD permissions, revocation checks, immutable document-version
records, SHA-256 integrity verification, and a tamper-evident audit
trail.

## 4. Key objectives

-   Provide secure user registration, authentication, and session
    management.
-   Allow users to upload, organize, preview, and download supported
    documents.
-   Let document owners share documents with registered users using VIEW
    or DOWNLOAD permissions.
-   Allow owners to change or revoke a recipient's permission.
-   Enforce ownership checks for document modification, replacement,
    deletion, restoration, and sharing.
-   Preserve document versions and verify file integrity before serving
    content.
-   Record security-relevant activity in a tamper-evident audit chain.
-   Provide administrators with platform-level monitoring without
    granting document-content access.

## 5. Main features

  -----------------------------------------------------------------------
  Feature                             Description
  ----------------------------------- -----------------------------------
  User accounts                       Registration, login, logout, and
                                      profile management

  Secure sessions                     Server-side sessions, fixed 24-hour
                                      expiry, CSRF protection, and rate
                                      limiting

  Document management                 Upload, list, search, filter,
                                      preview, download, and metadata
                                      updates

  Permission-based sharing            Share with registered users using
                                      VIEW or DOWNLOAD access

  Access revocation                   Owner can revoke a recipient's
                                      active permission

  Ownership enforcement               Only the owner can replace, rename,
                                      delete, restore, or share a
                                      document

  Version history                     Replacements and restores create
                                      new document versions

  File integrity                      SHA-256 checksum and size
                                      verification before file content is
                                      served

  Audit trail                         HMAC-SHA256 chained audit records
                                      and chain verification

  Admin monitoring                    Dashboard, user management,
                                      platform logs, security events, and
                                      integrity-failure monitoring
  -----------------------------------------------------------------------

### Permission summary

  Action                                                Owner   VIEW recipient   DOWNLOAD recipient
  ---------------------------------------------------- ------- ---------------- --------------------
  Preview document                                       Yes         Yes                Yes
  Download document                                      Yes          No                Yes
  Replace document                                       Yes          No                 No
  Edit document metadata                                 Yes          No                 No
  Delete or restore document                             Yes          No                 No
  Share or change permissions                            Yes          No                 No
  View owner-only version history and document audit     Yes          No                 No

The server is the authority for these permissions. Hiding a button in
the frontend is not treated as an authorization control.

## 6. Technology stack

### Frontend

-   React 19
-   Vite
-   React Router
-   Axios
-   Tailwind CSS 4
-   Lucide React
-   React Hook Form
-   Vitest and React Testing Library

### Backend

-   Python
-   Flask
-   Flask-SQLAlchemy
-   Flask-Migrate / Alembic
-   Flask-WTF (CSRF protection)
-   Flask-Limiter (rate limiting)
-   Flask-Talisman (security headers)
-   Marshmallow (validation)
-   Argon2id password hashing
-   Pytest

### Database and storage

-   MySQL 8 with InnoDB
-   SQLAlchemy ORM
-   PyMySQL database driver
-   Private local file storage for local development
-   S3-compatible storage support is present in the project; production
    use requires external configuration and validation.

## 7. System architecture

``` text
+---------------------------+
|       User's Browser      |
|       React + Vite        |
|    http://localhost:5173  |
+-------------+-------------+
              |
              | /api requests
              v
+---------------------------+
|       Flask Backend       |
|    http://127.0.0.1:5000  |
|                           |
| Routes -> Services        |
| Security -> Models        |
| Validation -> Audit       |
+----------+----------+-----+
           |          |
           |          |
           v          v
+----------------+  +----------------------+
|   MySQL 8      |  | Private File Storage  |
| User, document,|  | Uploaded document     |
| permission,    |  | objects and versions  |
| session, audit |  |                      |
+----------------+  +----------------------+
```

The Vite development server proxies `/api` requests to the Flask
backend. Flask uses SQLAlchemy to communicate with MySQL and the
configured storage service to manage document bytes.

## 8. Project folder structure

The main project directory is expected to contain:

``` text
PrivacyVault/
├── backend/
│   ├── app/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── security/
│   │   └── services/
│   ├── migrations/
│   ├── tests/
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   └── test/
│   ├── package.json
│   └── vite.config.js
├── docs/
│   ├── API_DOCUMENTATION.md
│   ├── ARCHITECTURE.md
│   ├── DEPLOYMENT.md
│   ├── THREATS.md
│   └── PROMPTS.md
├── .env.example
├── docker-compose.yml
└── README.md
```

## 9. Prerequisites

Install the following software before running the project:

1.  **Visual Studio Code** -- code editor.
2.  **Python** -- use a version supported by the installed project
    dependencies.
3.  **Node.js and npm** -- use a Node.js release supported by the Vite
    version in `frontend/package.json` (check the Vite requirements if
    installation reports an engine warning).
4.  **MySQL Server 8.0** -- database server.
5.  **MySQL Workbench** -- graphical tool for connecting to MySQL and
    running SQL commands.
6.  **Git** (optional) -- source control.

> MySQL Workbench is a database management client. Installing Workbench
> alone does not install or start the MySQL Server.

## 10. Local setup and installation (Windows + VS Code + MySQL Workbench)

### Step 1 -- Extract and open the project

1.  Extract the project ZIP file.
2.  Open the extracted `PrivacyVault` folder in Visual Studio Code.
3.  Open **Terminal → New Terminal**.
4.  Confirm that the terminal is at the project root (the folder
    containing `backend`, `frontend`, and `README.md`).

### Step 2 -- Create the MySQL database

1.  Start the MySQL Server service.
2.  Open MySQL Workbench and connect to your local MySQL Server.
3.  Open a new SQL tab and execute:

``` sql
CREATE DATABASE privacyvault
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

CREATE USER IF NOT EXISTS 'privacyvault'@'localhost'
  IDENTIFIED BY 'choose-a-strong-local-password';

GRANT ALL PRIVILEGES ON privacyvault.*
  TO 'privacyvault'@'localhost';

FLUSH PRIVILEGES;
```

Replace `choose-a-strong-local-password` with a password you choose.
Save it securely because it is needed in the backend environment
configuration.

To confirm that the database exists, run:

``` sql
SHOW DATABASES;
```

Refresh the **SCHEMAS** panel in MySQL Workbench. You should see
`privacyvault`.

For an existing installation, export the current schema and its data using
MySQL Workbench before switching the application. Using a MySQL administrator
account, create `privacyvault` and the `privacyvault` user as shown above,
import the export into the new schema, and verify the restored tables. Update
both `DATABASE_URL` and `TEST_DATABASE_URL` in the existing `backend/.env`
after the import. Keep the previous schema untouched until the application has
been verified against the new one. In Docker Compose, the `MYSQL_*` settings
initialize only a fresh `mysql_data` volume; changing them does not rename or
copy data in an existing volume.

### Step 3 -- Configure the backend environment

Open a terminal at the project root and run:

``` powershell
Copy-Item backend\.env.example backend\.env
```

Open `backend/.env` in VS Code. Update the database URL so that the
username and password match the MySQL user created above:

``` env
DATABASE_URL=mysql+pymysql://privacyvault:YOUR_PASSWORD@localhost:3306/privacyvault?charset=utf8mb4
```

If your password contains URL-reserved characters (for example `@`, `:`,
`/`, `#`, or `%`), URL-encode those characters in the connection URL or
choose a suitable local development password.

Generate two different random secrets in the VS Code terminal:

``` powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Run the command twice. Put the first output in `SECRET_KEY` and the
second output in `AUDIT_HMAC_SECRET` in `backend/.env`.

Keep the other local-development settings from `backend/.env.example`
unless your environment requires changes. In particular, the frontend
origin should match the Vite development URL:

``` env
FRONTEND_ORIGINS=http://localhost:5173
SESSION_COOKIE_SECURE=false
STORAGE_BACKEND=local
LOCAL_STORAGE_PATH=private_storage
MAX_UPLOAD_BYTES=26214400
```

**Never commit `backend/.env` or real secrets to a public repository.**

### Step 4 -- Create and activate the Python virtual environment

In the VS Code PowerShell terminal:

``` powershell
cd backend
python -m venv .venv
```

Activate it:

``` powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell says script execution is disabled, allow activation only
in the current terminal session:

``` powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate again:

``` powershell
.\.venv\Scripts\Activate.ps1
```

The terminal prompt should begin with `(.venv)`.

If the project folder was moved after creating the virtual environment,
delete and recreate `backend/.venv`; Python virtual environments should
not be moved between directories.

### Step 5 -- Install backend dependencies

With the virtual environment active and the terminal inside `backend`:

``` powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Using `python -m pip` helps ensure packages are installed into the
active virtual environment.

### Step 6 -- Apply database migrations

Still inside `backend`, set the Flask application entry point:

``` powershell
$env:FLASK_APP = "run.py"
```

Apply the database migrations:

``` powershell
python -m flask db upgrade
```

This creates or updates the application tables in the configured MySQL
database. Refresh the `privacyvault` schema in MySQL Workbench and inspect
its **Tables** section.

### Step 7 -- Create the first administrator account

Run:

``` powershell
python -m flask create-admin
```

Follow the prompts to enter the administrator email, full name, and
password. The project command is intended to create the first and only
administrator account. Keep these credentials secure.

### Step 8 -- Start the Flask backend

From the `backend` directory, with `.venv` active:

``` powershell
python run.py
```

The backend should start at:

``` text
http://127.0.0.1:5000
```

Keep this terminal open while using the application.

### Step 9 -- Install and start the React frontend

Open a **second terminal** in VS Code. From the project root, run:

``` powershell
cd frontend
npm install
npm run dev
```

Vite should display the local frontend address:

``` text
http://localhost:5173
```

Open that URL in your browser. Keep both the backend and frontend
terminals running.

### Step 10 -- Verify the database and application

In MySQL Workbench, run:

``` sql
USE privacyvault;
SHOW TABLES;
```

The migration-created tables should be listed.

You can also check the backend health endpoint in a browser:

``` text
http://127.0.0.1:5000/api/v1/health
```

The API documentation identifies the health endpoint as a database-ping
check. A successful response indicates that the backend can reach its
database.

## 11. How to use the application

The following is the intended end-user workflow. Exact labels and screen
layouts may vary with the running build.

1.  **Open the application:** Visit `http://localhost:5173`.
2.  **Register a user:** Create a normal user account with the
    registration page.
3.  **Sign in:** Log in using the registered account.
4.  **Upload a document:** Open the upload area, select a supported
    file, and provide document details if required.
5.  **Manage documents:** View your documents and use the available
    search, filter, sort, preview, and metadata features.
6.  **Share a document:** Open a document's sharing controls and enter
    the email address of an existing registered user.
7.  **Choose a permission:** Select `VIEW` or `DOWNLOAD` and confirm the
    share action.
8.  **Test recipient access:** Sign in as the recipient in a separate
    browser profile or private window. Confirm that the available
    actions match the granted permission.
9.  **Revoke access:** Sign in as the owner, open the document's
    sharing/permission controls, and revoke the recipient's access.
10. **Verify revocation:** As the recipient, make a new preview or
    download request. The revoked grant should no longer authorize the
    request.
11. **Review versions and audit history:** As the owner, inspect the
    document's version history and audit information where available.
12. **Admin monitoring:** Sign in with the administrator account to
    inspect platform-level dashboard, user, audit, security, and
    integrity-monitoring pages.

## 12. Screenshots

The supplied ZIP did not include captured screenshots of the running
application. To avoid presenting fabricated UI images, add genuine
screenshots after starting the project and save them in
`docs/screenshots/`.

Use the following filenames and add the corresponding images:

  ------------------------------------------------------------------------------
  Screenshot              Suggested filename             What to capture
  ----------------------- ------------------------------ -----------------------
  Landing page            `01-landing-page.png`          Application home page

  Registration            `02-registration.png`          New-user registration
                                                         screen

  Login                   `03-login.png`                 Sign-in screen

  User dashboard          `04-user-dashboard.png`        Signed-in user's
                                                         dashboard

  Document upload         `05-document-upload.png`       Upload form and
                                                         selected file details

  My documents            `06-my-documents.png`          Document list

  Sharing permissions     `07-sharing-permissions.png`   Recipient and
                                                         VIEW/DOWNLOAD
                                                         permission

  Shared with me          `08-shared-with-me.png`        Recipient's shared
                                                         document list

  Revocation              `09-access-revocation.png`     Owner's
                                                         permission/revocation
                                                         controls

  Version history         `10-version-history.png`       Document versions

  Audit history           `11-audit-history.png`         Document or user
                                                         activity history

  Admin dashboard         `12-admin-dashboard.png`       Administrator
                                                         monitoring dashboard

  MySQL tables            `13-mysql-workbench.png`       `privacyvault` schema and
                                                         migration-created
                                                         tables
  ------------------------------------------------------------------------------

After saving the screenshots, create the folder if it does not exist:

``` text
docs/
└── screenshots/
    ├── 01-landing-page.png
    ├── 02-registration.png
    ├── 03-login.png
    ├── 04-user-dashboard.png
    ├── 05-document-upload.png
    ├── 06-my-documents.png
    ├── 07-sharing-permissions.png
    ├── 08-shared-with-me.png
    ├── 09-access-revocation.png
    ├── 10-version-history.png
    ├── 11-audit-history.png
    ├── 12-admin-dashboard.png
    └── 13-mysql-workbench.png
```

Embed each screenshot in this README using a relative Markdown path, for
example:

``` markdown
![PrivacyVault landing page](docs/screenshots/01-landing-page.png)
```

Do not include real passwords, private documents, session cookies, API
secrets, or personal information in screenshots.

## 13. Running the project again

After the initial installation, start the project using two VS Code
terminals.

**Terminal 1 -- Backend**

``` powershell
cd backend
.\.venv\Scripts\Activate.ps1
python run.py
```

**Terminal 2 -- Frontend**

``` powershell
cd frontend
npm run dev
```

Ensure the MySQL Server service is running before starting the backend.

## 14. Running tests

### Backend tests

The backend test suite uses a separate test database. Before running it,
create the test database and configure `TEST_DATABASE_URL` in
`backend/.env`:

``` sql
CREATE DATABASE privacyvault_test
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

GRANT ALL PRIVILEGES ON privacyvault_test.*
  TO 'privacyvault'@'localhost';

FLUSH PRIVILEGES;
```

Then, from the `backend` directory with `.venv` active:

``` powershell
python -m pytest
```

### Frontend tests

From the `frontend` directory:

``` powershell
npm test
```

Run tests only against a dedicated test database. Do not point test
configuration at a database containing real or important user data.

## 15. Security design

-   **Password security:** Passwords are hashed using Argon2id.
-   **Session security:** Sessions are stored server-side and have a
    fixed 24-hour expiry.
-   **CSRF protection:** Non-GET API requests require CSRF protection.
-   **Rate limiting:** Authentication and other configured endpoints are
    rate-limited.
-   **Authorization:** Document ownership and permission checks are
    enforced on the backend.
-   **File integrity:** SHA-256 checks are performed before document
    content is served.
-   **Version preservation:** Replacements and restores create new
    versions with separate storage keys.
-   **Audit integrity:** Audit entries are linked using HMAC-SHA256 and
    can be verified.
-   **Private storage:** Development file storage is outside the public
    frontend assets.

## 16. Important limitations and responsible use

-   The repository's own project documentation reports that the
    application was **not deployed to a live host**. Local execution
    does not mean production deployment has been completed.
-   The project's documented build/testing environment used MariaDB
    10.11, which is MySQL-compatible. Run the migrations and full tests
    against your intended MySQL 8 installation before relying on it.
-   S3/R2 storage and ClamAV integration are included but were not
    validated against live external services in the documented test
    environment.
-   VIEW-only access cannot prevent screenshots or screen recording.
    Once a recipient downloads a file, PrivacyVault cannot control that
    separate copy.
-   Revocation is checked before a new view/download response releases
    bytes. A transfer that has already begun may finish.
-   Office formats such as DOCX, XLSX, and PPTX are not
    browser-previewable in the documented implementation.
-   Development settings are not production settings. A real deployment
    requires HTTPS, secure cookies, production secrets, durable
    rate-limit storage, private object storage, backups, monitoring, and
    the deployment checklist in `docs/DEPLOYMENT.md`.
-   The privacy and terms pages are documented as draft placeholders and
    require appropriate legal review.

## 17. Project documentation

Additional technical documentation is available in the `docs/`
directory:

-   [`ARCHITECTURE.md`](docs/ARCHITECTURE.md) -- system architecture and
    security flows.
-   [`API_DOCUMENTATION.md`](docs/API_DOCUMENTATION.md) -- API
    endpoints, permissions, and response behavior.
-   [`THREATS.md`](docs/THREATS.md) -- threat model, mitigations, and
    residual risks.
-   [`DEPLOYMENT.md`](docs/DEPLOYMENT.md) -- production deployment
    guidance and go-live checklist.
-   [`PROMPTS.md`](docs/PROMPTS.md) -- project development notes.

## 18. Conclusion

PrivacyVault demonstrates a full-stack approach to secure document sharing
by combining identity and session management, server-side authorization,
permission-based access, revocation checks, document versioning,
file-integrity verification, and tamper-evident auditing. Its central
design principle is that access decisions must be enforced and recorded
by the backend, not merely represented by the frontend interface.

------------------------------------------------------------------------

**Repository note:** Keep environment files, generated secrets, private
uploaded documents, database dumps, and local virtual environments out
of public source control.
