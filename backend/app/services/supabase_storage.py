"""Supabase Storage client for private bucket uploads and signed download URLs."""

from __future__ import annotations

import httpx

from app.core.config import get_settings


class SupabaseStorageError(RuntimeError):
    """Raised when Supabase Storage operations fail."""


def is_supabase_storage_configured() -> bool:
    s = get_settings()
    return bool(s.SUPABASE_URL.strip() and s.SUPABASE_SERVICE_ROLE_KEY.strip())


def upload_bytes(object_path: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    """Upload bytes to a private Supabase Storage bucket using the service-role key."""
    s = get_settings()
    if not is_supabase_storage_configured():
        raise SupabaseStorageError("Supabase Storage is not configured.")

    base = s.SUPABASE_URL.rstrip("/")
    url = f"{base}/storage/v1/object/{s.SUPABASE_STORAGE_BUCKET}/{object_path.lstrip('/')}"
    headers = {
        "Authorization": f"Bearer {s.SUPABASE_SERVICE_ROLE_KEY}",
        "apikey": s.SUPABASE_SERVICE_ROLE_KEY,
        "Content-Type": content_type,
        "x-upsert": "true",
    }
    resp = httpx.post(url, content=data, headers=headers, timeout=30.0)
    if resp.status_code not in (200, 201):
        raise SupabaseStorageError(f"Supabase upload failed HTTP {resp.status_code}: {resp.text[:200]}")
    return object_path


def create_signed_url(object_path: str, expires_in: int = 300) -> str:
    """Generate a short-lived signed download URL for an authorized student."""
    s = get_settings()
    if not is_supabase_storage_configured():
        raise SupabaseStorageError("Supabase Storage is not configured.")

    base = s.SUPABASE_URL.rstrip("/")
    url = f"{base}/storage/v1/object/sign/{s.SUPABASE_STORAGE_BUCKET}/{object_path.lstrip('/')}"
    headers = {
        "Authorization": f"Bearer {s.SUPABASE_SERVICE_ROLE_KEY}",
        "apikey": s.SUPABASE_SERVICE_ROLE_KEY,
        "Content-Type": "application/json",
    }
    resp = httpx.post(url, json={"expiresIn": expires_in}, headers=headers, timeout=15.0)
    if resp.status_code != 200:
        raise SupabaseStorageError(f"Supabase sign failed HTTP {resp.status_code}: {resp.text[:200]}")
    signed_path = resp.json().get("signedURL", "")
    return f"{base}/storage/v1{signed_path}" if signed_path.startswith("/") else signed_path
