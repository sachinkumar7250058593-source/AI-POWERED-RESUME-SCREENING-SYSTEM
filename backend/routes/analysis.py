from datetime import datetime, timezone
import logging
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from database import get_analysis, save_analysis
from auth import get_current_user
from schemas import AnalysisResult
from services.analysis_service import analyze_resume
from services.report_generator import create_report
from services.resume_parser import MAX_FILE_SIZE, ResumeParseError, extract_resume_document

router = APIRouter(prefix="/api/analyses", tags=["analysis"])
logger = logging.getLogger(__name__)


@router.post("", response_model=AnalysisResult, status_code=201)
async def create_analysis(
    user: dict = Depends(get_current_user),
    resume: UploadFile = File(...),
    job_description: str = Form(..., min_length=50, max_length=30_000),
    job_title: str = Form(default="", max_length=120),
    matching_mode: Literal["tfidf", "semantic", "hybrid"] = Form(default="tfidf"),
):
    content = await resume.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="Resume files must be 5 MB or smaller.")
    try:
        extraction = extract_resume_document(resume.filename or "", content)
    except ResumeParseError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    if not job_description.strip():
        raise HTTPException(status_code=400, detail="Add a job description before analysis.")

    analysis_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    try:
        result = analyze_resume(
            extraction.text,
            job_description,
            job_title,
            matching_mode=matching_mode,
            extraction_method=extraction.method,
            ocr_pages=extraction.ocr_pages,
        )
    except ValueError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
    if result["similarity_scores"]["fallback_reason"]:
        logger.info(
            "Analysis %s used TF-IDF fallback for requested %s matching",
            analysis_id,
            matching_mode,
        )
    result.update({"id": analysis_id, "created_at": created_at})
    try:
        save_analysis(analysis_id, user["id"], result["candidate"]["name"], result["job"]["title"], result["match_score"], created_at, result)
    except Exception:
        logger.exception("Could not save analysis %s", analysis_id)
        raise HTTPException(status_code=500, detail="Analysis completed but could not be saved to local history.")
    return result


@router.get("/{analysis_id}", response_model=AnalysisResult)
def read_analysis(analysis_id: str, user: dict = Depends(get_current_user)):
    result = get_analysis(analysis_id, user["id"])
    if not result:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return result


@router.get("/{analysis_id}/report")
def download_report(analysis_id: str, user: dict = Depends(get_current_user)):
    result = get_analysis(analysis_id, user["id"])
    if not result:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return Response(
        content=create_report(result),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="resumeai-report-{analysis_id[:8]}.pdf"'},
    )
