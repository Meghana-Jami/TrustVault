# TrustVault – Threat Model

## 1. Overview

TrustVault is a secure document-sharing application. This document identifies potential security threats and the controls implemented or planned to mitigate them.

## 2. Assets to Protect

- User credentials and authenticated sessions.
- Uploaded documents and their contents.
- Document ownership and sharing permissions.
- Audit logs and integrity checkpoints.
- Application secrets and database credentials.

## 3. Threats and Mitigations

| Threat | Potential Impact | Mitigation |
|---|---|---|
| Unauthorized document access | Exposure of private documents | Authentication and server-side permission checks |
| Access after revocation | Previously shared documents remain accessible | Check active sharing permissions on every request |
| Unauthorized download | A view-only user downloads a document | Separate viewing and downloading authorization |
| Unauthorized sharing or revocation | An attacker changes document access | Restrict sharing management to document owners |
| Malicious file uploads | Application compromise or resource abuse | File type, size, and content validation |
| Public file exposure | Private documents become accessible through direct URLs | Store files outside publicly served directories |
| Audit log modification | Loss of accountability | Hash chaining and database-level update/delete protection |
| Audit checkpoint tampering | Undetected alteration of audit history | HMAC-based checkpoint verification |
| Credential compromise | Unauthorized account access | Django password hashing and authenticated sessions |
| Secret exposure | Compromise of application security | Environment variables and Git ignore rules |

## 4. Security Gate Tests

The following scenarios must be tested:

- G1: Unauthorized users cannot access private documents.
- G2: Revoked users immediately lose access.
- G3: View-only users cannot download documents.
- G4: Only document owners can share, revoke, or delete documents.
- G5: Audit history integrity can be verified and unauthorized modifications are prevented.

## 5. Known Limitations and Production Risks

- SQLite is currently used for development. PostgreSQL is required for reliable production transaction locking.
- The audit checkpoint should be stored in an independent trusted location for stronger protection against database and server compromise.
- Production deployment requires HTTPS, secure cookie settings, appropriate host configuration, and `DEBUG=False`.
- File validation does not eliminate every possible malicious-file risk. Additional malware scanning may be required.
- Production database-level audit protections must be verified for the selected database.

## 6. Security Scope

This threat model describes the intended security controls and known risks. A mitigation should only be considered verified after its corresponding security test has passed.
