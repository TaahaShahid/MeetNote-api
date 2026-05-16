import logging
import gc
import platform
import torch
from typing import List, Dict, Optional
from faster_whisper import WhisperModel
from config.settings import settings

logger = logging.getLogger(__name__)


def detect_device() -> torch.device:
    """
    Detect the best available hardware accelerator.
    Priority: MPS (Apple Silicon) → CUDA → CPU
    """
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        if torch.backends.mps.is_available():
            logger.info("Hardware detected: Apple Silicon MPS (Metal)")
            return torch.device("mps")
        logger.warning(
            "Apple Silicon detected but MPS unavailable — "
            "upgrade to PyTorch >= 2.0 for Metal support."
        )

    if torch.cuda.is_available():
        logger.info(f"Hardware detected: CUDA GPU ({torch.cuda.get_device_name(0)})")
        return torch.device("cuda")

    logger.info("Hardware detected: CPU only")
    return torch.device("cpu")


class ASRService:
    """
    Service for Automatic Speech Recognition using Faster-Whisper.
    Optimized for MPS (Apple Silicon) with CUDA and CPU fallbacks.
    Note: faster-whisper's CTranslate2 backend has no MPS support —
    MPS is detected and gracefully downgraded to CPU int8.
    """

    def __init__(self):
        self.model: Optional[WhisperModel] = None
        self.model_size = settings.WHISPER_MODEL_SIZE
        self.device, self.compute_type = self._resolve_device()

    def _resolve_device(self) -> tuple[str, str]:
        """
        Map torch device → faster-whisper compatible device + compute_type.
        CTranslate2 does NOT support MPS, so Apple Silicon falls back to CPU int8.
        """
        torch_device = detect_device()

        if torch_device.type == "mps":
            logger.info(
                "faster-whisper does not support MPS — "
                "using CPU int8 on Apple Silicon (performant via AMX)."
            )
            return "cpu", "int8"

        if torch_device.type == "cuda":
            logger.info("faster-whisper using CUDA.")
            return "cuda", settings.WHISPER_COMPUTE_TYPE  # e.g. "float16" / "int8_float16"

        logger.info("faster-whisper using CPU.")
        return "cpu", "int8"

    def load_model(self):
        """Load Faster-Whisper model onto the resolved device."""
        if self.model is not None:
            return

        logger.info(
            f"Loading Faster-Whisper [{self.model_size}] "
            f"on {self.device} ({self.compute_type})..."
        )
        try:
            self.model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
            logger.info("Faster-Whisper model loaded.")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            raise

    def transcribe_segments(self, audio_path: str, segments: List[Dict]) -> str:
        """
        Transcribe diarized audio segments and return a speaker-attributed transcript.
        segments format: [{'start': float, 'end': float, 'speaker': str}]
        """
        if self.model is None:
            self.load_model()

        logger.info(f"Transcribing {len(segments)} segments from {audio_path}...")

        try:
            from pydub import AudioSegment
            import io

            audio = AudioSegment.from_file(audio_path)
            full_transcript = []

            for seg in segments:
                start_ms = int(seg["start"] * 1000)
                end_ms = int(seg["end"] * 1000)
                speaker = seg["speaker"]

                if end_ms - start_ms < 500:  # Skip chunks < 0.5s
                    continue

                chunk = audio[start_ms:end_ms]
                buf = io.BytesIO()
                chunk.export(buf, format="wav")
                buf.seek(0)

                chunk_segments, _ = self.model.transcribe(buf, beam_size=5, language=None)
                chunk_text = " ".join([s.text for s in chunk_segments]).strip()

                if chunk_text:
                    full_transcript.append(f"[{speaker}]: {chunk_text}")

            return "\n".join(full_transcript)

        except Exception as e:
            logger.error(f"Transcription error: {e}")
            raise

    def unload_model(self):
        """Unload model and free memory."""
        if self.model is not None:
            logger.info("Unloading Faster-Whisper...")
            del self.model
            self.model = None

            if self.device == "cuda":
                torch.cuda.empty_cache()
                logger.info("CUDA cache cleared.")

            gc.collect()
            logger.info("Faster-Whisper unloaded.")


asr_service = ASRService()