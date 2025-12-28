"""
Main Meeting Agent.
Orchestrates all components to provide a complete meeting assistant experience.
"""

import asyncio
from typing import Optional
from datetime import datetime

from .transcriber import Transcriber
from .intelligence import IntelligenceEngine
from ..services.livekit_client import LiveKitClient, AudioFrame
from ..utils.memory import MemoryManager
from ..utils.logger import MeetingLogger, logger
from ..utils.config import config


class MeetingAgent:
    """
    Main meeting agent that orchestrates all components.
    
    Components:
    - LiveKit Client: Room connection and audio reception
    - Transcriber: Audio-to-text conversion
    - Intelligence Engine: AI-powered insights
    - Memory Manager: Context and history management
    
    Features:
    - Join LiveKit rooms
    - Real-time transcription with diarization
    - Periodic summaries
    - Interactive Q&A
    - Speaker statistics
    - Interruption detection
    """
    
    def __init__(self, room_name: str = "meeting-room"):
        self.room_name = room_name
        
        # Initialize components
        self.meeting_logger = MeetingLogger(room_name)
        self.memory = MemoryManager(
            window_size_minutes=config.memory_window_minutes,
            max_chars=config.max_transcript_chars,
        )
        
        self.transcriber = Transcriber(
            memory_manager=self.memory,
            meeting_logger=self.meeting_logger,
            on_final_transcript=self._on_transcript,
        )
        
        self.intelligence = IntelligenceEngine(
            memory_manager=self.memory,
            meeting_logger=self.meeting_logger,
        )
        
        self.livekit_client = LiveKitClient(
            on_audio_frame=self._on_audio_frame,
            on_participant_joined=self._on_participant_joined,
            on_participant_left=self._on_participant_left,
        )
        
        self._is_running = False
        self._audio_queue: asyncio.Queue = asyncio.Queue()
        self._audio_processor_task: Optional[asyncio.Task] = None
    
    async def start(self, participant_name: str = "AI Meeting Assistant") -> bool:
        """Start the meeting agent and connect to the room."""
        logger.info(f"Starting Meeting Agent for room: {self.room_name}")
        
        # Initialize intelligence engine
        if not await self.intelligence.initialize():
            logger.error("Failed to initialize intelligence engine")
            return False
        
        # Connect to LiveKit room
        if not await self.livekit_client.connect(self.room_name, participant_name):
            logger.error("Failed to connect to LiveKit room")
            return False
        
        # Start transcription
        if not await self.transcriber.start():
            logger.error("Failed to start transcriber")
            await self.livekit_client.disconnect()
            return False
        
        # Start audio processing
        self._is_running = True
        self._audio_processor_task = asyncio.create_task(self._process_audio_queue())
        
        # Start periodic summaries
        await self.intelligence.start_periodic_summaries()
        
        # Start memory summarization for long meetings
        if config.enable_memory_summarization:
            self.memory.start_periodic_summarization(interval_seconds=300)
        
        self.meeting_logger.log_success(
            f"Meeting Assistant active in room: {self.room_name}"
        )
        
        return True
    
    async def stop(self) -> None:
        """Stop the meeting agent."""
        logger.info("Stopping Meeting Agent...")
        
        self._is_running = False
        
        # Stop components
        await self.intelligence.stop_periodic_summaries()
        self.memory.stop_periodic_summarization()
        
        if self._audio_processor_task:
            self._audio_processor_task.cancel()
            try:
                await self._audio_processor_task
            except asyncio.CancelledError:
                pass
        
        await self.transcriber.stop()
        await self.livekit_client.disconnect()
        
        self.meeting_logger.log_info("Meeting Assistant stopped")
    
    def _on_audio_frame(self, frame: AudioFrame) -> None:
        """Handle incoming audio frame from LiveKit."""
        if self._is_running:
            try:
                # Include speaker with audio data
                self._audio_queue.put_nowait((frame.data, frame.speaker))
            except asyncio.QueueFull:
                pass  # Drop frame if queue is full
    
    async def _process_audio_queue(self) -> None:
        """Process audio frames from the queue."""
        while self._is_running:
            try:
                audio_data, speaker = await asyncio.wait_for(
                    self._audio_queue.get(), 
                    timeout=1.0
                )
                await self.transcriber.process_audio(audio_data, speaker)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error processing audio: {e}")
    
    def _on_transcript(self, speaker: str, text: str) -> None:
        """Handle final transcript callback."""
        # Can be used for additional processing
        pass
    
    def _on_participant_joined(self, identity: str) -> None:
        """Handle participant joining."""
        self.meeting_logger.log_info(f"{identity} joined the meeting")
    
    def _on_participant_left(self, identity: str) -> None:
        """Handle participant leaving."""
        self.meeting_logger.log_info(f"{identity} left the meeting")
    
    # === Public API for CLI/UI ===
    
    async def get_summary(self) -> str:
        """Get current meeting summary."""
        await self.intelligence.update_summary()
        return self.intelligence.current_insights.summary
    
    async def get_topics(self) -> str:
        """Get current discussion topics."""
        return await self.intelligence.get_current_topics()
    
    async def get_decisions(self) -> str:
        """Get decisions made."""
        return await self.intelligence.get_decisions()
    
    async def ask(self, question: str) -> str:
        """Ask a question about the meeting."""
        return await self.intelligence.answer_question(question)
    
    async def ask_streaming(self, question: str):
        """Ask a question with streaming response."""
        async for chunk in self.intelligence.answer_question_streaming(question):
            yield chunk
    
    def get_speaker_stats(self) -> str:
        """Get speaker statistics."""
        return self.memory.get_speaker_summary()
    
    def get_transcript(self) -> str:
        """Get the full transcript."""
        return self.meeting_logger.get_transcript_text()
    
    def export(self, filepath: Optional[str] = None) -> str:
        """Export meeting transcript and summary."""
        if filepath is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = f"meeting_export_{timestamp}.md"
        
        content = self.memory.export_full_transcript()
        
        # Add current summary
        if self.intelligence.current_insights.summary:
            content += f"\n\n## Meeting Summary\n\n{self.intelligence.current_insights.summary}"
        
        with open(filepath, 'w') as f:
            f.write(content)
        
        self.meeting_logger.log_success(f"Exported to: {filepath}")
        return filepath
    
    @property
    def is_running(self) -> bool:
        return self._is_running
    
    @property
    def participants(self) -> dict[str, str]:
        return self.livekit_client.participants
