from fastapi import APIRouter, Depends, HTTPException, Response

from auth import get_current_user
from database import delete_analysis, list_analyses
from schemas import AnalysisSummary

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("", response_model=list[AnalysisSummary])
def read_history(user: dict = Depends(get_current_user)):
    return list_analyses(user["id"])


@router.delete("/{analysis_id}", status_code=204)
def remove_analysis(analysis_id: str, user: dict = Depends(get_current_user)):
    if not delete_analysis(analysis_id, user["id"]):
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return Response(status_code=204)
