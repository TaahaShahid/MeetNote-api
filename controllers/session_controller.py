import logging
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, BackgroundTasks
from services.ingestion_service import ingestion_service
from services.ingestion_service import ingestion_service
from services.workflow_service import workflow_service
from utils.auth import verify_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["Session"])

@router.websocket("/session/{session_id}")
async def session_websocket(websocket: WebSocket, session_id: str, token: str = None):
    await websocket.accept()
    user_email = None
    
    # Authenticate
    if not token:
        logger.warning(f"Connection attempt without token for session {session_id}")
        await websocket.close(code=1008, reason="Missing authentication token")
        return

    decoded_token = verify_token(token)
    if not decoded_token:
        logger.warning(f"Invalid token for session {session_id}")
        await websocket.close(code=1008, reason="Invalid authentication token")
        return
        
    user_id = decoded_token.get('uid')
    user_email = decoded_token.get('email')
    logger.info(f"WebSocket connected: {session_id} (User: {user_id}, Email: {user_email})")
    
    await ingestion_service.initialize_session(session_id, user_id)
    
    try:
        while True:
            # Receive binary chunk
            data = await websocket.receive_bytes()
            if data:
                # Append to file
                await ingestion_service.append_chunk(session_id, data, user_id)
                
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
        
        # Trigger processing pipeline
        # Using a background task mechanism. 
        # Since this is an async function inside WebSocket, we can't easily inject BackgroundTasks 
        # from the decorator unless we used a dependency. 
        # But we are in a 'while True' loop. When it breaks, we trigger.
        
        # IMPORTANT: We should not await the pipeline here, or it blocks the thread/socket cleanup?
        # Actually in FastAPI, we can spawn a task using asyncio.create_task 
        # to ensure it runs after socket close.
        
        file_path = ingestion_service.get_session_file_path(session_id, user_id)
        logger.info(f"Triggering pipeline for {session_id}")
        
        # We fire and forget the pipeline
        # We fire and forget the pipeline
        asyncio.create_task(workflow_service.run_pipeline(session_id, file_path, user_email=user_email, user_id=user_id))
        
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await websocket.close()
