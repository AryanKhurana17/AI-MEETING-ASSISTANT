"""
Tests for the Groq LLM Service.
"""

import pytest
import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.services.groq_llm import GroqLLMService, LLMResponse


class TestGroqLLMService:
    """Test suite for GroqLLMService."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.llm = GroqLLMService()
    
    @pytest.mark.asyncio
    async def test_initialization(self):
        """Test service initialization."""
        with patch.object(self.llm, '_client', None):
            with patch('src.services.groq_llm.AsyncGroq') as mock_groq:
                mock_groq.return_value = MagicMock()
                result = await self.llm.initialize()
                assert result is True
    
    @pytest.mark.asyncio
    async def test_generate_response(self):
        """Test generating a response."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Test response"
        mock_response.choices[0].finish_reason = "stop"
        mock_response.model = "llama-3.3-70b-versatile"
        mock_response.usage = MagicMock()
        mock_response.usage.total_tokens = 100
        
        with patch.object(self.llm, '_client') as mock_client:
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            
            response = await self.llm.generate("What is the summary?")
            
            assert isinstance(response, LLMResponse)
            assert response.content == "Test response"
            assert response.tokens_used == 100
    
    @pytest.mark.asyncio
    async def test_summarize_meeting(self):
        """Test meeting summarization."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Meeting summary: Discussed project timeline"
        mock_response.choices[0].finish_reason = "stop"
        mock_response.model = "llama-3.3-70b-versatile"
        mock_response.usage = MagicMock()
        mock_response.usage.total_tokens = 50
        
        with patch.object(self.llm, '_client') as mock_client:
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            
            summary = await self.llm.summarize_meeting("Alice: Let's discuss timeline\nBob: Agreed")
            
            assert "summary" in summary.lower() or "Meeting" in summary
    
    @pytest.mark.asyncio
    async def test_answer_question(self):
        """Test answering a question about the meeting."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "The project deadline is next Friday"
        mock_response.choices[0].finish_reason = "stop"
        mock_response.model = "llama-3.3-70b-versatile"
        mock_response.usage = MagicMock()
        mock_response.usage.total_tokens = 30
        
        with patch.object(self.llm, '_client') as mock_client:
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            
            answer = await self.llm.answer_question(
                "What is the deadline?",
                "Alice: The deadline is next Friday"
            )
            
            assert "Friday" in answer or "deadline" in answer.lower()
    
    def test_system_prompt_exists(self):
        """Test that system prompt is defined."""
        assert hasattr(GroqLLMService, 'SYSTEM_PROMPT')
        assert len(GroqLLMService.SYSTEM_PROMPT) > 0
        assert "meeting" in GroqLLMService.SYSTEM_PROMPT.lower()


class TestLLMResponse:
    """Test suite for LLMResponse dataclass."""
    
    def test_response_creation(self):
        """Test creating an LLM response."""
        response = LLMResponse(
            content="Test content",
            model="test-model",
            tokens_used=50,
            finish_reason="stop",
        )
        
        assert response.content == "Test content"
        assert response.model == "test-model"
        assert response.tokens_used == 50
        assert response.finish_reason == "stop"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
