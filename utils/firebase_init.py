import logging
import firebase_admin
from firebase_admin import credentials
from config.settings import settings

logger = logging.getLogger(__name__)

# Initialize Firebase Admin if not already initialized
if not firebase_admin._apps:
    try:
        if settings.FIREBASE_CREDENTIALS_PATH:
            cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)
            firebase_admin.initialize_app(cred)
            logger.info("Firebase Admin initialized with credentials.")
        else:
            # Fallback for environment variables or default credentials
            firebase_admin.initialize_app()
            logger.warning("Firebase Admin initialized without specific credentials file. Ensure GOOGLE_APPLICATION_CREDENTIALS is set if specific service account is needed.")
    except Exception as e:
        logger.error(f"Failed to initialize Firebase Admin: {e}")
