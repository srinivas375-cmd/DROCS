# D-ROCS

Deep Redundancy-Optimized Cloud Storage using Content-Aware Deduplication.

This project is a working prototype of a storage optimization system for cloud environments. It demonstrates:

- JWT-based user authentication with per-user storage ownership
- email-based forgot-password and reset link flow
- direct multi-cloud browsing and import from AWS S3, Azure Blob Storage, Google Cloud Storage, and Google Drive
- content-aware chunking instead of whole-file deduplication
- SHA-256-based duplicate chunk detection
- a shared physical chunk store with logical file references
- redundancy scoring that adapts to file importance and access frequency
- a lightweight dashboard for uploads, metrics, file inspection, deletion, and retrieval

## Features

### 1. Deep content-aware deduplication
Files are split into variable-sized chunks using a rolling-hash boundary detector. Each chunk is hashed, and only new chunks are physically stored.

### 2. JWT authentication and user-based storage ownership
Users can sign up, log in, and manage their own files through isolated dashboards. The backend issues signed JWT tokens, validates them on protected routes, and revokes them on logout. File listing, detail inspection, download, and deletion are scoped to the authenticated user.

### 3. Email and forgot-password reset flow
Each user account stores an email address. Users can request a password reset link through the forgot-password form. The system generates a time-limited reset token and:

- sends a real email if SMTP settings are configured
- returns a local demo reset link in development if SMTP is not configured

### 4. Logical reference management
Uploaded files are reconstructed from metadata stored in SQLite. This lets multiple files reuse the same physical chunk objects.

### 5. Direct multi-cloud import
Users can connect cloud sources from the dashboard and browse existing remote objects from:

- AWS S3
- Azure Blob Storage
- Google Cloud Storage (GCS)
- Google Drive

Selected cloud files can be imported directly into D-ROCS, either one at a time or in bulk. Imported files flow through the same deduplication, duplicate-upload validation, metadata, and redundancy logic as local uploads.

### 6. Redundancy-aware policy
Each file is assigned a redundancy level according to:

- declared importance: `low`, `normal`, `high`, `critical`
- observed access count from downloads

This models dynamic storage policy decisions for reliable but cost-aware cloud storage.

### 7. Dashboard metrics
The UI displays:

- logical size vs physical size
- saved storage bytes
- deduplication ratio
- total files and unique chunks
- per-file duplicate chunk counts and redundancy levels
- chunk-level detail for selected files, including shared chunk reference counts
- imported-cloud source details in the file detail panel

### 8. Safe file deletion and chunk cleanup
Files can be deleted from the dashboard. The system decreases chunk reference counts and physically removes a chunk only when it is no longer referenced by any logical file.

## Project Structure

```text
app.py
README.md
static/
  index.html
  style.css
  app.js
data/
  drocs.db
  chunks/
```

## How to Run

1. Open a terminal in the project folder.
2. Run:

```bash
python app.py
```

3. Open `http://127.0.0.1:8000`

## How It Works

1. A user uploads a file through the web interface.
2. The authenticated user works only within their own file workspace.
3. The user can optionally browse and import old files directly from supported cloud providers.
4. The backend divides the file into variable-sized chunks.
5. Each chunk is hashed using SHA-256.
6. If a chunk already exists, the system reuses it instead of storing it again.
7. The file is represented as an ordered list of chunk references.
8. When the file is downloaded, the chunks are reassembled in sequence.
9. The access count is incremented, and the redundancy level is recalculated.
10. When a file is deleted, orphaned chunks are reclaimed while shared chunks remain available to other files.

## Tech Stack

- Python 3.13
- `http.server` for the web server
- SQLite for metadata
- HTML, CSS, and vanilla JavaScript for the dashboard
- JWT authentication using signed tokens in `HttpOnly` cookies
- optional SMTP integration for reset emails
- AWS S3 integration through `boto3`
- Azure Blob integration through `azure-storage-blob`
- Google Cloud Storage integration through `google-cloud-storage`
- Google Drive import through Google Drive REST API access tokens

## Cloud Import Setup

The dashboard now includes a multi-cloud import section. To use it:

### AWS S3
- AWS region
- S3 bucket name
- optional prefix
- AWS access key ID
- AWS secret access key
- optional session token

### Azure Blob Storage
- container name
- optional prefix
- either connection string
- or account name + account key

### Google Cloud Storage
- bucket name
- optional prefix
- service account JSON

### Google Drive
- OAuth access token
- optional folder ID

Cloud credentials are used only for the current request and are not stored in the D-ROCS database.

## Optional Email Setup

To send real reset emails, set these environment variables before running the app:

- `DROCS_SMTP_HOST`
- `DROCS_SMTP_PORT`
- `DROCS_SMTP_USER`
- `DROCS_SMTP_PASSWORD`
- `DROCS_SMTP_FROM`
- `DROCS_SMTP_USE_TLS`
- `DROCS_APP_BASE_URL`

If SMTP is not configured, D-ROCS still works in demo mode by returning a reset link directly from the forgot-password API.

## Notes for Academic Presentation

This prototype focuses on the core idea of content-aware deduplication and redundancy optimization. In a production-scale cloud system, the redundancy layer would typically map to:

- replica placement across storage nodes
- erasure coding policies
- hot/cold storage class movement
- distributed metadata services

## Future Improvements

- add user authentication and multi-tenant storage
- support file deletion and reference-count cleanup
- add chunk-level encryption
- visualize chunk overlap across files
- introduce replica placement simulation across virtual storage nodes
- compare fixed-size chunking with content-defined chunking experimentally
