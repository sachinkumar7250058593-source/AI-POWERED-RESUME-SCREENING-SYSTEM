from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from auth import get_current_user
from services.resume_parser import MAX_FILE_SIZE, ResumeParseError, extract_resume_document
from services.skill_extractor import extract_skills

router = APIRouter(prefix="/api/resumes", tags=["resumes"])


@router.post("/parse")
async def parse_resume(resume: UploadFile = File(...), user: dict = Depends(get_current_user)):
    content = await resume.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="Resume files must be 5 MB or smaller.")
    try:
        extraction = extract_resume_document(resume.filename or "", content)
    except ResumeParseError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {
        "characters_extracted": len(extraction.text),
        "skills_detected": extract_skills(extraction.text),
        "extraction_method": extraction.method,
        "ocr_pages": extraction.ocr_pages,
    }
