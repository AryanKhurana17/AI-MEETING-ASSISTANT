"""
Tests for the Intelligence Engine.
"""

import pytest
import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.intelligence import IntelligenceEngine, MeetingInsight
from src.utils.memory import MemoryManager
from src.utils.logger import MeetingLogger


class TestIntelligenceEngine:
    """Test suite for IntelligenceEngine."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.memory = MemoryManager(window_size_minutes=10)
        self.logger = MeetingLogger("test-room")
        self.intelligence = IntelligenceEngine(
            memory_manager=self.memory,
            meeting_logger=self.logger,
        )
    
    @pytest.mark.asyncio
    async def test_initialization(self):
        """Test intelligence engine initialization."""
        with patch.object(self.intelligence.llm, 'initialize', new_callable=AsyncMock) as mock_init:
            mock_init.return_value = True
            result = await self.intelligence.initialize()
            assert result is True
            mock_init.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_current_topics_empty(self):
        """Test getting topics when no transcript exists."""
        with patch.object(self.intelligence.llm, 'get_current_topics', new_callable=AsyncMock) as mock_topics:
            mock_topics.return_value = "No discussion"
            topics = await self.intelligence.get_current_topics()
            assert "No discussion" in topics

    @pytest.mark.asyncio
    async def test_get_current_topics_with_content(self):
        """Test getting topics with transcript content."""
        # Add some content
        self.memory.add_entry("Alice", "Let's discuss the marketing budget")
        self.memory.add_entry("Bob", "And the product roadmap")
        
        with patch.object(self.intelligence.llm, 'get_current_topics', new_callable=AsyncMock) as mock_topics:
            mock_topics.return_value = "- Marketing budget\n- Product roadmap"
            
            topics = await self.intelligence.get_current_topics()
            
            assert "Marketing" in topics or "budget" in topics
    
    @pytest.mark.asyncio
    async def test_answer_question_no_content(self):
        """Test answering question with no content."""
        # Even with no content, if the engine calls LLM, we must mock it.
        # But if logic shortcuts empty context, we still might need to ensure no API call.
        with patch.object(self.intelligence.llm, 'answer_question', new_callable=AsyncMock) as mock_answer:
            mock_answer.return_value = "No meeting content available to answer."
            
            answer = await self.intelligence.answer_question("What was discussed?")
            
            assert "No meeting content" in answer
    
    @pytest.mark.asyncio
    async def test_answer_question_with_content(self):
        """Test answering question with content."""
        self.memory.add_entry("Alice", "The deadline is March 15th")
        
        with patch.object(self.intelligence.llm, 'answer_question', new_callable=AsyncMock) as mock_answer:
            mock_answer.return_value = "The deadline is March 15th"
            
            answer = await self.intelligence.answer_question("What is the deadline?")
            
            assert "March" in answer or "deadline" in answer.lower()
    
    @pytest.mark.asyncio
    async def test_update_summary(self):
        """Test summary update."""
        self.memory.add_entry("Alice", "Welcome to the meeting")
        self.memory.add_entry("Bob", "Let's start")
        
        with patch.object(self.intelligence.llm, 'summarize_meeting', new_callable=AsyncMock) as mock_summarize:
            mock_summarize.return_value = "Brief meeting about getting started"
            
            insights = await self.intelligence.update_summary()
            
            assert isinstance(insights, MeetingInsight)
            assert insights.summary != ""
    
    def test_current_insights_default(self):
        """Test default insights state."""
        insights = self.intelligence.current_insights
        
        assert isinstance(insights, MeetingInsight)
        assert insights.summary == ""
        assert insights.topics == []
        assert insights.decisions == []


class TestMeetingInsight:
    """Test suite for MeetingInsight dataclass."""
    
    def test_default_values(self):
        """Test default values of MeetingInsight."""
        insight = MeetingInsight()
        
        assert insight.summary == ""
        assert insight.topics == []
        assert insight.decisions == []
        assert insight.action_items == []
        assert insight.last_updated is None
    
    def test_custom_values(self):
        """Test custom values in MeetingInsight."""
        from datetime import datetime
        
        now = datetime.now()
        insight = MeetingInsight(
            summary="Test summary",
            topics=["Topic 1", "Topic 2"],
            decisions=["Decision 1"],
            last_updated=now,
        )
        
        assert insight.summary == "Test summary"
        assert len(insight.topics) == 2
        assert len(insight.decisions) == 1
        assert insight.last_updated == now


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
