# TrustVault – Secure Document Sharing System

TrustVault is a Django-based web application designed to securely upload, manage, and share documents with controlled access permissions.

## Features

- User registration and authentication.
- Secure document uploads.
- Private document storage.
- Owner-based document access.
- Document viewing and downloading with permission checks.
- Document sharing and revocation service logic.
- Audit logging with SHA-256 hash chaining.
- HMAC-based audit checkpoint verification.
- File validation for supported document types and size limits.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Django |
| Database | SQLite (development), PostgreSQL (planned for production) |
| Frontend | HTML, CSS |
| File Validation | Pillow, pypdf |
| Audit Integrity | SHA-256, HMAC |
| Production Server | Gunicorn |

## Project Structure

```text
trustvault/
├── config/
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
│   └── views.py
├── manage.py
├── requirements.txt
└── README.md
```

## Local Setup

### 1. Clone the repository

```bash
git clone YOUR_REPOSITORY_URL
cd trustvault
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables

Set the following variables locally:

- `DJANGO_SECRET_KEY`
- `AUDIT_CHECKPOINT_KEY`

Never commit actual secret values to Git.

### 5. Apply migrations

```powershell
python manage.py migrate
```

### 6. Start the development server

```powershell
python manage.py runserver
```

Open `http://127.0.0.1:8000/documents/` in your browser.

## Security

- Documents are stored outside publicly accessible static directories.
- Access is checked server-side.
- File uploads are validated.
- Audit records use hash-chain integrity checks.
- Sensitive configuration values are stored in environment variables.

## Project Status

Core authentication, document upload, document viewing, downloading, and audit infrastructure have been implemented and tested.

Sharing/revocation user interface, production database configuration, deployment, and final security verification remain part of the development work.

## Disclaimer

This project is developed as part of a secure document-sharing application challenge. Production deployment requires additional security hardening and configuration.
