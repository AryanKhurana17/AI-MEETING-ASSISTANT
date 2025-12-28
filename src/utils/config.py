"""
Configuration management module.
Loads settings from YAML config and environment variables.
"""

import os
from pathlib import Path
from typing import Any, Dict, Optional
import yaml
from dotenv import load_dotenv


class Config:
    """Centralized configuration management."""
    
    _instance: Optional['Config'] = None
    _config: Dict[str, Any] = {}
    
    def __new__(cls) -> 'Config':
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_config()
        return cls._instance
    
    def _load_config(self) -> None:
        """Load configuration from environment and YAML files."""
        # Load environment variables
        load_dotenv()
        
        # Load YAML config
        config_path = Path(__file__).parent.parent.parent / "config" / "settings.yaml"
        if config_path.exists():
            with open(config_path, 'r') as f:
                self._config = yaml.safe_load(f) or {}
        
    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value using dot notation."""
        keys = key.split('.')
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value
    
    @property
    def livekit_url(self) -> str:
        return os.getenv('LIVEKIT_URL', '')
    
    @property
    def livekit_api_key(self) -> str:
        return os.getenv('LIVEKIT_API_KEY', '')
    
    @property
    def livekit_api_secret(self) -> str:
        return os.getenv('LIVEKIT_API_SECRET', '')
    
    @property
    def deepgram_api_key(self) -> str:
        return os.getenv('DEEPGRAM_API_KEY', '')
    
    @property
    def groq_api_key(self) -> str:
        return os.getenv('GROQ_API_KEY', '')
    
    @property
    def openai_api_key(self) -> str:
        return os.getenv('OPENAI_API_KEY', '')
    
    # Meeting settings
    @property
    def summary_interval(self) -> int:
        return self.get('meeting.summary_interval_seconds', 30)
    
    @property
    def max_context_tokens(self) -> int:
        return self.get('meeting.max_context_tokens', 4000)
    
    # Transcription settings
    @property
    def transcription_language(self) -> str:
        return self.get('transcription.language', 'en')
    
    @property
    def enable_diarization(self) -> bool:
        return self.get('transcription.enable_diarization', True)
    
    @property
    def enable_interim_results(self) -> bool:
        return self.get('transcription.interim_results', True)
    
    # LLM settings
    @property
    def llm_provider(self) -> str:
        return self.get('llm.provider', 'groq')
    
    @property
    def llm_model(self) -> str:
        return self.get('llm.model', 'llama-3.3-70b-versatile')
    
    @property
    def llm_temperature(self) -> float:
        return self.get('llm.temperature', 0.3)
    
    @property
    def llm_max_tokens(self) -> int:
        return self.get('llm.max_tokens', 1024)
    
    # Diarization/VAD settings
    @property
    def min_speaker_duration_ms(self) -> int:
        return self.get('diarization.min_speaker_duration_ms', 500)
    
    @property
    def utterance_end_ms(self) -> int:
        return self.get('transcription.utterance_end_ms', 1000)
    
    # Memory settings
    @property
    def memory_window_minutes(self) -> int:
        return self.get('memory.window_size_minutes', 10)
    
    @property
    def max_transcript_chars(self) -> int:
        return self.get('memory.max_transcript_chars', 50000)
    
    @property
    def enable_memory_summarization(self) -> bool:
        return self.get('memory.enable_summarization', True)


# Global config instance
config = Config()
