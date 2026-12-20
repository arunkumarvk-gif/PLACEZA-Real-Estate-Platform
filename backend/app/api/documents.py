"""Secure document upload and Document Processing Agent routes."""

import json
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.document_processing_agent import extract_text_from_file, summarize_document
from app.core.config import settings
from app.db.database import get_db
from app.db.models import Document, Property, User
from app.schemas.operations import DocumentOut
from app.services.audit import record_ai_activity, record_audit_log
from app.services.auth_deps import can_manage_property, get_current_user

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".pdf"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


def _to_doc_out(doc: Document) -> DocumentOut:
    try:
        flags = json.loads(doc.flags_json)
    except json.JSONDecodeError:
        flags = []
    return DocumentOut(
        id=doc.id,
        owner_id=doc.owner_id,
        property_id=doc.property_id,
        original_filename=doc.original_filename,
        content_type=doc.content_type,
        file_size_bytes=doc.file_size_bytes,
        extracted_text_preview=doc.extracted_text[:600],
        ai_summary=doc.ai_summary,
        flags=flags if isinstance(flags, list) else [],
        disclaimer=doc.disclaimer,
        created_at=doc.created_at,
    )


@router.get("", response_model=list[DocumentOut])
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    stmt = select(Document).order_by(Document.created_at.desc())
    if current_user.role != "admin":
        stmt = stmt.where(Document.owner_id == current_user.id)
    docs = db.scalars(stmt).all()
    return [_to_doc_out(d) for d in docs]


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    property_id: int | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Store uploaded file safely outside frontend public dirs and extract/summarize text."""
    original_name = Path(file.filename or "uploaded.txt").name
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    if property_id is not None:
        prop = db.get(Property, property_id)
        if prop is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked property not found.")
        if not can_manage_property(current_user, prop):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to attach documents to this property.",
            )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="File exceeds 5 MB limit.",
        )

    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest_path = (settings.upload_dir / stored_name).resolve()
    dest_path.write_bytes(raw_bytes)

    extracted_text, extract_flags = extract_text_from_file(dest_path, ext)
    summary_result = summarize_document(extracted_text, original_name, extract_flags)

    doc = Document(
        owner_id=current_user.id,
        property_id=property_id,
        original_filename=original_name,
        stored_filename=stored_name,
        file_path=str(dest_path),
        content_type=file.content_type or "application/octet-stream",
        file_size_bytes=len(raw_bytes),
        extracted_text=extracted_text,
        ai_summary=summary_result["summary"],
        flags_json=json.dumps(summary_result["flags"]),
        disclaimer=summary_result["disclaimer"],
    )
    db.add(doc)
    db.flush()

    record_ai_activity(
        db,
        user_id=current_user.id,
        agent_name="Document Processing Agent",
        task_type="summarize_document",
        provider=summary_result["provider"],
        model_name=summary_result.get("model_name"),
        status="success" if summary_result["provider"] == "gemini" else "fallback",
        input_summary=f"file={original_name}, bytes={len(raw_bytes)}",
        output_summary=summary_result["summary"][:300],
        error_message=summary_result.get("error_message"),
        latency_ms=summary_result.get("latency_ms"),
    )
    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="document_uploaded",
        resource_type="document",
        resource_id=doc.id,
        details={"original_filename": original_name, "property_id": property_id},
    )
    db.commit()
    db.refresh(doc)
    return _to_doc_out(doc)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentOut:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if current_user.role != "admin" and doc.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return _to_doc_out(doc)
