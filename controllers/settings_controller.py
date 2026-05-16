import logging
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional

from services.firestore_service import firestore_service
from utils.auth import verify_token
# We need a dependency to get the user_id from the token
from fastapi import Header

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/settings", tags=["Settings"])

class SettingsUpdate(BaseModel):
    language: Optional[str] = None
    email_notifications: Optional[bool] = None
    notification_email: Optional[str] = None

async def get_current_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing authentication token")
    
    try:
        token = authorization.split(" ")[1]
        decoded_token = verify_token(token)
        if not decoded_token:
            raise HTTPException(status_code=401, detail="Invalid authentication token")
        return decoded_token
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid authentication token format")

@router.get("/")
async def get_settings(user: dict = Depends(get_current_user)):
    user_id = user.get('uid')
    return firestore_service.get_settings(user_id)

@router.post("/")
async def update_settings(settings: SettingsUpdate, user: dict = Depends(get_current_user)):
    user_id = user.get('uid')
    # Filter out None values to allow partial updates
    update_data = {k: v for k, v in settings.dict().items() if v is not None}
    
    if not update_data:
        return firestore_service.get_settings(user_id)
        
    try:
        new_settings = firestore_service.update_settings(user_id, update_data)
        return new_settings
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
