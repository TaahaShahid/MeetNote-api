from typing import List, Optional
from pydantic import BaseModel, Field


class ActionItem(BaseModel):
    """Structured action item with context and priority"""
    text: str = Field(..., description="Action item description")
    context: Optional[str] = Field(None, description="Context or reason for this action")
    priority: Optional[str] = Field(None, description="Priority level: high, medium, low")


class ProcessingParameters(BaseModel):
    max_summary_length: int = Field(..., description="Maximum length of summary")
    min_summary_length: int = Field(..., description="Minimum length of summary")
    num_keywords: int = Field(..., description="Number of keywords to extract")
    summary_temperature: float = Field(..., description="Temperature for summary generation")
    chunk_duration_seconds: int = Field(..., description="Audio chunk duration in seconds")


class AudioProcessMetadata(BaseModel):
    transcript_length: int = Field(..., description="Length of transcript in characters")
    summary_length: int = Field(..., description="Length of summary in characters")
    num_keywords: int = Field(..., description="Number of extracted keywords")
    num_highlights: Optional[int] = Field(None, description="Number of key highlights")
    num_decisions: Optional[int] = Field(None, description="Number of key decisions")
    num_action_items: int = Field(..., description="Number of extracted action items")
    detected_language: Optional[str] = Field(None, description="Detected language code")
    audio_duration_seconds: Optional[float] = Field(None, description="Audio duration in seconds")
    processing_parameters: Optional[ProcessingParameters] = Field(None, description="Processing parameters used")


class TranscribeResponse(BaseModel):
    filename: str = Field(..., description="Name of the processed audio file")
    transcript: str = Field(..., description="Transcribed text")
    detected_language: Optional[str] = Field(None, description="Detected language code")


class AudioProcessResponse(BaseModel):
    filename: str = Field(..., description="Name of the processed audio file")
    transcript: str = Field(..., description="Transcribed text from audio")
    summary: str = Field(..., description="Executive summary of the content")
    highlights: Optional[List[str]] = Field(None, description="Key highlights and important points")
    key_decisions: Optional[List[str]] = Field(None, description="Decisions made or discussed")
    keywords: List[str] = Field(..., description="Extracted keywords from transcript")
    action_items: List[ActionItem] = Field(..., description="Structured action items with context and priority")
    metadata: Optional[AudioProcessMetadata] = Field(None, description="Processing metadata")


class HealthResponse(BaseModel):
    status: str = Field(..., description="Service health status")
    models_loaded: dict = Field(..., description="Status of loaded models")
