import io
import logging
import os
import tempfile
from pathlib import Path
from typing import Optional, Tuple

import torch
import torchaudio
from fastapi import HTTPException

from config.settings import settings

logger = logging.getLogger(__name__)

try:
    import librosa
    HAS_LIBROSA = True
except ImportError:
    HAS_LIBROSA = False
    logger.warning("librosa not available - some audio formats may not be supported")

try:
    from pydub import AudioSegment
    HAS_PYDUB = True
except ImportError:
    HAS_PYDUB = False
    logger.warning("pydub not available - some audio formats may not be supported")

try:
    import soundfile as sf
    HAS_SOUNDFILE = True
except ImportError:
    HAS_SOUNDFILE = False
    logger.warning("soundfile not available")


class AudioLoader:
    
    def __init__(self, target_sample_rate: int = 16000):
        self.target_sample_rate = target_sample_rate
    
    def load_audio(self, audio_bytes: bytes, filename: Optional[str] = None) -> torch.Tensor:
        waveform = None
        sample_rate = None
        errors = []
        
        try:
            waveform, sample_rate = self._load_with_torchaudio(audio_bytes)
            logger.info("Loaded audio with torchaudio")
        except Exception as e:
            errors.append(f"torchaudio: {str(e)}")
            logger.debug(f"torchaudio failed: {e}")
        
        if waveform is None and HAS_PYDUB:
            try:
                waveform, sample_rate = self._load_with_pydub(audio_bytes, filename)
                logger.info("Loaded audio with pydub")
            except Exception as e:
                errors.append(f"pydub: {str(e)}")
                logger.debug(f"pydub failed: {e}")
        
        if waveform is None and HAS_LIBROSA:
            try:
                waveform, sample_rate = self._load_with_librosa(audio_bytes, filename)
                logger.info("Loaded audio with librosa")
            except Exception as e:
                errors.append(f"librosa: {str(e)}")
                logger.debug(f"librosa failed: {e}")
        
        if waveform is None and HAS_SOUNDFILE:
            try:
                waveform, sample_rate = self._load_with_soundfile(audio_bytes)
                logger.info("Loaded audio with soundfile")
            except Exception as e:
                errors.append(f"soundfile: {str(e)}")
                logger.debug(f"soundfile failed: {e}")
        
        if waveform is None or sample_rate is None:
            error_msg = f"Unable to load audio. Tried: {'; '.join(errors)}"
            logger.error(error_msg)
            raise HTTPException(status_code=400, detail=error_msg)
        
        waveform = self._postprocess_audio(waveform, sample_rate)
        
        return waveform
    
    def _load_with_torchaudio(self, audio_bytes: bytes) -> Tuple[torch.Tensor, int]:
        audio_stream = io.BytesIO(audio_bytes)
        waveform, sample_rate = torchaudio.load(audio_stream)
        return waveform, sample_rate
    
    def _load_with_pydub(self, audio_bytes: bytes, filename: Optional[str] = None) -> Tuple[torch.Tensor, int]:
        if not HAS_PYDUB:
            raise ImportError("pydub not available")
        
        format_hint = None
        if filename:
            ext = Path(filename).suffix.lower().lstrip('.')
            if ext in ['mp3', 'm4a', 'aac', 'ogg', 'webm', 'wma', 'opus']:
                format_hint = ext
        
        audio_segment = AudioSegment.from_file(io.BytesIO(audio_bytes), format=format_hint)
        
        if audio_segment.channels > 1:
            audio_segment = audio_segment.set_channels(1)
        
        sample_rate = audio_segment.frame_rate
        
        samples = torch.tensor(audio_segment.get_array_of_samples(), dtype=torch.float32)
        
        if audio_segment.sample_width == 2:
            samples = samples / 32768.0
        elif audio_segment.sample_width == 4:
            samples = samples / 2147483648.0
        
        return samples, sample_rate
    
    def _load_with_librosa(self, audio_bytes: bytes, filename: Optional[str] = None) -> Tuple[torch.Tensor, int]:
        if not HAS_LIBROSA:
            raise ImportError("librosa not available")
        
        suffix = self._get_file_suffix(filename)
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
            tmp_file.write(audio_bytes)
            tmp_file.flush()
            tmp_path = tmp_file.name
        
        try:
            waveform_np, sample_rate = librosa.load(tmp_path, sr=None, mono=True)
            waveform = torch.from_numpy(waveform_np).float()
            return waveform, sample_rate
        finally:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass
    
    def _load_with_soundfile(self, audio_bytes: bytes) -> Tuple[torch.Tensor, int]:
        if not HAS_SOUNDFILE:
            raise ImportError("soundfile not available")
        
        audio_stream = io.BytesIO(audio_bytes)
        waveform_np, sample_rate = sf.read(audio_stream, dtype='float32')
        
        waveform = torch.from_numpy(waveform_np).float()
        
        if waveform.dim() == 2 and waveform.shape[1] > 1:
            waveform = waveform.mean(dim=1)
        
        return waveform, int(sample_rate)
    
    def _postprocess_audio(self, waveform: torch.Tensor, sample_rate: int) -> torch.Tensor:
        logger.info(f"Postprocessing: input shape={waveform.shape}, sr={sample_rate}, target_sr={self.target_sample_rate}")
        
        if waveform.dim() == 2:
            if waveform.shape[0] > 1:
                waveform = waveform.mean(dim=0)
            elif waveform.shape[0] == 1:
                waveform = waveform.squeeze(0)
        
        if sample_rate != self.target_sample_rate:
            try:
                resampler = torchaudio.transforms.Resample(
                    orig_freq=sample_rate, 
                    new_freq=self.target_sample_rate
                )
                if waveform.dim() == 1:
                    waveform = resampler(waveform.unsqueeze(0)).squeeze(0)
                else:
                    waveform = resampler(waveform)
                logger.info(f"Resampled from {sample_rate}Hz to {self.target_sample_rate}Hz")
            except Exception as e:
                logger.warning(f"Resampling failed: {e}")
                raise HTTPException(status_code=400, detail=f"Resampling failed: {e}")
        
        logger.info(f"Postprocessing complete: output shape={waveform.shape}")
        return waveform
    
    @staticmethod
    def _get_file_suffix(filename: Optional[str]) -> str:
        if not filename:
            return ".tmp"
        
        suffix = Path(filename).suffix.lower()
        if suffix in settings.SUPPORTED_AUDIO_FORMATS:
            return suffix
        return ".tmp"
    
    def get_audio_duration(self, waveform: torch.Tensor) -> float:
        num_samples = waveform.shape[-1] if waveform.dim() > 0 else len(waveform)
        duration = round(num_samples / self.target_sample_rate, 2)
        logger.info(f"Audio duration calculation: shape={waveform.shape}, num_samples={num_samples}, sr={self.target_sample_rate}, duration={duration}s")
        return duration
