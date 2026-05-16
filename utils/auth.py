import logging
import firebase_admin
from firebase_admin import credentials, auth
from config.settings import settings

logger = logging.getLogger(__name__)

# Firebase Admin is initialized in utils/firebase_init.py imported by main.py

def verify_token(token: str) -> dict:
    """
    Verifies a Firebase ID token.
    Returns the decoded token dict if valid, or None if invalid.
    """
    try:
        decoded_token = auth.verify_id_token(token)
        return decoded_token
    except Exception as e:
        logger.error(f"Token verification failed: {e}")
        return None
