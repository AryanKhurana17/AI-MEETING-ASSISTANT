"""
Transcriber module.
Orchestrates audio-to-text conversion with speaker tracking.
Handles multiple audio streams (one per speaker) to prevent mixing.
"""

import asyncio
from typing import Callable, Optional
from dataclasses import dataclass
from datetime import datetime

from ..services.deepgram_stt import DeepgramSTTService, TranscriptionResult
from ..utils.logger import MeetingLogger, logger
from ..utils.memory import MemoryManager


class Transcriber:
    """
    Transcriber that processes audio and produces speaker-labeled transcripts.
    
    Features:
    - Real-time transcription
    - Multi-speaker support (separate connection per speaker)
    - Speaker diarization integration
    - Interruption detection
    - Memory management integration
    """
    
    def __init__(
        self,
        memory_manager: MemoryManager,
        meeting_logger: MeetingLogger,
        on_final_transcript: Optional[Callable[[str, str], None]] = None,
    ):
        self.memory = memory_manager
        self.logger = meeting_logger
        self.on_final_transcript = on_final_transcript
        
        # Map participant_id -> DeepgramSTTService
        self._sessions: dict[str, DeepgramSTTService] = {}
        # Track speakers currently connecting to avoid race conditions
        self._connecting_speakers: set[str] = set()
        
        self._is_running = False
        self._current_speaker: Optional[str] = None
        self._last_interim_text: str = ""
    
    def _create_handle_transcript(self, speaker_id: str):
        """Create a closure for handling transcripts for a specific speaker."""
        def handler(result: TranscriptionResult) -> None:
            # Ensure the speaker ID on the result matches the session
            # (Though DeepgramSTTService should already have set it)
            if result.speaker != speaker_id:
                result.speaker = speaker_id
            self._handle_transcript(result)
        return handler

    def _handle_transcript(self, result: TranscriptionResult) -> None:
        """Handle incoming transcription result."""
        if not result.text.strip():
            return
        
        # Log the transcript
        self.logger.log_transcript(
            speaker=result.speaker,
            text=result.text,
            is_final=result.is_final,
            timestamp=result.timestamp,
        )
        
        if result.is_final:
            # Add to memory
            entry = self.memory.add_entry(
                speaker=result.speaker,
                text=result.text,
                is_final=True,
            )
            
            # Check for interruption and log if detected
            interruptions = self.memory.get_recent_interruptions(limit=1)
            if interruptions and interruptions[-1]["timestamp"] == entry.timestamp:
                self.logger.log_interruption(
                    interruptions[-1]["interrupted"],
                    interruptions[-1]["interrupter"],
                )
            
            # Callback
            if self.on_final_transcript:
                self.on_final_transcript(result.speaker, result.text)
            
            self._last_interim_text = ""
        else:
            self._last_interim_text = result.text
        
        self._current_speaker = result.speaker
    
    def _handle_utterance_end(self) -> None:
        """Handle end of utterance."""
        pass  # Can be used for sentence-level processing
    
    async def start(self) -> bool:
        """Start the transcription service."""
        # We don't connect immediately anymore, but set the flag
        self._is_running = True
        return True
    
    async def stop(self) -> None:
        """Stop the transcription service."""
        self._is_running = False
        
        # Disconnect all active sessions
        tasks = []
        for session in self._sessions.values():
            tasks.append(session.disconnect())
        
        if tasks:
            await asyncio.gather(*tasks)
        
        self._sessions.clear()
    
    async def process_audio(self, audio_data: bytes, speaker: str = "Unknown") -> None:
        """Process incoming audio data."""
        if not self._is_running:
            return

        session = self._sessions.get(speaker)
        
        # Create new session if one doesn't exist for this speaker
        if not session:
            # Prevent race condition: if already connecting, skip this frame or wait
            # For simplicity, we skip frames while connecting to avoid blocking
            if speaker in self._connecting_speakers:
                return

            self._connecting_speakers.add(speaker)
            try:
                logger.info(f"Creating new transcription session for: {speaker}")
                
                new_session = DeepgramSTTService(
                    on_transcript=self._create_handle_transcript(speaker),
                    on_utterance_end=self._handle_utterance_end,
                )
                new_session.set_current_speaker(speaker)
                
                # Connect asynchronously
                success = await new_session.connect()
                if success:
                    self._sessions[speaker] = new_session
                    session = new_session
                else:
                    logger.error(f"Failed to connect session for {speaker}")
                    return
            finally:
                self._connecting_speakers.discard(speaker)
        
        # Send audio to the speaker-specific session
        if session and session.is_connected:
            await session.send_audio(audio_data)
    
    @property
    def is_running(self) -> bool:
        return self._is_running
    
    @property
    def current_speaker(self) -> Optional[str]:
        return self._current_speaker
