import os
from typing import Optional
from dotenv import load_dotenv
import torch

# Load environment variables from .env file
load_dotenv()


class Settings:
    APP_NAME: str = "Meeting Assistant API"
    APP_VERSION: str = "3.0.0"
    APP_DESCRIPTION: str = "Session-based Meeting Assistant with Gemma 3 & Faster-Whisper"
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8001"))
    WORKERS: int = int(os.getenv("WORKERS", "1"))
    
    CORS_ORIGINS: list = ["*"]
    CORS_CREDENTIALS: bool = True
    CORS_METHODS: list = ["*"]
    CORS_HEADERS: list = ["*"]
    
    # AI Configuration
    USE_GPU: bool = torch.cuda.is_available()
    HF_TOKEN: Optional[str] = os.getenv("HF_TOKEN")
    
    # Firebase
    FIREBASE_CREDENTIALS_PATH: Optional[str] = os.getenv("FIREBASE_CREDENTIALS_PATH")
    
    # Email / SMTP
    SMTP_SERVER: str = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME: Optional[str] = os.getenv("SMTP_USERNAME")
    SMTP_PASSWORD: Optional[str] = os.getenv("SMTP_PASSWORD")
    SENDER_EMAIL: Optional[str] = os.getenv("SENDER_EMAIL")
    
    # Models
    WHISPER_MODEL_SIZE: str = os.getenv("WHISPER_MODEL_SIZE", "medium")
    WHISPER_COMPUTE_TYPE: str = "int8"
    
    # Path to the GGUF model file for Llama-cpp-python
    # Defaulting to a local 'models' directory or env var
    GEMMA_MODEL_PATH: str = os.getenv(
        "GEMMA_MODEL_PATH", 
        os.path.join(os.getcwd(), "models", "gemma-3-4b-it.Q6_K.gguf")
    )
    # Context window for the LLM
    LLM_CONTEXT_WINDOW: int = int(os.getenv("LLM_CONTEXT_WINDOW", "8192"))
    
    DEVICE: str = "cuda" if USE_GPU else "cpu"
    
    # Audio Processing
    SAMPLE_RATE: int = 16000
    CHUNK_LENGTH_S: int = 30
    SUPPORTED_AUDIO_FORMATS: list = [
        ".mp3", ".wav", ".m4a", ".flac", ".ogg", 
        ".aac", ".wma", ".opus", ".webm", ".mp4"
    ]
    MAX_AUDIO_SIZE_MB: int = 200 # Increased for long meetings
    
    # Storage Paths
    BASE_DIR: str = os.getcwd()
    STORAGE_DIR: str = os.path.join(BASE_DIR, "storage")
    SESSION_DIR: str = os.path.join(STORAGE_DIR, "sessions")
    MODELS_DIR: str = os.path.join(BASE_DIR, "models")
    
    DEFAULT_MAX_SUMMARY_LENGTH: int = 500
    DEFAULT_MIN_SUMMARY_LENGTH: int = 50
    DEFAULT_NUM_KEYWORDS: int = 10
    DEFAULT_TEMPERATURE: float = 0.7
    
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    @classmethod
    def get_max_audio_size_bytes(cls) -> int:
        return cls.MAX_AUDIO_SIZE_MB * 1024 * 1024
    
    def __init__(self):
        # Ensure directories exist
        os.makedirs(self.SESSION_DIR, exist_ok=True)
        os.makedirs(self.MODELS_DIR, exist_ok=True)


settings = Settings()
