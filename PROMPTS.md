# AI Assistance Disclosure – TrustVault

## Purpose

This document records the use of AI assistance during the development of TrustVault.

## Areas Where AI Assistance Was Used

AI assistance was used to support:

- Understanding Django application architecture.
- Reviewing authentication and authorization implementation.
- Designing document upload and validation workflows.
- Understanding secure file storage practices.
- Developing audit logging and hash-chain integrity concepts.
- Debugging Python and Django errors.
- Preparing documentation and project setup instructions.
- Reviewing Git workflow and repository organization.

## Developer Responsibilities

The developer is responsible for:

- Understanding the generated or suggested code.
- Reviewing and integrating code into the project.
- Running application checks and automated tests.
- Verifying security controls.
- Identifying and documenting known limitations.
- Ensuring that the submitted implementation reflects the actual project state.

## Verification

AI-generated suggestions are not automatically considered correct or secure. Features must be tested in the application before being described as completed.

## Transparency

AI tools were used as development assistance. Final implementation, testing, review, and submission responsibilities remain with the developer.


# TrustVault – AI Prompts Documentation

This document records the AI prompts used or adapted during the development of TrustVault. AI assistance was used to support project planning, implementation, debugging, security analysis, testing, and documentation.

## 1. Project Planning and Architecture

**Prompt:**

"Help me design a secure document-sharing application using Django. The system should support user registration, authentication, document uploads, permission-based sharing, access revocation, and audit logging. Suggest a suitable architecture, Django app structure, database models, and implementation workflow."

## 2. Authentication and User Management

**Prompt:**

"Help implement secure user registration and login functionality in Django using Django's built-in authentication system. Ensure that authenticated sessions are handled securely and unauthorized users cannot access protected pages."

## 3. Document Upload and Validation

**Prompt:**

"Implement a secure document upload system in Django. Include file validation, file size restrictions, document ownership, and appropriate error handling. Ensure uploaded documents are not publicly accessible."

## 4. Permission-Based Access Control

**Prompt:**

"Design server-side document authorization for a Django application. Document owners should have full control, while shared users should receive either VIEW or DOWNLOAD permission. Ensure that permissions are checked on every relevant request."

## 5. Document Sharing and Revocation

**Prompt:**

"Implement document-sharing functionality using Django models and views. Owners should be able to share documents with other registered users and assign VIEW or DOWNLOAD permissions. Provide immediate access revocation and ensure revoked users cannot access documents through previously known URLs."

## 6. Private Cloud Storage Integration

**Prompt:**

"Help integrate private Tigris object storage with a Django application. Uploaded documents should remain private, and file access should be controlled through server-side authorization rather than public object URLs. Use environment variables for storage credentials."

## 7. Audit Logging and Hash-Chain Integrity

**Prompt:**

"Design a tamper-evident audit logging mechanism for a Django application using SHA-256 hash chaining. Each audit record should include its event data and the previous record's hash. Explain how to verify the integrity of the audit chain and detect unauthorized modifications."

## 8. HMAC-Signed Audit Checkpoints

**Prompt:**

"Implement signed audit checkpoints using HMAC-SHA256. Checkpoints should record the latest audit entry identifier and hash. Explain how checkpoint signatures can be generated and verified using a secret key, with appropriate security considerations."

## 9. Testing and Security Verification

**Prompt:**

"Help create Django tests for a secure document-sharing application. Cover authentication, unauthorized document access, VIEW and DOWNLOAD permissions, document sharing, access revocation, ownership restrictions, and audit-log integrity."

## 10. Debugging and Deployment

**Prompt:**

"Help troubleshoot Django application errors and prepare the application for production deployment on Render. Review environment configuration, PostgreSQL connectivity, Gunicorn, HTTPS settings, private cloud storage, and production security requirements."

## 11. Documentation

**Prompt:**

"Help prepare technical documentation for a Django-based secure document-sharing system. Document the project architecture, technology stack, features, security implementation, threat model, installation instructions, testing process, and production deployment."

---

## AI Usage and Verification

AI assistance was used as a development aid for architecture discussions, implementation guidance, debugging, testing strategies, and technical documentation.

Generated suggestions and code were reviewed, adapted, and tested during development. Final implementation decisions and application verification were based on the project's actual requirements and testing results.