"""Authentication, role-based access control, and upload security helpers."""

from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db

ph = PasswordHasher()
bearer_scheme = HTTPBearer(auto_error=False)

ALLOWED_UPLOAD_CATEGORIES: dict[str, set[str]] = {
    "resume": {".pdf", ".docx"},
    "document": {".pdf", ".docx", ".md", ".txt"},
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "audio": {".wav", ".webm", ".mp3", ".m4a", ".ogg"},
}

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return ph.verify(hashed_password, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def create_access_token(user_id: int, email: str, role: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    from app.models.entities import User

    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )
    payload = decode_access_token(credentials.credentials)
    user_id = int(payload.get("sub", 0))
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or deactivated.",
        )
    return user


def require_roles(*allowed_roles: str):
    allowed = set(allowed_roles)

    def _dependency(current_user=Depends(get_current_user)):
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not authorized for this operation.",
            )
        return current_user

    return _dependency


def assert_student_access(actor, target_user_id: int) -> None:
    """Students may only access their own records; mentors and admins may review."""
    if actor.role in ("mentor", "admin"):
        return
    if actor.id != target_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: you do not have permission to access another candidate's records.",
        )


def _check_magic_bytes(ext: str, content: bytes) -> bool:
    if len(content) == 0:
        return False
    if ext == ".pdf":
        return content.lstrip()[:5] == b"%PDF-"
    if ext == ".docx":
        return content[:4] == b"PK\x03\x04"
    if ext == ".png":
        return content[:8] == b"\x89PNG\r\n\x1a\n"
    if ext in (".jpg", ".jpeg"):
        return content[:3] == b"\xff\xd8\xff"
    if ext == ".webp":
        return content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    if ext == ".wav":
        return content[:4] == b"RIFF" and content[8:12] == b"WAVE"
    if ext == ".webm":
        return content[:4] == b"\x1a\x45\xdf\xa3"
    if ext == ".ogg":
        return content[:4] == b"OggS"
    if ext == ".mp3":
        return content[:3] == b"ID3" or (len(content) >= 2 and content[0] == 0xFF and (content[1] & 0xE0) == 0xE0)
    if ext == ".m4a":
        return b"ftyp" in content[:16]
    if ext in (".md", ".txt"):
        if b"\x00" in content[:2048]:
            return False
        try:
            content[:4096].decode("utf-8")
            return True
        except UnicodeDecodeError:
            try:
                content[:4096].decode("latin-1")
                return True
            except UnicodeDecodeError:
                return False
    return False


async def validate_and_save_upload(
    file: UploadFile,
    *,
    owner_id: int,
    allowed_exts: Iterable[str],
) -> dict:
    """Validate extension, size, magic bytes, and persist safely inside user-scoped directory."""
    settings = get_settings()
    allowed = {e.lower() for e in allowed_exts}

    raw_name = Path(file.filename or "upload.bin").name
    if ".." in raw_name or "/" in raw_name or "\\" in raw_name:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    ext = Path(raw_name).suffix.lower()
    if ext not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(allowed))}",
        )

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    if not _check_magic_bytes(ext, content):
        raise HTTPException(
            status_code=400,
            detail=f"File contents do not match declared '{ext}' format signature.",
        )

    safe_stem = SAFE_FILENAME_RE.sub("_", Path(raw_name).stem)[:60] or "file"
    stored_name = f"{uuid.uuid4().hex}_{safe_stem}{ext}"
    user_dir = (settings.upload_path / f"user_{owner_id}").resolve()
    user_dir.mkdir(parents=True, exist_ok=True)
    target_path = (user_dir / stored_name).resolve()

    # Path traversal defense-in-depth
    if user_dir not in target_path.parents:
        raise HTTPException(status_code=400, detail="Unsafe upload destination.")

    target_path.write_bytes(content)
    sha256 = hashlib.sha256(content).hexdigest()
    rel_path = f"user_{owner_id}/{stored_name}"

    from app.services.supabase_storage import (
        SupabaseStorageError,
        is_supabase_storage_configured,
        upload_bytes_to_supabase,
    )

    if is_supabase_storage_configured():
        try:
            upload_bytes_to_supabase(
                rel_path,
                content,
                file.content_type or "application/octet-stream",
            )
        except SupabaseStorageError as exc:
            raise HTTPException(status_code=502, detail=f"Storage upload failed: {exc}") from exc

    return {
        "original_filename": raw_name,
        "stored_rel_path": rel_path,
        "abs_path": str(target_path),
        "extension": ext,
        "mime_type": file.content_type or "application/octet-stream",
        "size_bytes": len(content),
        "sha256": sha256,
    }
