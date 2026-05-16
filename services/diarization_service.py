import logging
import gc
import platform
import torch
from typing import List, Dict, Optional
from pyannote.audio import Pipeline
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
        else:
            logger.warning("Apple Silicon detected but MPS unavailable — check PyTorch version (>=2.0).")

    if torch.cuda.is_available():
        device_name = torch.cuda.get_device_name(0)
        logger.info(f"Hardware detected: CUDA GPU ({device_name})")
        return torch.device("cuda")

    logger.info("Hardware detected: CPU only")
    return torch.device("cpu")


class DiarizationService:
    """
    Service for Speaker Diarization using Pyannote Audio.
    Optimized for Apple Silicon MPS with CUDA and CPU fallbacks.
    Designed for sequential loading/unloading to conserve RAM.
    """

    def __init__(self):
        self.pipeline: Optional[Pipeline] = None
        self.auth_token = settings.HF_TOKEN
        self.device: torch.device = detect_device()

    def load_model(self):
        """Load the Pyannote pipeline onto the detected device."""
        if self.pipeline is not None:
            return

        if not self.auth_token:
            logger.warning("No HF_TOKEN provided. Diarization may fail for gated models.")

        logger.info("Loading Pyannote Diarization pipeline...")
        try:
            self.pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1",
                token=self.auth_token,
            )

            if self.device.type != "cpu":
                logger.info(f"Moving Diarization pipeline to {self.device}...")
                self.pipeline.to(self.device)
            else:
                logger.info("Running Diarization on CPU.")

            logger.info("Diarization pipeline loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load Diarization pipeline: {e}")
            raise

    def diarize(self, audio_path: str) -> List[Dict]:
        """
        Perform diarization on an audio file.
        Returns: [{'start': float, 'end': float, 'speaker': str}, ...]
        """
        if self.pipeline is None:
            self.load_model()

        logger.info(f"Starting diarization on [{self.device}]: {audio_path}")
        try:
            diarization_output = self.pipeline(audio_path)
            annotation = self._extract_annotation(diarization_output)

            segments = []
            if annotation is not None and hasattr(annotation, "itertracks"):
                for turn, _, speaker in annotation.itertracks(yield_label=True):
                    segments.append({
                        "start": round(turn.start, 3),
                        "end": round(turn.end, 3),
                        "speaker": speaker,
                    })

            logger.info(f"Diarization complete. Found {len(segments)} segments.")
            return segments

        except Exception as e:
            logger.error(f"Diarization error: {e}")
            raise

    def _extract_annotation(self, diarization_output):
        """
        Safely extract the Annotation object from various pyannote output formats.
        Handles both legacy (direct Annotation) and newer pipeline output types.
        """
        # Newest pyannote versions return an object with a speaker_diarization attribute
        if hasattr(diarization_output, "speaker_diarization"):
            logger.debug("Extracting annotation via .speaker_diarization attribute.")
            return diarization_output.speaker_diarization

        # Older versions return the Annotation directly
        if hasattr(diarization_output, "itertracks"):
            logger.debug("Diarization output is a direct Annotation.")
            return diarization_output

        logger.warning(
            f"Unrecognized diarization output type: {type(diarization_output)}. "
            "Attempting best-effort extraction."
        )
        logger.debug(f"Output repr: {diarization_output}")
        return None

    def unload_model(self):
        """Unload pipeline and free accelerator memory."""
        if self.pipeline is not None:
            logger.info("Unloading Diarization pipeline...")
            del self.pipeline
            self.pipeline = None

            if self.device.type == "mps":
                torch.mps.empty_cache()
                logger.info("Metal GPU cache cleared.")
            elif self.device.type == "cuda":
                torch.cuda.empty_cache()
                logger.info("CUDA GPU cache cleared.")

            gc.collect()
            logger.info("Diarization pipeline unloaded.")


diarization_service = DiarizationService()