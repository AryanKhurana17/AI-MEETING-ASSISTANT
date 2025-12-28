"""
Logging utilities that write to timestamped files.
"""

import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.logging import RichHandler
from rich.theme import Theme

# Custom theme for meeting assistant (kept for CLI UI)
custom_theme = Theme({
    "info": "cyan",
    "warning": "yellow",
    "error": "bold red",
    "success": "bold green",
    "speaker": "bold magenta",
    "timestamp": "dim",
    "summary": "bold blue",
})

# Console for UI elements only (not for logs)
console = Console(theme=custom_theme)


def setup_logger(name: str, level: str = "INFO") -> logging.Logger:
    """
    Set up a logger that writes to a timestamped file.
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    # Remove existing handlers to avoid duplicates
    logger.handlers = []
    
    # Create logs directory
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Generate timestamped filename
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_file = log_dir / f"meeting_{timestamp}.log"
    
    # Create file handler
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Optional: Add console handler only for ERRORS/WARNINGS if needed
    # User requested "instead of printing on terminal", so we keep console clean
    # but critical errors might still be useful.
    # We'll use RichHandler strictly for errors/warnings to avoid clutter.
    console_handler = RichHandler(
        console=console, 
        show_time=False, 
        show_path=False,
        level=logging.WARNING
    )
    logger.addHandler(console_handler)
    
    # Print the log file location to console once
    if name == "meeting-assistant":
         console.print(f"[dim]Logs are being written to: {log_file}[/dim]")
    
    return logger


class MeetingLogger:
    """Specialized logger for meeting events."""
    
    def __init__(self, room_name: str = "meeting"):
        self.room_name = room_name
        self.logger = setup_logger(f"meeting.{room_name}")
        self.transcript_log: list[dict] = []
    
    def log_transcript(
        self, 
        speaker: str, 
        text: str, 
        is_final: bool = True,
        timestamp: Optional[datetime] = None
    ) -> None:
        """Log a transcript entry."""
        ts = timestamp or datetime.now()
        
        entry = {
            "timestamp": ts,
            "speaker": speaker,
            "text": text,
            "is_final": is_final
        }
        
        if is_final:
            self.transcript_log.append(entry)
            # Log to file instead of console
            self.logger.info(f"[TRANSCRIPT] {speaker}: {text}")
        else:
            # Interim results are skipped in file logs to prevent spam
            pass
    
    def log_summary(self, summary: str) -> None:
        """Log a meeting summary."""
        self.logger.info(f"[SUMMARY]\n{summary}")
    
    def log_decision(self, decision: str) -> None:
        """Log a decision made in the meeting."""
        self.logger.info(f"[DECISION] {decision}")
    
    def log_topic(self, topic: str) -> None:
        """Log a topic being discussed."""
        self.logger.info(f"[TOPIC] {topic}")
    
    def log_interruption(self, speaker1: str, speaker2: str) -> None:
        """Log when speakers interrupt each other."""
        self.logger.info(f"[INTERRUPTION] {speaker2} interrupted {speaker1}")
    
    def log_error(self, message: str) -> None:
        """Log an error."""
        self.logger.error(message)
    
    def log_info(self, message: str) -> None:
        """Log info message."""
        self.logger.info(message)
    
    def log_success(self, message: str) -> None:
        """Log success message."""
        self.logger.info(f"[SUCCESS] {message}")
    
    def get_transcript_text(self) -> str:
        """Get full transcript as text."""
        lines = []
        for entry in self.transcript_log:
            ts = entry["timestamp"].strftime("%H:%M:%S")
            lines.append(f"[{ts}] {entry['speaker']}: {entry['text']}")
        return "\n".join(lines)
    
    def export_transcript(self, filepath: str) -> None:
        """Export transcript to a file."""
        with open(filepath, 'w') as f:
            f.write(f"# Meeting Transcript: {self.room_name}\n")
            f.write(f"# Date: {datetime.now().strftime('%Y-%m-%d')}\n\n")
            f.write(self.get_transcript_text())


# Default logger
logger = setup_logger("meeting-assistant")
