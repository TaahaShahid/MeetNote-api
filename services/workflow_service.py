import logging
import os
import json
import librosa
from config.settings import settings
from services.ingestion_service import ingestion_service
from services.diarization_service import diarization_service
from services.asr_service import asr_service
from services.nlp_service import nlp_service
from services.email_service import email_service
from services.firestore_service import firestore_service

logger = logging.getLogger(__name__)

class WorkflowService:
    """
    Orchestrates the Audio Processing Pipeline (The 'Relay Race').
    Ensures sequential execution and memory cleanup.
    """
    
    async def run_pipeline(self, session_id: str, file_path: str, user_email: str = None, user_id: str = None):
        logger.info(f"Starting pipeline for Session: {session_id}")
        
        result = {
            "session_id": session_id,
            "transcript": "",
            "analysis": {}
        }
        
        try:
            # 0. Convert to WAV 16kHz
            logger.info(f"--- Phase 0: Audio Conversion ---")
            converted_path = ingestion_service.convert_to_wav(session_id, input_path=file_path)
            
            # 0.5 Deduct Minutes
            try:
                duration_sec = librosa.get_duration(path=converted_path)
                minutes_used = max(1, int(duration_sec // 60))
                if user_id:
                    logger.info(f"Audio duration is {duration_sec:.2f}s, deducting {minutes_used} minutes from user {user_id}")
                    firestore_service.deduct_user_minutes(user_id, minutes_used)
            except Exception as e:
                logger.error(f"Error calculating duration or deducting minutes: {e}")
            
            # Determine session directory from input file
            session_dir = os.path.dirname(file_path)
            
            # 1. Diarization
            logger.info("--- Phase 1: Diarization ---")
            segments = diarization_service.diarize(converted_path)
            diarization_service.unload_model()
            
            # 2. Transcription
            logger.info("--- Phase 2: Transcription ---")
            transcript = asr_service.transcribe_segments(converted_path, segments)
            result["transcript"] = transcript
            asr_service.unload_model()
            
            # Save intermediate transcript
            transcript_path = os.path.join(session_dir, "transcript.txt")
            with open(transcript_path, "w", encoding="utf-8") as f:
                f.write(transcript)
            
            # 3.5 Fetch User Settings
            user_settings = {}
            if user_id:
                user_settings = firestore_service.get_settings(user_id)
            
            language = user_settings.get("language", "English")
            email_notifications = user_settings.get("email_notifications", True)
            notification_email = user_settings.get("notification_email") or user_email

            # 3. Analysis (LLM)
            logger.info(f"--- Phase 3: Analysis ({language}) ---")
            analysis = nlp_service.analyze_transcript(transcript, language=language)
            result["analysis"] = analysis
            nlp_service.unload_model()
            
            # Save final result
            result_path = os.path.join(session_dir, "result.json")
            with open(result_path, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2)
                
            logger.info(f"Pipeline finished successfully for {session_id}")
            
            # Send email notification
            if email_notifications and notification_email:
                logger.info(f"Sending completion email to {notification_email}")
                email_service.send_completion_email(notification_email, session_id, analysis, transcript=transcript)
            
            # Store in Firestore
            if user_id:
                logger.info(f"Storing meeting {session_id} in Firestore for user {user_id}")
                firestore_service.store_meeting(user_id, session_id, transcript, analysis)
            
            return result
            
        except Exception as e:
            logger.error(f"Pipeline failed for {session_id}: {e}")
            # Ensure cleanup even on failure
            diarization_service.unload_model()
            asr_service.unload_model()
            nlp_service.unload_model()
            raise

workflow_service = WorkflowService()
