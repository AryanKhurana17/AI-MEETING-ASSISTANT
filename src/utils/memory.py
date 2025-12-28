"""
Memory management for handling long meetings.
Implements sliding window + periodic summarization to manage context size.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Callable, Awaitable
from collections import deque


@dataclass
class TranscriptEntry:
    """A single transcript entry."""
    timestamp: datetime
    speaker: str
    text: str
    is_final: bool = True
    
    def __str__(self) -> str:
        ts = self.timestamp.strftime("%H:%M:%S")
        return f"[{ts}] {self.speaker}: {self.text}"


@dataclass
class MeetingSummary:
    """A summary of a portion of the meeting."""
    start_time: datetime
    end_time: datetime
    summary: str
    topics: List[str] = field(default_factory=list)
    decisions: List[str] = field(default_factory=list)
    

class MemoryManager:
    """
    Manages meeting context with intelligent memory management.
    
    Features:
    - Sliding window for recent transcript
    - Periodic summarization of older content
    - Token-aware context building
    - Speaker statistics tracking
    """
    
    def __init__(
        self,
        window_size_minutes: int = 10,
        max_chars: int = 50000,
        summarization_callback: Optional[Callable[[str], Awaitable[str]]] = None
    ):
        self.window_size = timedelta(minutes=window_size_minutes)
        self.max_chars = max_chars
        self.summarization_callback = summarization_callback
        
        # Recent transcript entries (within window)
        self.recent_entries: deque[TranscriptEntry] = deque()
        
        # Historical summaries
        self.summaries: List[MeetingSummary] = []
        
        # All entries for export (optional, can be disabled for memory)
        self.full_transcript: List[TranscriptEntry] = []
        self.keep_full_transcript: bool = True
        
        # Speaker statistics
        self.speaker_stats: dict[str, dict] = {}
        
        # Interruption tracking
        self.interruptions: List[dict] = []
        self.last_speaker: Optional[str] = None
        self.last_entry_time: Optional[datetime] = None
        
        # Periodic summarization task
        self._summarization_task: Optional[asyncio.Task] = None
        self._running = False
    
    def add_entry(self, speaker: str, text: str, is_final: bool = True) -> TranscriptEntry:
        """Add a new transcript entry."""
        entry = TranscriptEntry(
            timestamp=datetime.now(),
            speaker=speaker,
            text=text,
            is_final=is_final
        )
        
        if is_final:
            self.recent_entries.append(entry)
            if self.keep_full_transcript:
                self.full_transcript.append(entry)
            
            # Update speaker stats
            self._update_speaker_stats(speaker, text)
            
            # Check for interruptions
            self._check_interruption(speaker, entry.timestamp)
            
            self.last_speaker = speaker
            self.last_entry_time = entry.timestamp
            
            # Prune old entries from window
            self._prune_window()
        
        return entry
    
    def _update_speaker_stats(self, speaker: str, text: str) -> None:
        """Update statistics for a speaker."""
        if speaker not in self.speaker_stats:
            self.speaker_stats[speaker] = {
                "word_count": 0,
                "entry_count": 0,
                "first_spoken": datetime.now(),
                "last_spoken": datetime.now(),
            }
        
        stats = self.speaker_stats[speaker]
        stats["word_count"] += len(text.split())
        stats["entry_count"] += 1
        stats["last_spoken"] = datetime.now()
    
    def _check_interruption(self, current_speaker: str, timestamp: datetime) -> None:
        """Detect if current speaker interrupted the previous one."""
        if (
            self.last_speaker 
            and self.last_speaker != current_speaker
            and self.last_entry_time
        ):
            time_diff = (timestamp - self.last_entry_time).total_seconds()
            # If less than 0.5 seconds between speakers, likely an interruption
            if time_diff < 0.5:
                self.interruptions.append({
                    "timestamp": timestamp,
                    "interrupted": self.last_speaker,
                    "interrupter": current_speaker,
                })
                return True
        return False
    
    def _prune_window(self) -> None:
        """Remove entries older than the window size."""
        cutoff = datetime.now() - self.window_size
        while self.recent_entries and self.recent_entries[0].timestamp < cutoff:
            self.recent_entries.popleft()
    
    def get_context_for_llm(self, max_chars: Optional[int] = None) -> str:
        """
        Build context string for LLM, combining summaries and recent transcript.
        """
        max_chars = max_chars or self.max_chars
        parts = []
        
        # Add historical summaries first
        if self.summaries:
            parts.append("## Previous Discussion Summary")
            for summary in self.summaries[-3:]:  # Last 3 summaries
                parts.append(summary.summary)
            parts.append("")
        
        # Add recent transcript
        parts.append("## Recent Conversation")
        recent_text = "\n".join(str(e) for e in self.recent_entries)
        parts.append(recent_text)
        
        context = "\n".join(parts)
        
        # Truncate if too long
        if len(context) > max_chars:
            context = context[-max_chars:]
            # Find first complete line
            first_newline = context.find("\n")
            if first_newline > 0:
                context = context[first_newline + 1:]
        
        return context
    
    def get_speaker_summary(self) -> str:
        """Get a summary of speaker participation."""
        if not self.speaker_stats:
            return "No speakers recorded yet."
        
        lines = ["## Speaker Statistics"]
        sorted_speakers = sorted(
            self.speaker_stats.items(),
            key=lambda x: x[1]["word_count"],
            reverse=True
        )
        
        for speaker, stats in sorted_speakers:
            lines.append(
                f"- **{speaker}**: {stats['word_count']} words, "
                f"{stats['entry_count']} contributions"
            )
        
        if self.interruptions:
            lines.append(f"\nTotal interruptions detected: {len(self.interruptions)}")
        
        return "\n".join(lines)
    
    def get_recent_interruptions(self, limit: int = 5) -> List[dict]:
        """Get recent interruptions."""
        return self.interruptions[-limit:]
    
    async def summarize_old_content(self) -> Optional[MeetingSummary]:
        """Summarize content that's about to be pruned from the window."""
        if not self.summarization_callback:
            return None
        
        # Get entries that will be pruned
        cutoff = datetime.now() - self.window_size
        old_entries = [e for e in self.recent_entries if e.timestamp < cutoff]
        
        if not old_entries:
            return None
        
        # Build text to summarize
        text_to_summarize = "\n".join(str(e) for e in old_entries)
        
        # Get summary from LLM
        summary_text = await self.summarization_callback(text_to_summarize)
        
        summary = MeetingSummary(
            start_time=old_entries[0].timestamp,
            end_time=old_entries[-1].timestamp,
            summary=summary_text,
        )
        
        self.summaries.append(summary)
        return summary
    
    def start_periodic_summarization(self, interval_seconds: int = 300) -> None:
        """Start background task for periodic summarization."""
        if self._running:
            return
        
        self._running = True
        
        async def _summarize_loop():
            while self._running:
                await asyncio.sleep(interval_seconds)
                if self._running:
                    await self.summarize_old_content()
        
        self._summarization_task = asyncio.create_task(_summarize_loop())
    
    def stop_periodic_summarization(self) -> None:
        """Stop the periodic summarization task."""
        self._running = False
        if self._summarization_task:
            self._summarization_task.cancel()
    
    def export_full_transcript(self) -> str:
        """Export the full transcript as markdown."""
        lines = [
            f"# Meeting Transcript",
            f"Date: {datetime.now().strftime('%Y-%m-%d')}",
            "",
            "## Full Transcript",
        ]
        
        for entry in self.full_transcript:
            lines.append(str(entry))
        
        lines.append("")
        lines.append(self.get_speaker_summary())
        
        return "\n".join(lines)
    
    def clear(self) -> None:
        """Clear all memory."""
        self.recent_entries.clear()
        self.summaries.clear()
        self.full_transcript.clear()
        self.speaker_stats.clear()
        self.interruptions.clear()
        self.last_speaker = None
        self.last_entry_time = None
