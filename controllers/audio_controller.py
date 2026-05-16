import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from config.settings import settings
from models.schemas import (
    AudioProcessResponse,
    HealthResponse,
    TranscribeResponse,
)
from services.asr_service import asr_service
from services.audio_service import audio_processing_service
from services.nlp_service import nlp_service
from services.mongodb_service import mongodb_service

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/", tags=["Info"])
async def root():
    
    return {
        "message": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": settings.APP_DESCRIPTION,
        "endpoints": {
            "health": "/health",
            "transcribe": "/transcribe",
            "process": "/process",
        },
    }

@router.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    
    return HealthResponse(
        status="healthy",
        models_loaded={
            "whisper_asr": asr_service.is_loaded(),
            "t5_nlp": nlp_service.is_loaded(),
        }
    )

@router.post("/transcribe", response_model=TranscribeResponse, tags=["Audio"])
async def transcribe_audio(
    file: UploadFile = File(..., description="Audio file to transcribe"),
    language: str | None = Form(None, description="Force ASR language (e.g., 'ar', 'en', 'fr')"),
):
    
    if not asr_service.is_loaded():
        raise HTTPException(status_code=503, detail="ASR model not loaded")
    

    audio_bytes = await file.read()
    if len(audio_bytes) > settings.get_max_audio_size_bytes():
        raise HTTPException(
            status_code=413, 
            detail=f"File too large. Maximum size: {settings.MAX_AUDIO_SIZE_MB}MB"
        )
    
    try:
        result = await audio_processing_service.transcribe_audio(
            audio_bytes=audio_bytes,
            filename=file.filename,
            language=language,
        )
        
        return TranscribeResponse(
            filename=file.filename,
            transcript=result["transcript"],
            detected_language=result.get("detected_language"),
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Transcription endpoint error: {e}")
        raise HTTPException(status_code=500, detail=f"Transcription error: {str(e)}")

@router.post(
    "/process",
    response_model=AudioProcessResponse,
    tags=["Audio"],
    summary="Process audio file - transcribe, summarize, extract keywords and action items"
)
async def process_audio(
    file: UploadFile = File(..., description="Audio file to process"),
    language: str | None = Form(None, description="Force ASR language (e.g., 'ar', 'en', 'fr')"),
    max_summary_length: int = Form(
        settings.DEFAULT_MAX_SUMMARY_LENGTH, 
        ge=30, 
        le=500,
        description="Maximum summary length"
    ),
    min_summary_length: int = Form(
        settings.DEFAULT_MIN_SUMMARY_LENGTH,
        ge=10,
        le=200,
        description="Minimum summary length"
    ),
    num_keywords: int = Form(
        settings.DEFAULT_NUM_KEYWORDS,
        ge=1,
        le=50,
        description="Number of keywords to extract"
    ),
    summary_temperature: float = Form(
        settings.DEFAULT_TEMPERATURE,
        ge=0.1,
        le=1.0,
        description="Temperature for summary generation"
    ),
    include_metadata: bool = Form(True, description="Include processing metadata in response"),
):
    
    if not asr_service.is_loaded():
        raise HTTPException(status_code=503, detail="ASR model not loaded")
    
    if not nlp_service.is_loaded():
        raise HTTPException(status_code=503, detail="NLP model not loaded")
    

    audio_bytes = await file.read()
    if len(audio_bytes) > settings.get_max_audio_size_bytes():
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size: {settings.MAX_AUDIO_SIZE_MB}MB"
        )
    
    try:
        result = await audio_processing_service.process_audio(
            audio_bytes=audio_bytes,
            filename=file.filename,
            language=language,
            max_summary_length=max_summary_length,
            min_summary_length=min_summary_length,
            num_keywords=num_keywords,
            summary_temperature=summary_temperature,
            include_metadata=include_metadata,
        )
        
        # Save to MongoDB
        try:
            doc_id = await mongodb_service.save_processing_result(
                result=result,
                filename=file.filename,
                language=language
            )
            if doc_id:
                logger.info(f"Saved result to MongoDB with ID: {doc_id}")
        except Exception as db_error:
            logger.error(f"Failed to save to MongoDB: {db_error}")
            # Continue even if database save fails
        
        return AudioProcessResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Processing endpoint error: {e}")
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
