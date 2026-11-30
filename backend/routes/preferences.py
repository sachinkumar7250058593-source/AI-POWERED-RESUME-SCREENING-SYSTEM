from fastapi import APIRouter, Depends

from auth import get_current_user
from database import get_preferences, save_preferences
from schemas import PreferencesPayload, PreferencesResult

router = APIRouter(prefix="/api/preferences", tags=["preferences"])


@router.get("", response_model=PreferencesResult)
def read_preferences(user: dict = Depends(get_current_user)):
    return get_preferences(user["id"])


@router.put("", response_model=PreferencesResult)
def update_preferences(preferences: PreferencesPayload, user: dict = Depends(get_current_user)):
    return save_preferences(user["id"], preferences.default_job_title)
