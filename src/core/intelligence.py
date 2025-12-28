"""
Intelligence module.
Provides AI-powered meeting insights using LLM.
"""

import asyncio
from typing import Optional, List
from dataclasses import dataclass, field
from datetime import datetime

from ..services.groq_llm import GroqLLMService
from ..utils.memory import MemoryManager
from ..utils.logger import MeetingLogger
from ..utils.config import config


@dataclass
class MeetingInsight:
    """Container for meeting insights."""
    summary: str = ""
    topics: List[str] = field(default_factory=list)
    decisions: List[str] = field(default_factory=list)
    action_items: List[str] = field(default_factory=list)
    last_updated: Optional[datetime] = None


class IntelligenceEngine:
    """
    AI-powered intelligence engine for meeting insights.
    
    Features:
    - Periodic summary generation
    - On-demand question answering
    - Topic and decision extraction
    - Streaming responses for low latency
    """
    
    def __init__(
        self,
        memory_manager: MemoryManager,
        meeting_logger: MeetingLogger,
    ):
        self.memory = memory_manager
        self.logger = meeting_logger
        self.llm = GroqLLMService()
        
        self._current_insights = MeetingInsight()
        self._summary_interval = config.summary_interval
        self._summary_task: Optional[asyncio.Task] = None
        self._is_running = False
    
    async def initialize(self) -> bool:
        """Initialize the intelligence engine."""
        success = await self.llm.initialize()
        if success:
            # Set up memory summarization callback
            self.memory.summarization_callback = self._summarize_for_memory
        return success
    
    async def _summarize_for_memory(self, text: str) -> str:
        """Callback for memory manager to summarize old content."""
        return await self.llm.summarize_for_memory(text)
    
    async def start_periodic_summaries(self) -> None:
        """Start periodic summary generation."""
        if self._is_running:
            return
        
        self._is_running = True
        
        async def summary_loop():
            while self._is_running:
                await asyncio.sleep(self._summary_interval)
                if self._is_running:
                    await self.update_summary()
        
        self._summary_task = asyncio.create_task(summary_loop())
        self.logger.log_info(
            f"Started periodic summaries (every {self._summary_interval}s)"
        )
    
    async def stop_periodic_summaries(self) -> None:
        """Stop periodic summary generation."""
        self._is_running = False
        if self._summary_task:
            self._summary_task.cancel()
            try:
                await self._summary_task
            except asyncio.CancelledError:
                pass
    
    async def update_summary(self) -> MeetingInsight:
        """Generate/update the current meeting summary."""
        context = self.memory.get_context_for_llm()
        
        if not context.strip():
            return self._current_insights
        
        try:
            summary = await self.llm.summarize_meeting(context)
            self._current_insights.summary = summary
            self._current_insights.last_updated = datetime.now()
            
            # Log the summary
            self.logger.log_summary(summary)
            
        except Exception as e:
            self.logger.log_error(f"Failed to generate summary: {e}")
        
        return self._current_insights
    
    async def get_current_topics(self) -> str:
        """Get currently discussed topics."""
        context = self.memory.get_context_for_llm()
        
        if not context.strip():
            return "No discussion recorded yet."
        
        try:
            topics = await self.llm.get_current_topics(context)
            return topics
        except Exception as e:
            self.logger.log_error(f"Failed to get topics: {e}")
            return f"Error: {e}"
    
    async def get_decisions(self) -> str:
        """Get decisions made in the meeting."""
        context = self.memory.get_context_for_llm()
        
        if not context.strip():
            return "No discussion recorded yet."
        
        try:
            decisions = await self.llm.get_decisions(context)
            return decisions
        except Exception as e:
            self.logger.log_error(f"Failed to get decisions: {e}")
            return f"Error: {e}"
    
    async def answer_question(self, question: str) -> str:
        """Answer a question about the meeting."""
        context = self.memory.get_context_for_llm()
        
        if not context.strip():
            return "No meeting content available yet to answer questions."
        
        try:
            answer = await self.llm.answer_question(question, context)
            return answer
        except Exception as e:
            self.logger.log_error(f"Failed to answer question: {e}")
            return f"Error: {e}"
    
    async def answer_question_streaming(self, question: str):
        """Answer a question with streaming response."""
        context = self.memory.get_context_for_llm()
        
        if not context.strip():
            yield "No meeting content available yet."
            return
        
        try:
            async for chunk in self.llm.generate_stream(question, context):
                yield chunk
        except Exception as e:
            yield f"Error: {e}"
    
    @property
    def current_insights(self) -> MeetingInsight:
        return self._current_insights
    
    @property
    def is_running(self) -> bool:
        return self._is_running
