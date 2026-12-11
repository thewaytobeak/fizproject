"""Files: attachment upload / authorized download (paths never exposed directly)."""
import mimetypes
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.messages import NO_ACCESS, NOT_FOUND
from app.models import LabReport, ReportAttachment, User
from app.services import storage

router = APIRouter()


@router.post("/reports/{report_id}/attachments", status_code=201)
def upload_attachment(
    report_id: int,
    field_key: str = Form(...),
    file: UploadFile = File(...),
    user: User = CurrentUser,
    db: Session = Depends(get_db),
):
    """Upload graph screenshot for a report field (student owns the report)."""
    report = db.get(LabReport, report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    if report.student_id != user.id or user.role != "student":
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
    mime = file.content_type or mimetypes.guess_type(file.filename or "")[0] or "application/octet-stream"
    data = file.file.read()
    try:
        path = storage.save_bytes(report_id, field_key, file.filename or "image.png", mime, data)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    att = ReportAttachment(
        report_id=report_id,
        field_key=field_key,
        filename=file.filename or "image.png",
        mime=mime,
        size=len(data),
        storage_path=path,
    )
    db.add(att)
    db.commit()
    return {"id": att.id, "url": f"/files/attachments/{att.id}"}


@router.get("/attachments/{attachment_id}")
def download_attachment(
    attachment_id: int,
    user: User = CurrentUser,
    db: Session = Depends(get_db),
):
    """Authorized image serving (report owner, its teacher, admin/moderator)."""
    att = db.get(ReportAttachment, attachment_id)
    if att is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    report = db.get(LabReport, att.report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    if user.role == "student" and report.student_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
    if user.role == "teacher" and report.teacher_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_ACCESS)
    path = Path(att.storage_path)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return FileResponse(path, media_type=att.mime, filename=att.filename)
