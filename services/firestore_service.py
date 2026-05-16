import logging
import firebase_admin
from firebase_admin import firestore
from typing import Dict, Any

from config.settings import settings

logger = logging.getLogger(__name__)

class FirestoreService:
    """
    Handles interactions with Google Cloud Firestore.
    Stores meeting transcripts, summaries, and analysis results.
    """
    
    def __init__(self):
        self._db = None

    @property
    def db(self):
        if self._db is None:
            try:
                self._db = firestore.client()
            except Exception as e:
                logger.error(f"Failed to initialize Firestore client: {e}")
                self._db = None
        return self._db

    def store_meeting(self, user_id: str, session_id: str, transcript: str, analysis: Dict[str, Any]):
        """
        Stores the meeting data in Firestore under:
        users/{user_id}/meetings/{session_id}
        """
        if not self.db:
            logger.warning("Firestore client not available. Skipping storage.")
            return

        if not user_id:
            logger.warning("No user_id provided. Cannot store meeting in user-scoped collection.")
            return

        try:
            # Prepare data
            doc_ref = self.db.collection("users").document(user_id).collection("meetings").document(session_id)
            
            # Extract useful fields from analysis for easier querying/display
            summary = analysis.get("summary", "")
            title = analysis.get("title", f"Meeting {session_id}")
            
            data = {
                "transcript": transcript,
                "analysis": analysis,
                "summary": summary,
                "title": title,
                "created_at": firestore.SERVER_TIMESTAMP,
                "session_id": session_id,
                "status": "completed"
            }
            
            doc_ref.set(data)
            logger.info(f"Meeting {session_id} stored/updated in Firestore for user {user_id}")
            
        except Exception as e:
            logger.error(f"Failed to store meeting {session_id} in Firestore: {e}")

    def deduct_user_minutes(self, user_id: str, minutes_used: int):
        """
        Deducts the specified minutes from the user's minutes_balance.
        """
        if not self.db:
            logger.warning("Firestore client not available. Skipping minutes deduction.")
            return

        if not user_id:
            logger.warning("No user_id provided. Cannot deduct minutes.")
            return
            
        if minutes_used <= 0:
            return

        try:
            doc_ref = self.db.collection("users").document(user_id)
            doc_ref.update({
                "minutes_balance": firestore.Increment(-minutes_used)
            })
            logger.info(f"Deducted {minutes_used} minutes for user {user_id}")
        except Exception as e:
            logger.error(f"Failed to deduct minutes for user {user_id}: {e}")

    def get_settings(self, user_id: str) -> Dict[str, Any]:
        """
        Retrieves user settings. Returns defaults if not found.
        """
        defaults = {
            "language": "English",
            "email_notifications": True,
            "notification_email": ""
        }
        
        if not self.db or not user_id:
            return defaults
            
        try:
            doc_ref = self.db.collection("users").document(user_id).collection("settings").document("preferences")
            doc = doc_ref.get()
            if doc.exists:
                # Merge with defaults to ensure all keys exist
                data = doc.to_dict()
                return {**defaults, **data}
            return defaults
        except Exception as e:
            logger.error(f"Failed to retrieve settings for {user_id}: {e}")
            return defaults

    def update_settings(self, user_id: str, settings_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Updates user settings.
        """
        if not self.db or not user_id:
            raise Exception("Database unavailable or User ID missing")
            
        try:
            doc_ref = self.db.collection("users").document(user_id).collection("settings").document("preferences")
            doc_ref.set(settings_data, merge=True)
            return self.get_settings(user_id)
        except Exception as e:
            logger.error(f"Failed to update settings for {user_id}: {e}")
            raise

firestore_service = FirestoreService()
