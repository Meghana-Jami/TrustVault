# TrustVault – Secure Document Sharing System

**A secure, permission-based document-sharing platform with private cloud storage and tamper-evident audit logging.**

TrustVault is a Django-based web application that enables users to securely upload, manage, view, download, and share documents. It implements server-side access control, permission-based sharing, immediate access revocation, private cloud storage, and cryptographic audit logging.

## Live Application

**Production URL:** https://trustvault-7w1v.onrender.com

**GitHub Repository:** https://github.com/Meghana-Jami/TrustVault

## Key Features

- **Authentication:** User registration, login, and session-based authentication.
- **Secure Uploads:** Document upload with file validation and size restrictions.
- **Private Storage:** Documents are stored in private Tigris object storage.
- **Access Control:** Server-side authorization checks for document owners and shared users.
- **Permission-Based Sharing:** Owners can grant VIEW or DOWNLOAD permissions.
- **Access Revocation:** Owners can revoke previously granted access.
- **Secure Preview:** Authorized users can preview documents without receiving download permission.
- **Audit Logging:** Security-sensitive actions are recorded in an audit log.
- **Hash-Chain Integrity:** SHA-256 hashing links audit entries to detect unauthorized modifications.
- **Signed Checkpoints:** HMAC-SHA256 signatures protect audit checkpoint data.
- **Production Deployment:** Hosted using Render with a PostgreSQL database.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Django |
| Frontend | HTML, CSS, Django Templates |
| Database | Neon PostgreSQL |
| Development Database | SQLite |
| Cloud File Storage | Tigris Object Storage |
| Application Server | Gunicorn |
| Hosting | Render |
| Hashing | SHA-256 |
| Checkpoint Signing | HMAC-SHA256 |
| File Processing | pypdf, Pillow |

## System Architecture

```text
                  Users
                    |
                    v
             Django Web App
                    |
          Authentication & Access
                 Control
                    |
          +---------+---------+
          |                   |
          v                   v
    Neon PostgreSQL      Tigris Storage
          |                   |
    User Records         Private Documents
    Document Metadata    Cloud File Objects
    Sharing Records
    Audit Logs
          |
          v
    Audit Hash Chain
          |
          v
    Signed Checkpoints
    (HMAC-SHA256)
          |
          v
    Tigris Checkpoint Storage
```

## Project Structure

```text
trustvault/
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── documents/
│   ├── migrations/
│   ├── templates/
│   ├── audit.py
│   ├── checkpoint.py
│   ├── forms.py
│   ├── models.py
│   ├── permissions.py
│   ├── services.py
│   ├── storage.py
│   ├── validators.py
│   ├── views.py
│   └── tests.py
├── build.sh
├── manage.py
├── requirements.txt
└── README.md
```

## Security Implementation

### 1. Authentication and Authorization
- Authenticated sessions protect application functionality.
- Document access is checked on the server.
- Only document owners can manage sharing and revoke permissions.

### 2. Permission-Based Document Sharing

TrustVault supports two sharing permissions:

| Permission | View | Download |
|---|---|---|
| VIEW | Yes | No |
| DOWNLOAD | Yes | Yes |

Revoking a share removes the recipient's access, including access through previously known document URLs.

### 3. Private Cloud Storage
- Uploaded documents are stored in a private Tigris bucket.
- Documents are not exposed through public file URLs.
- Authorized access is handled through Django application logic.

### 4. Audit Hash Chain

Each audit entry contains a SHA-256 hash calculated from its event data and the previous entry's hash.

This creates a linked sequence of audit records. Changes to an earlier record can be detected through chain verification.

### 5. HMAC-Signed Checkpoints

TrustVault creates checkpoint records containing the latest audit entry ID and hash.

An HMAC-SHA256 signature is generated using a secret key. Checkpoints are stored as separate JSON objects in Tigris.

The application can verify checkpoint signatures and compare checkpoint information against the database audit chain.

**Security note:** These mechanisms provide tamper detection. They do not guarantee protection against an attacker who compromises both application credentials and the checkpoint storage credentials.

## Local Installation

### Prerequisites
- Python 3.10 or later
- Git
- pip

### 1. Clone the repository

```powershell
git clone https://github.com/Meghana-Jami/TrustVault.git
cd TrustVault
```

### 2. Create a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables

Configure the following variables in your local environment:

```text
DJANGO_SECRET_KEY=<your-secret-key>
AUDIT_CHECKPOINT_KEY=<your-checkpoint-secret>
DJANGO_DEBUG=True
```

For production configuration, PostgreSQL and Tigris environment variables must also be configured.

Never commit secret values, database credentials, or cloud storage credentials to GitHub.

### 5. Apply database migrations

```powershell
python manage.py migrate
```

### 6. Create an administrator account (optional)

```powershell
python manage.py createsuperuser
```

### 7. Run the development server

```powershell
python manage.py runserver
```

Open:

http://127.0.0.1:8000/documents/

## Running Tests

Run the complete Django test suite:

```powershell
python manage.py test
```

**Latest verified test result: 33 tests passed.**

## Production Deployment

TrustVault is deployed using:

- **Render:** Django application hosting.
- **Neon:** Managed PostgreSQL database.
- **Tigris:** Private document and audit checkpoint storage.

Production configuration is supplied through environment variables in the hosting platform.

The application uses Gunicorn as its production application server.

## Future Improvements

Potential future enhancements include:

- Dedicated audit-log dashboard.
- Advanced audit reporting and filtering.
- Independent off-site checkpoint backups.
- Automated security monitoring and alerts.
- Additional administrative and compliance features.

## Project Status

The core application has been deployed and its main workflows have been tested in production.

Verified functionality includes authentication, document upload, preview, download, sharing, permission enforcement, and access revocation.

The automated Django test suite currently passes 33 tests.

## License

This project is developed as part of a secure document-sharing application challenge.
