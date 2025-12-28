"""
Integration tests for the Meeting Agent.
"""

import pytest
import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.agent import MeetingAgent


class TestMeetingAgent:
    """Test suite for MeetingAgent."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.agent = MeetingAgent(room_name="test-room")
    
    def test_agent_initialization(self):
        """Test agent initialization."""
        assert self.agent.room_name == "test-room"
        assert self.agent.memory is not None
        assert self.agent.transcriber is not None
        assert self.agent.intelligence is not None
        assert self.agent.livekit_client is not None
    
    def test_is_running_default(self):
        """Test default running state."""
        assert self.agent.is_running is False
    
    def test_participants_default(self):
        """Test default participants."""
        assert self.agent.participants == {}
    
    @pytest.mark.asyncio
    async def test_get_speaker_stats_empty(self):
        """Test speaker stats with no data."""
        stats = self.agent.get_speaker_stats()
        assert "No speakers" in stats or "Speaker Statistics" in stats
    
    @pytest.mark.asyncio
    async def test_get_transcript_empty(self):
        """Test transcript with no data."""
        transcript = self.agent.get_transcript()
        assert transcript == ""
    
    @pytest.mark.asyncio
    async def test_start_without_config(self):
        """Test starting without proper configuration."""
        # Mock the dependencies to simulate missing config
        with patch.object(self.agent.intelligence, 'initialize', new_callable=AsyncMock) as mock_intel:
            mock_intel.return_value = False
            
            result = await self.agent.start()
            
            assert result is False
    
    @pytest.mark.asyncio
    async def test_stop_gracefully(self):
        """Test graceful shutdown."""
        # Should not raise even if not started
        await self.agent.stop()
        assert self.agent.is_running is False
    
    def test_on_participant_callbacks_exist(self):
        """Test participant callback methods exist."""
        assert hasattr(self.agent, '_on_participant_joined')
        assert hasattr(self.agent, '_on_participant_left')
    
    def test_on_audio_frame_callback_exists(self):
        """Test audio frame callback exists."""
        assert hasattr(self.agent, '_on_audio_frame')


class TestMeetingAgentIntegration:
    """Integration tests that test component interactions."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.agent = MeetingAgent(room_name="integration-test")
    
    @pytest.mark.asyncio
    async def test_memory_and_intelligence_integration(self):
        """Test that memory and intelligence work together."""
        # Add some transcript entries
        self.agent.memory.add_entry("Alice", "Let's discuss the project")
        self.agent.memory.add_entry("Bob", "Good idea, what's the timeline?")
        
        # Context should be available for LLM
        context = self.agent.memory.get_context_for_llm()
        
        assert "Alice" in context
        assert "timeline" in context
    
    @pytest.mark.asyncio
    async def test_export_functionality(self):
        """Test export with data."""
        import tempfile
        import os
        
        self.agent.memory.add_entry("Alice", "Test message")
        
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "test_export.md")
            result = self.agent.export(filepath)
            
            assert os.path.exists(result)
            
            with open(result, 'r') as f:
                content = f.read()
                assert "Alice" in content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
