"""
Deepgram Speech-to-Text Service using Native Deepgram SDK.
Provides real-time transcription via WebSocket.
"""

import asyncio
import json
import websockets
from typing import Callable, Optional
from dataclasses import dataclass
from datetime import datetime

from ..utils.config import config
from ..utils.logger import logger


@dataclass
class TranscriptionResult:
    """Result from speech-to-text."""
    text: str
    speaker: str
    is_final: bool
    confidence: float
    timestamp: datetime
    start_time: float
    end_time: float


class DeepgramSTTService:
    """
    Deepgram Speech-to-Text service using native WebSocket connection.
    
    This bypasses the livekit-plugins-deepgram which has session management issues.
    """
    
    DEEPGRAM_WS_URL = "wss://api.deepgram.com/v1/listen"
    
    def __init__(
        self,
        on_transcript: Optional[Callable[[TranscriptionResult], None]] = None,
        on_utterance_end: Optional[Callable[[], None]] = None,
    ):
        self.api_key = config.deepgram_api_key
        self.on_transcript = on_transcript
        self.on_utterance_end = on_utterance_end
        
        self._websocket: Optional[websockets.WebSocketClientProtocol] = None
        self._is_connected = False
        self._receive_task: Optional[asyncio.Task] = None
        self._current_speaker = "Unknown"
    
    def set_current_speaker(self, speaker: str):
        """Set the current speaker for attribution."""
        self._current_speaker = speaker
    
    async def connect(self) -> bool:
        """
        Connect to Deepgram WebSocket API.
        """
        try:
            # Build URL with query parameters
            params = {
                "model": "nova-2",
                "language": config.transcription_language or "en",
                "smart_format": "true",
                "interim_results": "true",
                "endpointing": "500",  # Higher endpointing to avoid splitting sentences
                "utterance_end_ms": str(config.utterance_end_ms),
                "encoding": "linear16",
                "sample_rate": "48000",
                "channels": "1",
            }
            
            query_string = "&".join(f"{k}={v}" for k, v in params.items())
            url = f"{self.DEEPGRAM_WS_URL}?{query_string}"
            
            headers = {
                "Authorization": f"Token {self.api_key}"
            }
            
            logger.info("Connecting to Deepgram WebSocket...")
            self._websocket = await websockets.connect(url, additional_headers=headers)
            self._is_connected = True
            
            # Start receiving messages
            self._receive_task = asyncio.create_task(self._receive_loop())
            
            logger.info("Deepgram STT service connected")
            return True
            
        except Exception as e:
            logger.error(f"Error connecting to Deepgram: {e}", exc_info=True)
            return False
    
    async def _receive_loop(self):
        """Process incoming messages from Deepgram."""
        try:
            async for message in self._websocket:
                try:
                    data = json.loads(message)
                    self._handle_message(data)
                except json.JSONDecodeError:
                    logger.warning(f"Failed to parse Deepgram message: {message[:100]}")
                except Exception as e:
                    logger.error(f"Error handling Deepgram message: {e}")
        except websockets.exceptions.ConnectionClosed:
            logger.info("Deepgram WebSocket connection closed")
        except Exception as e:
            logger.error(f"Error in Deepgram receive loop: {e}", exc_info=True)
        finally:
            self._is_connected = False
    
    def _handle_message(self, data: dict):
        """Handle a parsed message from Deepgram."""
        msg_type = data.get("type", "")
        
        if msg_type == "Results":
            channel = data.get("channel", {})
            alternatives = channel.get("alternatives", [])
            
            if alternatives:
                alt = alternatives[0]
                transcript = alt.get("transcript", "").strip()
                confidence = alt.get("confidence", 0.0)
                is_final = data.get("is_final", False)
                
                if transcript:
                    result = TranscriptionResult(
                        text=transcript,
                        speaker=self._current_speaker,
                        is_final=is_final,
                        confidence=confidence,
                        timestamp=datetime.now(),
                        start_time=data.get("start", 0.0),
                        end_time=data.get("duration", 0.0) + data.get("start", 0.0)
                    )
                    
                    if self.on_transcript:
                        self.on_transcript(result)
        
        elif msg_type == "UtteranceEnd":
            if self.on_utterance_end:
                self.on_utterance_end()
        
        elif msg_type == "Metadata":
            logger.debug(f"Deepgram metadata: {data}")
        
        elif msg_type == "Error":
            logger.error(f"Deepgram error: {data}")
    
    async def send_audio(self, audio_data: bytes) -> None:
        """
        Send raw audio frame (PCM) to Deepgram.
        audio_data: Linear16 PCM bytes
        """
        if self._websocket and self._is_connected:
            try:
                await self._websocket.send(audio_data)
            except Exception as e:
                logger.error(f"Error sending audio to Deepgram: {e}")
    
    async def disconnect(self) -> None:
        """Close the WebSocket connection."""
        self._is_connected = False
        
        if self._receive_task:
            self._receive_task.cancel()
            try:
                await self._receive_task
            except asyncio.CancelledError:
                pass
        
        if self._websocket:
            try:
                # Send close frame
                await self._websocket.send(json.dumps({"type": "CloseStream"}))
                await self._websocket.close()
            except Exception:
                pass
            self._websocket = None
    
    @property
    def is_connected(self) -> bool:
        return self._is_connected
