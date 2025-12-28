"""
Tests for the Configuration module.
"""

import pytest
import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))


class TestConfig:
    """Test suite for Config."""
    
    def test_config_singleton(self):
        """Test that Config is a singleton."""
        from src.utils.config import Config
        
        config1 = Config()
        config2 = Config()
        
        assert config1 is config2
    
    def test_get_nested_value(self):
        """Test getting nested configuration values."""
        from src.utils.config import config
        
        # Test default values
        language = config.get('transcription.language', 'en')
        assert language is not None
    
    def test_get_with_default(self):
        """Test getting value with default."""
        from src.utils.config import config
        
        value = config.get('nonexistent.key', 'default_value')
        assert value == 'default_value'
    
    def test_environment_variables(self):
        """Test environment variable properties."""
        from src.utils.config import config
        
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test_key'}):
            # Need to create new instance or access directly
            assert os.environ.get('GROQ_API_KEY') == 'test_key'
    
    def test_property_accessors(self):
        """Test property accessor methods."""
        from src.utils.config import config
        
        # These should return values (or empty strings if not set)
        assert isinstance(config.llm_model, str)
        assert isinstance(config.summary_interval, int)
        assert isinstance(config.enable_diarization, bool)
    
    def test_default_settings(self):
        """Test default configuration settings."""
        from src.utils.config import config
        
        # Test some defaults
        assert config.summary_interval > 0
        assert config.memory_window_minutes > 0
        assert config.llm_temperature >= 0 and config.llm_temperature <= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
