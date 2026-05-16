import logging
from typing import Dict, Optional

from fastapi import HTTPException

from config.settings import settings
from services.asr_service import asr_service
from services.nlp_service import nlp_service
from utils.audio_loader import AudioLoader

logger = logging.getLogger(__name__)

class AudioProcessingService:
    
    
    def __init__(self):
        
        self.audio_loader = AudioLoader(target_sample_rate=settings.SAMPLE_RATE)
    
    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: Optional[str] = None,
        language: Optional[str] = None,
    ) -> Dict[str, str]:
        
        try:

            waveform = self.audio_loader.load_audio(audio_bytes, filename)
            

            result = asr_service.transcribe(waveform, return_language=True, language=language)
            
            return {
                "transcript": result["text"],
                "detected_language": result.get("language", "unknown"),
            }
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise HTTPException(status_code=500, detail=f"Transcription error: {str(e)}")
    
    async def process_audio(
        self,
        audio_bytes: bytes,
        filename: Optional[str] = None,
        language: Optional[str] = None,
        max_summary_length: int = None,
        min_summary_length: int = None,
        num_keywords: int = None,
        summary_temperature: float = None,
        include_metadata: bool = True,
    ) -> Dict:
        
        try:

            logger.info(f"Processing audio file: {filename}")
            waveform = self.audio_loader.load_audio(audio_bytes, filename)
            audio_duration = self.audio_loader.get_audio_duration(waveform)
            

            logger.info("Starting transcription...")
            transcription_result = asr_service.transcribe(waveform, return_language=True, language=language)
            transcript = transcription_result["text"]
            detected_language = transcription_result.get("language", "unknown")
            chunks = transcription_result.get("chunks")
            
            if not transcript or not transcript.strip():
                raise HTTPException(
                    status_code=400, 
                    detail="No transcription generated. Please check audio quality."
                )
            
            logger.info(f"Transcription complete: {len(transcript)} characters, language: {detected_language}")
            

            per_lang_summaries = {}
            per_lang_keywords = {}
            per_lang_actions = {}
            per_lang_highlights = {}
            per_lang_decisions = {}

            if chunks and isinstance(chunks, list):
                text_by_lang = {}
                for ch in chunks:
                    ch_text = (ch.get("text") or "").strip()
                    if not ch_text:
                        continue
                    try:
                        from langdetect import detect
                        lang = detect(ch_text)
                    except Exception:
                        lang = detected_language or "unknown"
                    text_by_lang.setdefault(lang, [])
                    text_by_lang[lang].append(ch_text)

                for lang_code, parts in text_by_lang.items():
                    lang_text = " ".join(parts)
                    s = nlp_service.generate_summary(
                        lang_text,
                        max_length=max_summary_length,
                        min_length=min_summary_length,
                        language=lang_code,
                    )
                    per_lang_summaries[lang_code] = s
                    kws = nlp_service.extract_keywords(lang_text, num_keywords=num_keywords, language=lang_code)
                    per_lang_keywords[lang_code] = kws
                    acts = nlp_service.extract_action_items(lang_text, language=lang_code)
                    per_lang_actions[lang_code] = acts
                    highs = nlp_service.extract_highlights(lang_text, num_highlights=5, language=lang_code)
                    per_lang_highlights[lang_code] = highs
                    decs = nlp_service.extract_key_decisions(lang_text, language=lang_code)
                    per_lang_decisions[lang_code] = decs

                if len(per_lang_summaries) == 1:
                    summary = next(iter(per_lang_summaries.values()))
                else:
                    summary = "\n".join([f"{lang}: {txt}" for lang, txt in per_lang_summaries.items()])
                keywords = [kw for _, kw_list in per_lang_keywords.items() for kw in kw_list]
                action_items = [ai for _, ai_list in per_lang_actions.items() for ai in ai_list]
                highlights = [h for _, h_list in per_lang_highlights.items() for h in h_list]
                key_decisions = [d for _, d_list in per_lang_decisions.items() for d in d_list]
            else:
                logger.info("Generating summary...")
                summary = nlp_service.generate_summary(
                    transcript,
                    max_length=max_summary_length,
                    min_length=min_summary_length,
                    language=detected_language,
                )

                logger.info("Extracting keywords...")
                keywords = nlp_service.extract_keywords(transcript, num_keywords=num_keywords, language=detected_language)

                logger.info("Extracting highlights...")
                highlights = nlp_service.extract_highlights(transcript, num_highlights=5, language=detected_language)

                logger.info("Extracting key decisions...")
                key_decisions = nlp_service.extract_key_decisions(transcript, language=detected_language)

                logger.info("Extracting action items...")
                action_items = nlp_service.extract_action_items(transcript, language=detected_language)

            response = {
                "filename": filename or "audio",
                "transcript": transcript,
                "summary": summary,
                "highlights": highlights if highlights else None,
                "key_decisions": key_decisions if key_decisions else None,
                "keywords": keywords,
                "action_items": action_items,
            }
            

            if include_metadata:
                response["metadata"] = {
                    "transcript_length": len(transcript),
                    "summary_length": len(summary),
                    "num_keywords": len(keywords),
                    "num_highlights": len(highlights) if highlights else 0,
                    "num_decisions": len(key_decisions) if key_decisions else 0,
                    "num_action_items": len(action_items),
                    "detected_language": detected_language,
                    "audio_duration_seconds": audio_duration,
                    "processing_parameters": {
                        "max_summary_length": max_summary_length or settings.DEFAULT_MAX_SUMMARY_LENGTH,
                        "min_summary_length": min_summary_length or settings.DEFAULT_MIN_SUMMARY_LENGTH,
                        "num_keywords": num_keywords or settings.DEFAULT_NUM_KEYWORDS,
                        "summary_temperature": summary_temperature or settings.DEFAULT_TEMPERATURE,
                        "chunk_duration_seconds": settings.CHUNK_LENGTH_S,
                    }
                }
            
            logger.info(f"Audio processing complete for: {filename}")
            return response
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Audio processing failed: {e}")
            raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")

audio_processing_service = AudioProcessingService()
