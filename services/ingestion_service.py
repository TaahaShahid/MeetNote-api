import aiofiles
import os
import logging
import ffmpeg
from config.settings import settings

logger = logging.getLogger(__name__)

class IngestionService:
    """
    Handles real-time audio ingestion and file management.
    """
    
    def get_session_file_path(self, session_id: str, user_id: str = None) -> str:
        if user_id:
            return os.path.join(settings.SESSION_DIR, user_id, session_id, "audio.mp3")
        return os.path.join(settings.SESSION_DIR, session_id, "audio.mp3")
    
    async def initialize_session(self, session_id: str, user_id: str = None):
        """Ensure session file exists or is clean"""
        path = self.get_session_file_path(session_id, user_id)
        # Ensure dir exists
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # Create empty file
        async with aiofiles.open(path, 'wb') as f:
            pass
            
    async def append_chunk(self, session_id: str, chunk: bytes, user_id: str = None):
        """Append audio chunk to file"""
        path = self.get_session_file_path(session_id, user_id)
        async with aiofiles.open(path, 'ab') as f:
            await f.write(chunk)

    def convert_to_wav(self, session_id: str, user_id: str = None, input_path: str = None) -> str:
        """
        Convert stored audio (MP3/etc) to 16kHz WAV mono for processing.
        Returns path to the new WAV file.
        """
        if not input_path:
            input_path = self.get_session_file_path(session_id, user_id)
        
        # Output WAV also goes into the user/session folder
        output_dir = os.path.dirname(input_path)
        output_path = os.path.join(output_dir, "audio.wav")
        
        logger.info(f"Converting {input_path} to {output_path} (16kHz mono)...")
        
        try:
            (
                ffmpeg
                .input(input_path)
                .output(output_path, ac=1, ar=16000)
                .overwrite_output()
                .run(quiet=True)
            )
            return output_path
        except ffmpeg.Error as e:
            logger.error(f"FFmpeg conversion failed: {e.stderr.decode() if e.stderr else str(e)}")
            raise

ingestion_service = IngestionService()
