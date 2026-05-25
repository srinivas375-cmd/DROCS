import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
import os
import re
import smtplib
import urllib.request
import urllib.error
from dataclasses import dataclass
from datetime import datetime, timezone
from email.parser import BytesParser
from email.policy import default
from email.message import EmailMessage
from http.cookies import SimpleCookie
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterable
from urllib.parse import parse_qs, urlencode, urlparse
from base64 import urlsafe_b64decode, urlsafe_b64encode
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from azure.storage.blob import BlobServiceClient
from google.cloud import storage as gcs_storage
from google.oauth2 import service_account


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CHUNK_DIR = DATA_DIR / "chunks"
DB_PATH = DATA_DIR / "drocs.db"
STATIC_DIR = BASE_DIR / "static"

HOST = "127.0.0.1"
PORT = 8000
JWT_SECRET = os.environ.get("DROCS_JWT_SECRET", "drocs-dev-secret-change-me")
JWT_EXPIRY_SECONDS = 60 * 60 * 12
RESET_TOKEN_EXPIRY_SECONDS = 60 * 30
APP_BASE_URL = os.environ.get("DROCS_APP_BASE_URL", f"http://{HOST}:{PORT}")
SMTP_HOST = os.environ.get("DROCS_SMTP_HOST")
SMTP_PORT = int(os.environ.get("DROCS_SMTP_PORT", "587"))
SMTP_USER = os.environ.get("DROCS_SMTP_USER")
SMTP_PASSWORD = os.environ.get("DROCS_SMTP_PASSWORD")
SMTP_FROM = os.environ.get("DROCS_SMTP_FROM", "no-reply@drocs.local")
SMTP_USE_TLS = os.environ.get("DROCS_SMTP_USE_TLS", "true").lower() != "false"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _b64url_encode(data: bytes) -> str:
    return urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return urlsafe_b64decode(data + padding)


def create_jwt_token(user_id: int, username: str) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "username": username,
        "jti": secrets.token_hex(12),
        "iat": int(time.time()),
        "exp": int(time.time()) + JWT_EXPIRY_SECONDS,
    }
    header_part = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_part = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_part}.{payload_part}".encode("ascii")
    signature = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_part}.{payload_part}.{_b64url_encode(signature)}"


def verify_jwt_token(token: str | None) -> dict | None:
    if not token:
        return None

    try:
        header_part, payload_part, signature_part = token.split(".")
    except ValueError:
        return None

    signing_input = f"{header_part}.{payload_part}".encode("ascii")
    expected_signature = hmac.new(
        JWT_SECRET.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    actual_signature = _b64url_decode(signature_part)
    if not hmac.compare_digest(expected_signature, actual_signature):
        return None

    try:
        payload = json.loads(_b64url_decode(payload_part).decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return None

    if payload.get("exp", 0) < int(time.time()):
        return None

    return payload


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, digest = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()
    return hmac.compare_digest(candidate, digest)


def validate_username(username: str) -> str:
    normalized = username.strip().lower()
    if len(normalized) < 3 or len(normalized) > 24:
        raise ValueError("Username must be 3 to 24 characters.")
    allowed = set("abcdefghijklmnopqrstuvwxyz0123456789._-")
    if any(char not in allowed for char in normalized):
        raise ValueError("Username may contain only letters, numbers, dot, underscore, and hyphen.")
    return normalized


def validate_password(password: str) -> None:
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters.")
    if len(password) > 128:
        raise ValueError("Password is too long.")


def validate_email(email: str) -> str:
    normalized = email.strip().lower()
    if len(normalized) > 254:
        raise ValueError("Email is too long.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


@dataclass
class ChunkRecord:
    digest: str
    size: int
    payload: bytes


class CloudImportError(Exception):
    pass


def _normalize_s3_config(payload: dict) -> dict:
    bucket = str(payload.get("bucket", "")).strip()
    region = str(payload.get("region", "")).strip() or "us-east-1"
    access_key_id = str(payload.get("accessKeyId", "")).strip()
    secret_access_key = str(payload.get("secretAccessKey", "")).strip()
    session_token = str(payload.get("sessionToken", "")).strip()
    prefix = str(payload.get("prefix", "")).strip()

    if not bucket:
        raise CloudImportError("S3 bucket is required.")
    if not access_key_id or not secret_access_key:
        raise CloudImportError("AWS access key and secret key are required.")

    return {
        "provider": "aws-s3",
        "bucket": bucket,
        "region": region,
        "accessKeyId": access_key_id,
        "secretAccessKey": secret_access_key,
        "sessionToken": session_token,
        "prefix": prefix,
    }


def _build_s3_client(config: dict):
    return boto3.client(
        "s3",
        region_name=config["region"],
        aws_access_key_id=config["accessKeyId"],
        aws_secret_access_key=config["secretAccessKey"],
        aws_session_token=config["sessionToken"] or None,
    )


def _list_s3_objects(config: dict) -> list[dict]:
    client = _build_s3_client(config)
    params = {"Bucket": config["bucket"], "MaxKeys": 100}
    if config["prefix"]:
        params["Prefix"] = config["prefix"]

    try:
        response = client.list_objects_v2(**params)
    except (ClientError, BotoCoreError) as exc:
        raise CloudImportError(f"Unable to list S3 objects: {exc}")

    objects = []
    for item in response.get("Contents", []):
        key = item["Key"]
        if key.endswith("/"):
            continue
        objects.append(
            {
                "key": key,
                "size": item["Size"],
                "lastModified": item["LastModified"].isoformat(),
                "etag": item.get("ETag", "").strip('"'),
                "bucket": config["bucket"],
                "provider": "aws-s3",
            }
        )
    return objects


def _fetch_s3_object_bytes(config: dict, object_key: str) -> tuple[str, bytes]:
    client = _build_s3_client(config)
    try:
        response = client.get_object(Bucket=config["bucket"], Key=object_key)
        payload = response["Body"].read()
    except (ClientError, BotoCoreError) as exc:
        raise CloudImportError(f"Unable to fetch S3 object: {exc}")
    return Path(object_key).name or object_key, payload


def _normalize_azure_blob_config(payload: dict) -> dict:
    account_name = str(payload.get("accountName", "")).strip()
    account_key = str(payload.get("accountKey", "")).strip()
    connection_string = str(payload.get("connectionString", "")).strip()
    container = str(payload.get("container", "")).strip()
    prefix = str(payload.get("prefix", "")).strip()

    if not container:
        raise CloudImportError("Azure Blob container is required.")
    if not connection_string and (not account_name or not account_key):
        raise CloudImportError("Provide either Azure connection string or account name and account key.")

    return {
        "provider": "azure-blob",
        "accountName": account_name,
        "accountKey": account_key,
        "connectionString": connection_string,
        "container": container,
        "prefix": prefix,
    }


def _build_azure_blob_service(config: dict):
    if config["connectionString"]:
        return BlobServiceClient.from_connection_string(config["connectionString"])
    account_url = f"https://{config['accountName']}.blob.core.windows.net"
    return BlobServiceClient(account_url=account_url, credential=config["accountKey"])


def _list_azure_blob_objects(config: dict) -> list[dict]:
    try:
        service = _build_azure_blob_service(config)
        container_client = service.get_container_client(config["container"])
        blobs = container_client.list_blobs(name_starts_with=config["prefix"] or None)
        objects = []
        for blob in blobs:
            objects.append(
                {
                    "key": blob.name,
                    "size": blob.size or 0,
                    "lastModified": blob.last_modified.isoformat() if blob.last_modified else None,
                    "etag": (blob.etag or "").strip('"'),
                    "bucket": config["container"],
                    "provider": "azure-blob",
                }
            )
            if len(objects) >= 100:
                break
        return objects
    except Exception as exc:
        raise CloudImportError(f"Unable to list Azure Blob objects: {exc}")


def _fetch_azure_blob_bytes(config: dict, object_key: str) -> tuple[str, bytes]:
    try:
        service = _build_azure_blob_service(config)
        blob_client = service.get_blob_client(container=config["container"], blob=object_key)
        payload = blob_client.download_blob().readall()
        return Path(object_key).name or object_key, payload
    except Exception as exc:
        raise CloudImportError(f"Unable to fetch Azure Blob object: {exc}")


def _normalize_gcs_config(payload: dict) -> dict:
    bucket = str(payload.get("bucket", "")).strip()
    prefix = str(payload.get("prefix", "")).strip()
    service_account_json = str(payload.get("serviceAccountJson", "")).strip()
    if not bucket:
        raise CloudImportError("Google Cloud Storage bucket is required.")
    if not service_account_json:
        raise CloudImportError("Google service account JSON is required for GCS.")
    return {
        "provider": "google-gcs",
        "bucket": bucket,
        "prefix": prefix,
        "serviceAccountJson": service_account_json,
    }


def _build_gcs_client(config: dict):
    try:
        info = json.loads(config["serviceAccountJson"])
        credentials = service_account.Credentials.from_service_account_info(info)
        return gcs_storage.Client(credentials=credentials, project=info.get("project_id"))
    except Exception as exc:
        raise CloudImportError(f"Invalid Google service account JSON: {exc}")


def _list_gcs_objects(config: dict) -> list[dict]:
    try:
        client = _build_gcs_client(config)
        bucket = client.bucket(config["bucket"])
        blobs = client.list_blobs(bucket, prefix=config["prefix"] or None, max_results=100)
        objects = []
        for blob in blobs:
            objects.append(
                {
                    "key": blob.name,
                    "size": blob.size or 0,
                    "lastModified": blob.updated.isoformat() if blob.updated else None,
                    "etag": blob.etag or "",
                    "bucket": config["bucket"],
                    "provider": "google-gcs",
                }
            )
        return objects
    except CloudImportError:
        raise
    except Exception as exc:
        raise CloudImportError(f"Unable to list GCS objects: {exc}")


def _fetch_gcs_bytes(config: dict, object_key: str) -> tuple[str, bytes]:
    try:
        client = _build_gcs_client(config)
        blob = client.bucket(config["bucket"]).blob(object_key)
        return Path(object_key).name or object_key, blob.download_as_bytes()
    except CloudImportError:
        raise
    except Exception as exc:
        raise CloudImportError(f"Unable to fetch GCS object: {exc}")


def _normalize_google_drive_config(payload: dict) -> dict:
    access_token = str(payload.get("accessToken", "")).strip()
    folder_id = str(payload.get("folderId", "")).strip()
    if not access_token:
        raise CloudImportError("Google Drive access token is required.")
    return {
        "provider": "google-drive",
        "accessToken": access_token,
        "folderId": folder_id,
    }


def _google_drive_request(config: dict, path: str) -> dict | bytes:
    req = urllib.request.Request(
        path,
        headers={"Authorization": f"Bearer {config['accessToken']}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            payload = response.read()
            content_type = response.headers.get("Content-Type", "")
            if "application/json" in content_type:
                return json.loads(payload.decode("utf-8"))
            return payload
    except urllib.error.HTTPError as exc:
        try:
            message = exc.read().decode("utf-8")
        except Exception:
            message = str(exc)
        raise CloudImportError(f"Google Drive request failed: {message}")
    except Exception as exc:
        raise CloudImportError(f"Google Drive request failed: {exc}")


def _list_google_drive_objects(config: dict) -> list[dict]:
    query_parts = ["trashed=false", "mimeType != 'application/vnd.google-apps.folder'"]
    if config["folderId"]:
        query_parts.append(f"'{config['folderId']}' in parents")
    query = " and ".join(query_parts)
    url = (
        "https://www.googleapis.com/drive/v3/files?"
        + urlencode(
            {
                "q": query,
                "fields": "files(id,name,size,modifiedTime,mimeType)",
                "pageSize": 100,
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            }
        )
    )
    payload = _google_drive_request(config, url)
    files = []
    for item in payload.get("files", []):
        if str(item.get("mimeType", "")).startswith("application/vnd.google-apps"):
            continue
        files.append(
            {
                "key": item["id"],
                "displayName": item["name"],
                "size": int(item.get("size", 0)),
                "lastModified": item.get("modifiedTime"),
                "etag": "",
                "bucket": config["folderId"] or "drive-root",
                "provider": "google-drive",
            }
        )
    return files


def _fetch_google_drive_bytes(config: dict, object_key: str, object_name: str | None = None) -> tuple[str, bytes]:
    url = f"https://www.googleapis.com/drive/v3/files/{object_key}?alt=media&supportsAllDrives=true"
    payload = _google_drive_request(config, url)
    filename = object_name or object_key
    return filename, payload


def _normalize_cloud_config(provider: str, payload: dict) -> dict:
    if provider == "aws-s3":
        return _normalize_s3_config(payload)
    if provider == "azure-blob":
        return _normalize_azure_blob_config(payload)
    if provider == "google-gcs":
        return _normalize_gcs_config(payload)
    if provider == "google-drive":
        return _normalize_google_drive_config(payload)
    raise CloudImportError("Unsupported cloud provider.")


def _list_cloud_objects(provider: str, config: dict) -> list[dict]:
    if provider == "aws-s3":
        return _list_s3_objects(config)
    if provider == "azure-blob":
        return _list_azure_blob_objects(config)
    if provider == "google-gcs":
        return _list_gcs_objects(config)
    if provider == "google-drive":
        return _list_google_drive_objects(config)
    raise CloudImportError("Unsupported cloud provider.")


def _fetch_cloud_object(provider: str, config: dict, object_key: str, object_name: str | None = None) -> tuple[str, bytes]:
    if provider == "aws-s3":
        return _fetch_s3_object_bytes(config, object_key)
    if provider == "azure-blob":
        return _fetch_azure_blob_bytes(config, object_key)
    if provider == "google-gcs":
        return _fetch_gcs_bytes(config, object_key)
    if provider == "google-drive":
        return _fetch_google_drive_bytes(config, object_key, object_name)
    raise CloudImportError("Unsupported cloud provider.")


class DrocsStorage:
    def __init__(self, db_path: Path, chunk_dir: Path) -> None:
        self.db_path = db_path
        self.chunk_dir = chunk_dir
        self.lock = threading.Lock()
        self.chunk_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_db(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner_user_id INTEGER,
                    file_digest TEXT,
                    original_name TEXT NOT NULL,
                    total_size INTEGER NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    importance TEXT NOT NULL,
                    redundancy_level INTEGER NOT NULL,
                    access_count INTEGER NOT NULL DEFAULT 0,
                    uploaded_at TEXT NOT NULL,
                    last_accessed_at TEXT,
                    FOREIGN KEY (owner_user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    digest TEXT PRIMARY KEY,
                    chunk_size INTEGER NOT NULL,
                    ref_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS file_chunks (
                    file_id INTEGER NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    chunk_digest TEXT NOT NULL,
                    chunk_size INTEGER NOT NULL,
                    PRIMARY KEY (file_id, chunk_index),
                    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE,
                    FOREIGN KEY (chunk_digest) REFERENCES chunks(digest)
                );

                CREATE TABLE IF NOT EXISTS file_sources (
                    file_id INTEGER PRIMARY KEY,
                    provider TEXT NOT NULL,
                    source_container TEXT,
                    source_key TEXT,
                    source_name TEXT,
                    imported_at TEXT NOT NULL,
                    metadata_json TEXT,
                    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    email TEXT UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS revoked_tokens (
                    jti TEXT PRIMARY KEY,
                    expires_at INTEGER NOT NULL,
                    revoked_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS password_reset_tokens (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                """
            )
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(files)").fetchall()
            }
            if "owner_user_id" not in columns:
                connection.execute("ALTER TABLE files ADD COLUMN owner_user_id INTEGER")
                connection.commit()
            if "file_digest" not in columns:
                connection.execute("ALTER TABLE files ADD COLUMN file_digest TEXT")
                connection.commit()
            user_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(users)").fetchall()
            }
            if "email" not in user_columns:
                connection.execute("ALTER TABLE users ADD COLUMN email TEXT")
                connection.commit()
            self._backfill_file_digests(connection)

    def _backfill_file_digests(self, connection: sqlite3.Connection) -> None:
        rows = connection.execute(
            """
            SELECT id
            FROM files
            WHERE file_digest IS NULL OR file_digest = ''
            """
        ).fetchall()
        if not rows:
            return

        for row in rows:
            file_id = row["id"]
            chunk_rows = connection.execute(
                """
                SELECT chunk_digest
                FROM file_chunks
                WHERE file_id = ?
                ORDER BY chunk_index ASC
                """,
                (file_id,),
            ).fetchall()
            payload = bytearray()
            for chunk_row in chunk_rows:
                payload.extend(self._chunk_path(chunk_row["chunk_digest"]).read_bytes())
            connection.execute(
                "UPDATE files SET file_digest = ? WHERE id = ?",
                (self._calculate_file_digest(bytes(payload)), file_id),
            )
        connection.commit()

    def _chunk_path(self, digest: str) -> Path:
        return self.chunk_dir / digest[:2] / f"{digest}.bin"

    def _write_chunk(self, chunk: ChunkRecord) -> None:
        target = self._chunk_path(chunk.digest)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(chunk.payload)

    def _iter_chunks(self, content: bytes) -> Iterable[ChunkRecord]:
        if not content:
            digest = hashlib.sha256(b"").hexdigest()
            yield ChunkRecord(digest=digest, size=0, payload=b"")
            return

        min_size = 2 * 1024
        avg_size = 4 * 1024
        max_size = 8 * 1024
        mask = avg_size - 1
        window = 48

        rolling_hash = 0
        start = 0

        for index, byte in enumerate(content):
            rolling_hash = ((rolling_hash << 1) + byte + 1) & 0xFFFFFFFF
            if index - start >= window:
                rolling_hash ^= (content[index - window] + 1) << 1

            chunk_len = index - start + 1
            boundary_hit = chunk_len >= min_size and (rolling_hash & mask) == 0
            max_reached = chunk_len >= max_size

            if boundary_hit or max_reached:
                payload = content[start : index + 1]
                digest = hashlib.sha256(payload).hexdigest()
                yield ChunkRecord(digest=digest, size=len(payload), payload=payload)
                start = index + 1
                rolling_hash = 0

        if start < len(content):
            payload = content[start:]
            digest = hashlib.sha256(payload).hexdigest()
            yield ChunkRecord(digest=digest, size=len(payload), payload=payload)

    def _determine_redundancy_level(self, importance: str, access_count: int) -> int:
        base_level = {
            "low": 1,
            "normal": 2,
            "high": 3,
            "critical": 4,
        }.get(importance, 2)

        if access_count >= 20:
            return max(base_level, 4)
        if access_count >= 10:
            return max(base_level, 3)
        if access_count >= 5:
            return max(base_level, 2)
        return base_level

    def _calculate_file_digest(self, content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    def create_user(self, username: str, email: str, password: str) -> dict:
        normalized = validate_username(username)
        normalized_email = validate_email(email)
        validate_password(password)

        with self.lock:
            with self._connect() as connection:
                exists = connection.execute(
                    "SELECT id FROM users WHERE username = ? OR email = ?",
                    (normalized, normalized_email),
                ).fetchone()
                if exists is not None:
                    raise ValueError("Username or email already exists.")

                created_at = utc_now()
                cursor = connection.cursor()
                cursor.execute(
                    """
                    INSERT INTO users (username, email, password_hash, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (normalized, normalized_email, hash_password(password), created_at),
                )
                connection.commit()
                return {
                    "id": cursor.lastrowid,
                    "username": normalized,
                    "email": normalized_email,
                    "createdAt": created_at,
                }

    def authenticate_user(self, identifier: str, password: str) -> dict | None:
        normalized = identifier.strip().lower()
        if "@" in normalized:
            normalized = validate_email(normalized)
            query = "SELECT id, username, email, password_hash, created_at FROM users WHERE email = ?"
        else:
            normalized = validate_username(normalized)
            query = "SELECT id, username, email, password_hash, created_at FROM users WHERE username = ?"
        validate_password(password)
        with self._connect() as connection:
            row = connection.execute(query, (normalized,)).fetchone()
            if row is None or not verify_password(password, row["password_hash"]):
                return None

            return {
                "id": row["id"],
                "username": row["username"],
                "email": row["email"],
                "createdAt": row["created_at"],
            }

    def get_user_by_id(self, user_id: int) -> dict | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, username, email, created_at
                FROM users
                WHERE id = ?
                """,
                (user_id,),
            ).fetchone()
            if row is None:
                return None
            return {
                "id": row["id"],
                "username": row["username"],
                "email": row["email"],
                "createdAt": row["created_at"],
            }

    def create_password_reset_token(self, email: str) -> tuple[dict | None, str | None]:
        normalized_email = validate_email(email)
        with self.lock:
            with self._connect() as connection:
                user = connection.execute(
                    """
                    SELECT id, username, email, created_at
                    FROM users
                    WHERE email = ?
                    """,
                    (normalized_email,),
                ).fetchone()
                if user is None:
                    return None, None

                token = secrets.token_urlsafe(32)
                expires_at = int(time.time()) + RESET_TOKEN_EXPIRY_SECONDS
                connection.execute(
                    "DELETE FROM password_reset_tokens WHERE user_id = ? OR expires_at < ?",
                    (user["id"], int(time.time())),
                )
                connection.execute(
                    """
                    INSERT INTO password_reset_tokens (token, user_id, expires_at, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (token, user["id"], expires_at, utc_now()),
                )
                connection.commit()
                return {
                    "id": user["id"],
                    "username": user["username"],
                    "email": user["email"],
                    "createdAt": user["created_at"],
                }, token

    def reset_password(self, token: str, new_password: str) -> dict | None:
        validate_password(new_password)
        with self.lock:
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT prt.user_id, prt.expires_at, u.username, u.email, u.created_at
                    FROM password_reset_tokens prt
                    JOIN users u ON u.id = prt.user_id
                    WHERE prt.token = ?
                    """,
                    (token,),
                ).fetchone()
                if row is None or row["expires_at"] < int(time.time()):
                    connection.execute("DELETE FROM password_reset_tokens WHERE token = ?", (token,))
                    connection.commit()
                    return None

                connection.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (hash_password(new_password), row["user_id"]),
                )
                connection.execute(
                    "DELETE FROM password_reset_tokens WHERE user_id = ?",
                    (row["user_id"],),
                )
                connection.commit()
                return {
                    "id": row["user_id"],
                    "username": row["username"],
                    "email": row["email"],
                    "createdAt": row["created_at"],
                }

    def revoke_token(self, jti: str, expires_at: int) -> None:
        with self.lock:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO revoked_tokens (jti, expires_at, revoked_at)
                    VALUES (?, ?, ?)
                    """,
                    (jti, expires_at, utc_now()),
                )
                connection.execute(
                    "DELETE FROM revoked_tokens WHERE expires_at < ?",
                    (int(time.time()),),
                )
                connection.commit()

    def is_token_revoked(self, jti: str | None) -> bool:
        if not jti:
            return False
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM revoked_tokens WHERE jti = ?",
                (jti,),
            ).fetchone()
            return row is not None

    def store_file(
        self,
        owner_user_id: int,
        filename: str,
        content: bytes,
        importance: str,
        source_info: dict | None = None,
    ) -> dict:
        safe_importance = importance if importance in {"low", "normal", "high", "critical"} else "normal"
        chunks = list(self._iter_chunks(content))
        uploaded_at = utc_now()
        file_digest = self._calculate_file_digest(content)

        with self.lock:
            with self._connect() as connection:
                cursor = connection.cursor()
                existing = cursor.execute(
                    """
                    SELECT id, original_name
                    FROM files
                    WHERE owner_user_id = ? AND file_digest = ?
                    """,
                    (owner_user_id, file_digest),
                ).fetchone()
                if existing is not None:
                    raise ValueError(
                        f"This document is already uploaded as {existing['original_name']}."
                    )

                cursor.execute(
                    """
                    INSERT INTO files (
                        owner_user_id,
                        file_digest,
                        original_name,
                        total_size,
                        chunk_count,
                        importance,
                        redundancy_level,
                        uploaded_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        owner_user_id,
                        file_digest,
                        filename,
                        len(content),
                        len(chunks),
                        safe_importance,
                        self._determine_redundancy_level(safe_importance, 0),
                        uploaded_at,
                    ),
                )
                file_id = cursor.lastrowid

                for chunk_index, chunk in enumerate(chunks):
                    row = cursor.execute(
                        "SELECT digest FROM chunks WHERE digest = ?",
                        (chunk.digest,),
                    ).fetchone()
                    if row is None:
                        self._write_chunk(chunk)
                        cursor.execute(
                            """
                            INSERT INTO chunks (digest, chunk_size, ref_count, created_at)
                            VALUES (?, ?, ?, ?)
                            """,
                            (chunk.digest, chunk.size, 1, uploaded_at),
                        )
                    else:
                        cursor.execute(
                            "UPDATE chunks SET ref_count = ref_count + 1 WHERE digest = ?",
                            (chunk.digest,),
                        )

                    cursor.execute(
                        """
                        INSERT INTO file_chunks (file_id, chunk_index, chunk_digest, chunk_size)
                        VALUES (?, ?, ?, ?)
                        """,
                        (file_id, chunk_index, chunk.digest, chunk.size),
                    )

                if source_info is not None:
                    cursor.execute(
                        """
                        INSERT OR REPLACE INTO file_sources (
                            file_id,
                            provider,
                            source_container,
                            source_key,
                            source_name,
                            imported_at,
                            metadata_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            file_id,
                            source_info.get("provider", "unknown"),
                            source_info.get("container"),
                            source_info.get("key"),
                            source_info.get("name"),
                            uploaded_at,
                            json.dumps(source_info),
                        ),
                    )

                connection.commit()

        return self.get_file(owner_user_id, file_id)

    def get_file(self, owner_user_id: int, file_id: int) -> dict | None:
        with self._connect() as connection:
            row = self._fetch_file_row(connection, owner_user_id, file_id)
            if row is None:
                return None

            duplicate_chunks = self._count_duplicate_chunks(connection, file_id)
            return self._serialize_file(row, duplicate_chunks)

    def list_files(self, owner_user_id: int) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, owner_user_id, file_digest, original_name, total_size, chunk_count, importance,
                       redundancy_level, access_count, uploaded_at, last_accessed_at
                FROM files
                WHERE owner_user_id = ?
                ORDER BY uploaded_at DESC
                """,
                (owner_user_id,),
            ).fetchall()

            files = []
            for row in rows:
                duplicate_chunks = self._count_duplicate_chunks(connection, row["id"])
                files.append(self._serialize_file(row, duplicate_chunks))
            return files

    def file_detail(self, owner_user_id: int, file_id: int) -> dict | None:
        with self._connect() as connection:
            row = self._fetch_file_row(connection, owner_user_id, file_id)
            if row is None:
                return None

            chunk_rows = connection.execute(
                """
                SELECT
                    fc.chunk_index,
                    fc.chunk_digest,
                    fc.chunk_size,
                    c.ref_count
                FROM file_chunks fc
                JOIN chunks c ON c.digest = fc.chunk_digest
                WHERE fc.file_id = ?
                ORDER BY fc.chunk_index ASC
                """,
                (file_id,),
            ).fetchall()

            duplicate_chunks = self._count_duplicate_chunks(connection, file_id)
            reused_bytes = sum(chunk["chunk_size"] for chunk in chunk_rows if chunk["ref_count"] > 1)
            source_row = connection.execute(
                """
                SELECT provider, source_container, source_key, source_name, imported_at, metadata_json
                FROM file_sources
                WHERE file_id = ?
                """,
                (file_id,),
            ).fetchone()

            detail = self._serialize_file(row, duplicate_chunks)
            detail["reusedBytes"] = reused_bytes
            detail["cloudSource"] = (
                {
                    "provider": source_row["provider"],
                    "container": source_row["source_container"],
                    "key": source_row["source_key"],
                    "name": source_row["source_name"],
                    "importedAt": source_row["imported_at"],
                    "metadata": json.loads(source_row["metadata_json"]) if source_row["metadata_json"] else {},
                }
                if source_row
                else None
            )
            detail["chunks"] = [
                {
                    "index": chunk["chunk_index"],
                    "digest": chunk["chunk_digest"],
                    "size": chunk["chunk_size"],
                    "referenceCount": chunk["ref_count"],
                    "isShared": chunk["ref_count"] > 1,
                }
                for chunk in chunk_rows
            ]
            return detail

    def delete_file(self, owner_user_id: int, file_id: int) -> dict | None:
        with self.lock:
            with self._connect() as connection:
                row = self._fetch_file_row(connection, owner_user_id, file_id)
                if row is None:
                    return None

                chunk_rows = connection.execute(
                    """
                    SELECT chunk_digest
                    FROM file_chunks
                    WHERE file_id = ?
                    ORDER BY chunk_index ASC
                    """,
                    (file_id,),
                ).fetchall()

                deleted_chunks = 0
                reclaimed_bytes = 0

                for chunk_row in chunk_rows:
                    digest = chunk_row["chunk_digest"]
                    chunk_meta = connection.execute(
                        "SELECT chunk_size, ref_count FROM chunks WHERE digest = ?",
                        (digest,),
                    ).fetchone()
                    if chunk_meta is None:
                        continue

                    if chunk_meta["ref_count"] <= 1:
                        connection.execute("DELETE FROM chunks WHERE digest = ?", (digest,))
                        chunk_path = self._chunk_path(digest)
                        if chunk_path.exists():
                            chunk_path.unlink()
                            parent = chunk_path.parent
                            if parent.exists():
                                try:
                                    if not any(parent.iterdir()):
                                        parent.rmdir()
                                except OSError:
                                    # Directory cleanup is best-effort only; synced folders like
                                    # OneDrive can temporarily deny directory removal.
                                    pass
                        deleted_chunks += 1
                        reclaimed_bytes += chunk_meta["chunk_size"]
                    else:
                        connection.execute(
                            "UPDATE chunks SET ref_count = ref_count - 1 WHERE digest = ?",
                            (digest,),
                        )

                connection.execute("DELETE FROM files WHERE id = ?", (file_id,))
                connection.commit()

                return {
                    "id": row["id"],
                    "name": row["original_name"],
                    "deletedChunks": deleted_chunks,
                    "reclaimedBytes": reclaimed_bytes,
                }

    def rebuild_file(self, owner_user_id: int, file_id: int) -> tuple[str, bytes] | None:
        with self.lock:
            with self._connect() as connection:
                file_row = connection.execute(
                    """
                    SELECT original_name, importance, access_count
                    FROM files
                    WHERE id = ? AND owner_user_id = ?
                    """,
                    (file_id, owner_user_id),
                ).fetchone()
                if file_row is None:
                    return None

                rows = connection.execute(
                    """
                    SELECT chunk_digest
                    FROM file_chunks
                    WHERE file_id = ?
                    ORDER BY chunk_index ASC
                    """,
                    (file_id,),
                ).fetchall()

                payload = bytearray()
                for row in rows:
                    payload.extend(self._chunk_path(row["chunk_digest"]).read_bytes())

                access_count = file_row["access_count"] + 1
                redundancy = self._determine_redundancy_level(file_row["importance"], access_count)
                connection.execute(
                    """
                    UPDATE files
                    SET access_count = ?, last_accessed_at = ?, redundancy_level = ?
                    WHERE id = ?
                    """,
                    (access_count, utc_now(), redundancy, file_id),
                )
                connection.commit()

                return file_row["original_name"], bytes(payload)

    def stats(self, owner_user_id: int) -> dict:
        with self._connect() as connection:
            file_totals = connection.execute(
                """
                SELECT
                    COUNT(*) AS file_count,
                    COALESCE(SUM(total_size), 0) AS logical_bytes,
                    COALESCE(SUM(chunk_count), 0) AS logical_chunk_refs,
                    COALESCE(AVG(redundancy_level), 0) AS average_redundancy
                FROM files
                WHERE owner_user_id = ?
                """,
                (owner_user_id,),
            ).fetchone()

            chunk_totals = connection.execute(
                """
                SELECT
                    COUNT(*) AS unique_chunks,
                    COALESCE(SUM(chunk_size), 0) AS physical_bytes
                FROM (
                    SELECT DISTINCT c.digest, c.chunk_size
                    FROM chunks c
                    JOIN file_chunks fc ON fc.chunk_digest = c.digest
                    JOIN files f ON f.id = fc.file_id
                    WHERE f.owner_user_id = ?
                )
                """,
                (owner_user_id,),
            ).fetchone()

            saved_refs = connection.execute(
                """
                SELECT COALESCE(SUM(shared_refs), 0) AS saved_refs
                FROM (
                    SELECT CASE WHEN COUNT(*) > 1 THEN COUNT(*) - 1 ELSE 0 END AS shared_refs
                    FROM file_chunks fc
                    JOIN files f ON f.id = fc.file_id
                    WHERE f.owner_user_id = ?
                    GROUP BY fc.chunk_digest
                )
                """,
                (owner_user_id,),
            ).fetchone()["saved_refs"]

            logical = file_totals["logical_bytes"]
            physical = chunk_totals["physical_bytes"]
            savings = max(logical - physical, 0)
            ratio = (logical / physical) if physical else 1.0

            return {
                "fileCount": file_totals["file_count"],
                "logicalBytes": logical,
                "physicalBytes": physical,
                "savedBytes": savings,
                "dedupRatio": round(ratio, 2),
                "uniqueChunks": chunk_totals["unique_chunks"],
                "logicalChunkReferences": file_totals["logical_chunk_refs"],
                "savedChunkReferences": saved_refs,
                "averageRedundancyLevel": round(file_totals["average_redundancy"], 2),
            }

    def _fetch_file_row(self, connection: sqlite3.Connection, owner_user_id: int, file_id: int) -> sqlite3.Row | None:
        return connection.execute(
            """
            SELECT id, owner_user_id, original_name, total_size, chunk_count, importance,
                   file_digest, redundancy_level, access_count, uploaded_at, last_accessed_at
            FROM files
            WHERE id = ? AND owner_user_id = ?
            """,
            (file_id, owner_user_id),
        ).fetchone()

    def _count_duplicate_chunks(self, connection: sqlite3.Connection, file_id: int) -> int:
        return connection.execute(
            """
            SELECT COUNT(*) AS duplicate_count
            FROM file_chunks fc
            JOIN chunks c ON c.digest = fc.chunk_digest
            WHERE fc.file_id = ? AND c.ref_count > 1
            """,
            (file_id,),
        ).fetchone()["duplicate_count"]

    def _serialize_file(self, row: sqlite3.Row, duplicate_chunks: int) -> dict:
        return {
            "id": row["id"],
            "ownerUserId": row["owner_user_id"],
            "fileDigest": row["file_digest"],
            "name": row["original_name"],
            "size": row["total_size"],
            "chunkCount": row["chunk_count"],
            "importance": row["importance"],
            "redundancyLevel": row["redundancy_level"],
            "accessCount": row["access_count"],
            "uploadedAt": row["uploaded_at"],
            "lastAccessedAt": row["last_accessed_at"],
            "duplicateChunkCount": duplicate_chunks,
        }


STORAGE = DrocsStorage(DB_PATH, CHUNK_DIR)


class DrocsHandler(BaseHTTPRequestHandler):
    server_version = "DROCS/1.0"

    def _read_static(self, relative_path: str) -> bytes:
        return (STATIC_DIR / relative_path).read_bytes()

    def _send_bytes(
        self,
        status: HTTPStatus,
        content: bytes,
        content_type: str,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        for header, value in (extra_headers or {}).items():
            self.send_header(header, value)
        self.end_headers()
        self.wfile.write(content)

    def _send_json(
        self,
        payload: dict | list,
        status: HTTPStatus = HTTPStatus.OK,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8", extra_headers)

    def _parse_cookies(self) -> SimpleCookie:
        cookie = SimpleCookie()
        raw = self.headers.get("Cookie")
        if raw:
            cookie.load(raw)
        return cookie

    def _extract_bearer_token(self) -> str | None:
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            return auth_header[7:].strip()
        return None

    def _raw_token(self) -> str | None:
        cookies = self._parse_cookies()
        token_cookie = cookies.get("drocs_token")
        return self._extract_bearer_token() or (token_cookie.value if token_cookie else None)

    def _current_user(self) -> dict | None:
        raw_token = self._raw_token()
        payload = verify_jwt_token(raw_token)
        if payload is None:
            return None
        if STORAGE.is_token_revoked(payload.get("jti")):
            return None
        try:
            user_id = int(payload["sub"])
        except (KeyError, TypeError, ValueError):
            return None
        user = STORAGE.get_user_by_id(user_id)
        if user is None:
            return None
        if user["username"] != payload.get("username"):
            return None
        return user

    def _session_cookie_header(self, token: str) -> str:
        cookie = SimpleCookie()
        cookie["drocs_token"] = token
        cookie["drocs_token"]["path"] = "/"
        cookie["drocs_token"]["httponly"] = True
        cookie["drocs_token"]["samesite"] = "Lax"
        return cookie.output(header="").strip()

    def _clear_session_cookie_header(self) -> str:
        cookie = SimpleCookie()
        cookie["drocs_token"] = ""
        cookie["drocs_token"]["path"] = "/"
        cookie["drocs_token"]["httponly"] = True
        cookie["drocs_token"]["samesite"] = "Lax"
        cookie["drocs_token"]["max-age"] = 0
        return cookie.output(header="").strip()

    def _require_user(self) -> dict | None:
        user = self._current_user()
        if user is None:
            self._send_json({"error": "Authentication required."}, HTTPStatus.UNAUTHORIZED)
        return user

    def _parse_multipart(self) -> dict:
        content_type = self.headers.get("Content-Type", "")
        content_length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(content_length)
        parser_input = (
            f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body
        )
        message = BytesParser(policy=default).parsebytes(parser_input)

        fields: dict[str, object] = {}
        for part in message.iter_parts():
            if part.get_content_disposition() != "form-data":
                continue

            name = part.get_param("name", header="content-disposition")
            filename = part.get_filename()
            payload = part.get_payload(decode=True) or b""

            if filename:
                fields[name] = {"filename": filename, "content": payload}
            else:
                charset = part.get_content_charset() or "utf-8"
                fields[name] = payload.decode(charset)

        return fields

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        static_pages = {
            "/": "index.html",
            "/auth": "auth.html",
            "/dashboard": "dashboard.html",
            "/reset-password": "reset.html",
        }

        if parsed.path in static_pages:
            self._send_bytes(
                HTTPStatus.OK,
                self._read_static(static_pages[parsed.path]),
                "text/html; charset=utf-8",
            )
            return

        if parsed.path == "/static/style.css":
            self._send_bytes(HTTPStatus.OK, self._read_static("style.css"), "text/css; charset=utf-8")
            return

        if parsed.path == "/static/app.js":
            self._send_bytes(HTTPStatus.OK, self._read_static("app.js"), "application/javascript; charset=utf-8")
            return

        if parsed.path == "/static/auth.js":
            self._send_bytes(HTTPStatus.OK, self._read_static("auth.js"), "application/javascript; charset=utf-8")
            return

        if parsed.path == "/static/landing.js":
            self._send_bytes(HTTPStatus.OK, self._read_static("landing.js"), "application/javascript; charset=utf-8")
            return

        if parsed.path == "/static/reset.js":
            self._send_bytes(HTTPStatus.OK, self._read_static("reset.js"), "application/javascript; charset=utf-8")
            return

        if parsed.path == "/static/theme.js":
            self._send_bytes(HTTPStatus.OK, self._read_static("theme.js"), "application/javascript; charset=utf-8")
            return

        if parsed.path == "/api/stats":
            user = self._require_user()
            if user is None:
                return
            self._send_json(STORAGE.stats(user["id"]))
            return

        if parsed.path == "/api/files":
            user = self._require_user()
            if user is None:
                return
            self._send_json({"files": STORAGE.list_files(user["id"])})
            return

        if parsed.path == "/api/me":
            user = self._current_user()
            if user is None:
                self._send_json({"user": None}, HTTPStatus.UNAUTHORIZED)
                return
            self._send_json({"user": user})
            return

        if parsed.path == "/api/cloud/providers":
            user = self._require_user()
            if user is None:
                return
            self._send_json(
                {
                    "providers": [
                        {
                            "id": "aws-s3",
                            "name": "AWS S3",
                            "fields": ["region", "bucket", "prefix", "accessKeyId", "secretAccessKey", "sessionToken"],
                        },
                        {
                            "id": "azure-blob",
                            "name": "Azure Blob Storage",
                            "fields": ["container", "prefix", "connectionString", "accountName", "accountKey"],
                        },
                        {
                            "id": "google-gcs",
                            "name": "Google Cloud Storage",
                            "fields": ["bucket", "prefix", "serviceAccountJson"],
                        },
                        {
                            "id": "google-drive",
                            "name": "Google Drive",
                            "fields": ["folderId", "accessToken"],
                        }
                    ]
                }
            )
            return

        if parsed.path.startswith("/api/files/"):
            user = self._require_user()
            if user is None:
                return
            try:
                file_id = int(parsed.path.rsplit("/", 1)[-1])
            except ValueError:
                self._send_json({"error": "Invalid file id."}, HTTPStatus.BAD_REQUEST)
                return

            detail = STORAGE.file_detail(user["id"], file_id)
            if detail is None:
                self._send_json({"error": "File not found."}, HTTPStatus.NOT_FOUND)
                return

            self._send_json({"file": detail})
            return

        if parsed.path == "/download":
            user = self._require_user()
            if user is None:
                return
            query = parse_qs(parsed.query)
            try:
                file_id = int(query.get("id", [""])[0])
            except ValueError:
                self._send_json({"error": "Invalid file id."}, HTTPStatus.BAD_REQUEST)
                return

            rebuilt = STORAGE.rebuild_file(user["id"], file_id)
            if rebuilt is None:
                self._send_json({"error": "File not found."}, HTTPStatus.NOT_FOUND)
                return

            filename, payload = rebuilt
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(payload)
            return

        self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed_path = urlparse(self.path).path
        if parsed_path == "/api/signup":
            self._handle_signup()
            return

        if parsed_path == "/api/login":
            self._handle_login()
            return

        if parsed_path == "/api/forgot-password":
            self._handle_forgot_password()
            return

        if parsed_path == "/api/reset-password":
            self._handle_reset_password()
            return

        if parsed_path == "/api/logout":
            self._handle_logout()
            return

        if parsed_path == "/api/cloud/s3/list":
            self._handle_s3_list()
            return

        if parsed_path == "/api/cloud/s3/import":
            self._handle_s3_import()
            return

        if parsed_path == "/api/cloud/list":
            self._handle_cloud_list()
            return

        if parsed_path == "/api/cloud/import":
            self._handle_cloud_import()
            return

        if parsed_path != "/api/upload":
            self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)
            return

        try:
            user = self._require_user()
            if user is None:
                return
            fields = self._parse_multipart()
            file_field = fields.get("file")
            importance = str(fields.get("importance", "normal")).strip().lower()

            if not isinstance(file_field, dict) or not file_field.get("filename"):
                self._send_json({"error": "A file upload is required."}, HTTPStatus.BAD_REQUEST)
                return

            filename = str(file_field["filename"])
            content = bytes(file_field["content"])
            if not content:
                self._send_json({"error": "Uploaded file is empty."}, HTTPStatus.BAD_REQUEST)
                return

            stored = STORAGE.store_file(user["id"], filename, content, importance)
            self._send_json({"message": "File stored successfully.", "file": stored}, HTTPStatus.CREATED)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.CONFLICT)
        except Exception as exc:
            self._send_json({"error": f"Upload failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/files/"):
            self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)
            return

        user = self._require_user()
        if user is None:
            return

        try:
            file_id = int(parsed.path.rsplit("/", 1)[-1])
        except ValueError:
            self._send_json({"error": "Invalid file id."}, HTTPStatus.BAD_REQUEST)
            return

        try:
            deleted = STORAGE.delete_file(user["id"], file_id)
            if deleted is None:
                self._send_json({"error": "File not found."}, HTTPStatus.NOT_FOUND)
                return

            self._send_json({"message": "File deleted successfully.", "file": deleted})
        except Exception as exc:
            self._send_json({"error": f"Delete failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _parse_json_body(self) -> dict:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            return {}
        raw = self.rfile.read(content_length)
        return json.loads(raw.decode("utf-8"))

    def _send_reset_email(self, recipient_email: str, username: str, reset_link: str) -> bool:
        if not SMTP_HOST:
            return False

        message = EmailMessage()
        message["Subject"] = "D-ROCS password reset"
        message["From"] = SMTP_FROM
        message["To"] = recipient_email
        message.set_content(
            "\n".join(
                [
                    f"Hello {username},",
                    "",
                    "We received a request to reset your D-ROCS password.",
                    f"Use this link to continue: {reset_link}",
                    "",
                    "If you did not request this, you can ignore this email.",
                ]
            )
        )

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as smtp:
            if SMTP_USE_TLS:
                smtp.starttls()
            if SMTP_USER and SMTP_PASSWORD:
                smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(message)
        return True

    def _handle_signup(self) -> None:
        try:
            payload = self._parse_json_body()
            user = STORAGE.create_user(
                str(payload.get("username", "")),
                str(payload.get("email", "")),
                str(payload.get("password", "")),
            )
            token = create_jwt_token(user["id"], user["username"])
            self._send_json(
                {"message": "Account created successfully.", "user": user, "token": token},
                HTTPStatus.CREATED,
                {"Set-Cookie": self._session_cookie_header(token)},
            )
        except ValueError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"error": f"Signup failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _handle_login(self) -> None:
        try:
            payload = self._parse_json_body()
            user = STORAGE.authenticate_user(str(payload.get("identifier", "")), str(payload.get("password", "")))
            if user is None:
                self._send_json({"error": "Invalid username or password."}, HTTPStatus.UNAUTHORIZED)
                return
            token = create_jwt_token(user["id"], user["username"])
            self._send_json(
                {"message": "Logged in successfully.", "user": user, "token": token},
                HTTPStatus.OK,
                {"Set-Cookie": self._session_cookie_header(token)},
            )
        except ValueError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"error": f"Login failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _handle_logout(self) -> None:
        payload = verify_jwt_token(self._raw_token())
        if payload and payload.get("jti") and payload.get("exp"):
            STORAGE.revoke_token(payload["jti"], int(payload["exp"]))
        self._send_json(
            {"message": "Logged out successfully."},
            HTTPStatus.OK,
            {"Set-Cookie": self._clear_session_cookie_header()},
        )

    def _handle_forgot_password(self) -> None:
        try:
            payload = self._parse_json_body()
            user, token = STORAGE.create_password_reset_token(str(payload.get("email", "")))
            if user is None or token is None:
                self._send_json(
                    {"message": "If an account exists for that email, a reset link has been generated."},
                    HTTPStatus.OK,
                )
                return

            reset_link = f"{APP_BASE_URL}/reset-password?{urlencode({'token': token})}"
            sent_email = False
            try:
                sent_email = self._send_reset_email(user["email"], user["username"], reset_link)
            except Exception:
                sent_email = False

            response = {
                "message": "If an account exists for that email, a reset link has been generated.",
                "emailSent": sent_email,
            }
            if not sent_email:
                response["resetLink"] = reset_link
            self._send_json(response, HTTPStatus.OK)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"error": f"Forgot password failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _handle_reset_password(self) -> None:
        try:
            payload = self._parse_json_body()
            user = STORAGE.reset_password(
                str(payload.get("token", "")),
                str(payload.get("password", "")),
            )
            if user is None:
                self._send_json({"error": "Reset token is invalid or expired."}, HTTPStatus.BAD_REQUEST)
                return

            self._send_json({"message": "Password reset successfully. You can now login.", "user": user}, HTTPStatus.OK)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"error": f"Reset password failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _handle_s3_list(self) -> None:
        user = self._require_user()
        if user is None:
            return

        try:
            payload = self._parse_json_body()
            config = _normalize_s3_config(payload)
            objects = _list_s3_objects(config)
            self._send_json(
                {
                    "provider": "aws-s3",
                    "bucket": config["bucket"],
                    "prefix": config["prefix"],
                    "objects": objects,
                }
            )
        except CloudImportError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"error": f"S3 listing failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _handle_s3_import(self) -> None:
        user = self._require_user()
        if user is None:
            return

        try:
            payload = self._parse_json_body()
            config = _normalize_s3_config(payload)
            object_key = str(payload.get("objectKey", "")).strip()
            importance = str(payload.get("importance", "normal")).strip().lower()
            if not object_key:
                self._send_json({"error": "S3 object key is required."}, HTTPStatus.BAD_REQUEST)
                return

            filename, content = _fetch_s3_object_bytes(config, object_key)
            if not content:
                self._send_json({"error": "Selected cloud object is empty."}, HTTPStatus.BAD_REQUEST)
                return

            stored = STORAGE.store_file(user["id"], filename, content, importance)
            self._send_json(
                {
                    "message": "Cloud file imported successfully.",
                    "file": stored,
                    "source": {
                        "provider": "aws-s3",
                        "bucket": config["bucket"],
                        "key": object_key,
                    },
                },
                HTTPStatus.CREATED,
            )
        except ValueError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.CONFLICT)
        except CloudImportError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"error": f"S3 import failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _handle_cloud_list(self) -> None:
        user = self._require_user()
        if user is None:
            return

        try:
            payload = self._parse_json_body()
            provider = str(payload.get("provider", "")).strip()
            config = _normalize_cloud_config(provider, payload)
            objects = _list_cloud_objects(provider, config)
            self._send_json(
                {
                    "provider": provider,
                    "objects": objects,
                }
            )
        except CloudImportError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"error": f"Cloud listing failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _handle_cloud_import(self) -> None:
        user = self._require_user()
        if user is None:
            return

        try:
            payload = self._parse_json_body()
            provider = str(payload.get("provider", "")).strip()
            config = _normalize_cloud_config(provider, payload)
            items = payload.get("items")
            importance = str(payload.get("importance", "normal")).strip().lower()
            if not isinstance(items, list) or not items:
                self._send_json({"error": "At least one cloud object must be selected."}, HTTPStatus.BAD_REQUEST)
                return

            imported = []
            errors = []
            for item in items:
                object_key = str(item.get("key", "")).strip()
                object_name = str(item.get("displayName") or item.get("name") or "").strip() or None
                if not object_key:
                    errors.append({"key": "", "error": "Missing object key."})
                    continue
                try:
                    filename, content = _fetch_cloud_object(provider, config, object_key, object_name)
                    if not content:
                        raise CloudImportError("Selected cloud object is empty.")
                    stored = STORAGE.store_file(
                        user["id"],
                        filename,
                        content,
                        importance,
                        source_info={
                            "provider": provider,
                            "container": item.get("bucket") or payload.get("bucket") or payload.get("container") or payload.get("folderId"),
                            "key": object_key,
                            "name": object_name or filename,
                            "displayName": object_name or filename,
                        },
                    )
                    imported.append(stored)
                except (CloudImportError, ValueError) as exc:
                    errors.append({"key": object_key, "error": str(exc)})

            status = HTTPStatus.CREATED if imported else HTTPStatus.BAD_REQUEST
            self._send_json(
                {
                    "message": f"Imported {len(imported)} file(s) from cloud storage.",
                    "provider": provider,
                    "imported": imported,
                    "errors": errors,
                },
                status,
            )
        except CloudImportError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"error": f"Cloud import failed: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), DrocsHandler)
    print(f"D-ROCS running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
