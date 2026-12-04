"""
CurricuLens FastAPI Authentication & Data Access Guard Dependencies
Centralizes Bearer token authentication, identifier validation, and
resource ownership verification across all operational endpoints.
"""

from typing import Dict, Any, Optional
from fastapi import Header, HTTPException, status

from app.services.auth_service import get_user_from_token, AuthError
from app.services.document_store import get_document
from app.services.storage_utils import is_valid_identifier


def extract_strict_bearer_token(authorization: Optional[str]) -> Optional[str]:
    """Extracts token strictly from an `Authorization: Bearer <token>` header."""
    if not authorization or not isinstance(authorization, str):
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    token = parts[1].strip()
    return token or None


def require_authenticated_user(
    authorization: Optional[str] = Header(None),
) -> Dict[str, Any]:
    """FastAPI dependency enforcing valid Bearer token authentication (HTTP 401 on failure)."""
    token = extract_strict_bearer_token(authorization)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return get_user_from_token(token)
    except AuthError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )


def assert_safe_identifier(value: str, label: str = "identifier") -> str:
    """Rejects path traversal or malformed identifiers with HTTP 400."""
    if not is_valid_identifier(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label} format.",
        )
    return value


def normalize_user_context(current_user: Any) -> Optional[Dict[str, Any]]:
    """Returns authenticated user dict from FastAPI DI, or None when route helper is called directly in Python."""
    return current_user if isinstance(current_user, dict) else None


def is_accessible_by_user(record: Optional[Dict[str, Any]], user_id: Optional[str]) -> bool:
    """Returns True if record has no explicit owner (shared fixture) or belongs to user_id."""
    if not isinstance(record, dict):
        return False
    owner = record.get("owner_user_id")
    if owner is None:
        return True
    if not user_id:
        return False
    return owner == user_id


def assert_record_access(
    record: Optional[Dict[str, Any]],
    current_user: Any,
    not_found_detail: str = "Requested resource not found.",
) -> Dict[str, Any]:
    """Ensures record exists and belongs to current_user (404 if missing, 403 if owned by another user)."""
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=not_found_detail,
        )
    user_ctx = normalize_user_context(current_user)
    owner = record.get("owner_user_id")
    if owner is not None:
        if not user_ctx or owner != user_ctx.get("user_id"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
    return record


def assert_doc_access(
    doc_id: str,
    current_user: Any,
    require_structured: bool = False,
) -> Dict[str, Any]:
    """Validates doc_id format, existence, ownership, and optional structured state."""
    assert_safe_identifier(doc_id, label="document ID")
    doc = get_document(doc_id)
    doc = assert_record_access(
        doc,
        current_user,
        not_found_detail=f"Document '{doc_id}' not found in active session store.",
    )
    if require_structured and not doc.get("structured_data"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document '{doc_id}' has not been parsed into structured academic data.",
        )
    return doc


def assert_pair_record_access(
    record: Optional[Dict[str, Any]],
    current_user: Any,
    base_doc_id: Optional[str],
    target_doc_id: Optional[str],
    not_found_detail: str = "Requested comparison record not found.",
) -> Dict[str, Any]:
    """Ensures a pair comparison record and its underlying documents are accessible by current_user."""
    assert_record_access(record, current_user, not_found_detail=not_found_detail)
    for did in (base_doc_id, target_doc_id):
        if did:
            linked = get_document(did)
            if linked:
                assert_record_access(linked, current_user, not_found_detail=not_found_detail)
    return record


def resolve_derived_owner(current_user: Any, *docs: Optional[Dict[str, Any]]) -> Optional[str]:
    """Returns current user's ID when derived from any user-owned document, isolating derived artifacts."""
    user_ctx = normalize_user_context(current_user)
    if not user_ctx:
        return None
    for d in docs:
        if isinstance(d, dict) and d.get("owner_user_id") is not None:
            return user_ctx.get("user_id")
    return None
