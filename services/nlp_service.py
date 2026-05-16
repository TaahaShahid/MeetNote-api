import logging
import gc
import os
import multiprocessing
from typing import Dict, Optional
from llama_cpp import Llama
from config.settings import settings

logger = logging.getLogger(__name__)

class NLPService:
    """
    Service for NLP Analysis using Gemma 3 4B (via llama-cpp-python) with Apple MPS/Metal.
    """
    
    def __init__(self):
        self.llm: Optional[Llama] = None
        self.model_path = settings.GEMMA_MODEL_PATH
        
    def _is_apple_silicon(self) -> bool:
        """Detect if running on Apple Silicon (MPS-capable)."""
        import platform
        return platform.system() == "Darwin" and platform.machine() == "arm64"

    def load_model(self):
        """Load the GGUF model with MPS (Metal) acceleration on Apple Silicon."""
        if self.llm is not None:
            return

        if not os.path.exists(self.model_path):
            logger.info(f"GGUF model not found at {self.model_path}. Attempting to download...")
            try:
                from huggingface_hub import hf_hub_download
                repo_id = "bartowski/gemma-2-2b-it-GGUF"
                filename = os.path.basename(self.model_path)
                local_dir = os.path.dirname(self.model_path)
                os.makedirs(local_dir, exist_ok=True)
                hf_hub_download(
                    repo_id=repo_id,
                    filename=filename,
                    local_dir=local_dir,
                    local_dir_use_symlinks=False
                )
                logger.info("Download complete.")
            except Exception as e:
                logger.error(f"Failed to auto-download model: {e}")
                raise FileNotFoundError(f"Model not found and download failed: {self.model_path}")

        logger.info(f"Loading LLM from {self.model_path}...")
        try:
            use_mps = self._is_apple_silicon()

            if use_mps:
                # -1 offloads ALL layers to Metal GPU on Apple Silicon
                n_gpu_layers = -1
                n_threads = max(1, multiprocessing.cpu_count() // 2)
                logger.info("Apple Silicon detected — using Metal (MPS) acceleration.")
            elif settings.USE_GPU:
                # CUDA fallback for non-Apple systems
                n_gpu_layers = -1
                n_threads = max(1, multiprocessing.cpu_count() - 2)
                logger.info("CUDA GPU detected — using CUDA acceleration.")
            else:
                n_gpu_layers = 0
                n_threads = max(1, multiprocessing.cpu_count() - 2)
                logger.info("No GPU acceleration — running on CPU.")

            self.llm = Llama(
                model_path=self.model_path,
                n_ctx=settings.LLM_CONTEXT_WINDOW,
                n_gpu_layers=n_gpu_layers,
                n_threads=n_threads,
                # Offload the KV cache to GPU as well for MPS performance
                n_batch=512,           # Larger batch = better Metal throughput
                n_ubatch=512,
                flash_attn=use_mps,    # Flash attention supported on Metal
                verbose=False,
            )
            logger.info("LLM loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load LLM: {e}")
            raise

    def analyze_transcript(self, transcript: str, language: str = "English") -> Dict:
        """Generate Summary, Action Items, and Key Points from the transcript."""
        if self.llm is None:
            self.load_model()
            
        if not transcript or not transcript.strip():
            return {"summary": "No content to analyze."}

        system_prompt = (
            "You are an expert AI Meeting Assistant. Analyze the provided meeting transcript. "
            "You must generate an Executive Summary, Key Points, and Action Items, even if the transcript is fragmented, incomplete, or lacks clear context. "
            "Strictly adhere to the requested Output Format. Do not include any conversational filler, preambles, acknowledgments, or follow-up questions. Output ONLY the structured summary. "
            f"The Output MUST be entirely in the {language} language."
        )
        
        user_prompt = (
            f"Transcript:\n{transcript}\n\n"
            "Output Format:\n"
            "## Executive Summary\n(Concise summary here)\n\n"
            "## Key Points\n- Point 1\n- Point 2\n\n"
            "## Action Items\n- Task 1\n- Task 2"
        )
        
        try:
            logger.info("Generating analysis...")
            response = self.llm.create_chat_completion(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=1024,
                temperature=0.7,
                stop=["<end_of_turn>"]
            )
            content = response['choices'][0]['message']['content']
            logger.info("Analysis complete.")
            return {"raw_analysis": content}
        except Exception as e:
            logger.error(f"LLM generation error: {e}")
            raise

    def unload_model(self):
        """Unload LLM and free Metal GPU memory."""
        if self.llm is not None:
            logger.info("Unloading LLM...")
            del self.llm
            self.llm = None
            gc.collect()

            # Free Metal/MPS memory if on Apple Silicon
            if self._is_apple_silicon():
                try:
                    import torch
                    if torch.backends.mps.is_available():
                        torch.mps.empty_cache()
                        logger.info("Metal GPU cache cleared.")
                except ImportError:
                    pass  # torch not required; llama-cpp handles Metal directly

            logger.info("LLM unloaded.")

nlp_service = NLPService()