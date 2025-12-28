"""
LiveKit Client Service.
Handles connection to LiveKit rooms and audio stream processing.
"""

import asyncio
from typing import Callable, Optional
from dataclasses import dataclass

from livekit import rtc, api

from ..utils.config import config
from ..utils.logger import logger


@dataclass
class AudioFrame:
    """Audio frame data."""
    data: bytes
    sample_rate: int
    channels: int
    samples_per_channel: int
    speaker: str = "Unknown"


class LiveKitClient:
    """
    LiveKit client for joining rooms and receiving audio.
    
    Features:
    - Room connection management
    - Audio track subscription
    - Participant tracking
    - Audio frame processing
    """
    
    def __init__(
        self,
        on_audio_frame: Optional[Callable[[AudioFrame], None]] = None,
        on_participant_joined: Optional[Callable[[str], None]] = None,
        on_participant_left: Optional[Callable[[str], None]] = None,
    ):
        self.url = config.livekit_url
        self.api_key = config.livekit_api_key
        self.api_secret = config.livekit_api_secret
        
        self.on_audio_frame = on_audio_frame
        self.on_participant_joined = on_participant_joined
        self.on_participant_left = on_participant_left
        
        self._room: Optional[rtc.Room] = None
        self._connected = False
        self._audio_tasks: dict[str, asyncio.Task] = {}
        
        # Store tracks for later async processing
        self._pending_tracks: asyncio.Queue = asyncio.Queue()
        self._track_processor_task: Optional[asyncio.Task] = None
        
        # Participant tracking
        self._participants: dict[str, str] = {}  # identity -> name
    
    async def connect(self, room_name: str, participant_name: str = "AI Assistant") -> bool:
        """Connect to a LiveKit room."""
        try:
            # Generate access token
            token = self._create_token(room_name, participant_name)
            
            # Create and connect to room
            self._room = rtc.Room()
            
            # Set up event handlers (synchronous callbacks that queue work)
            self._room.on("participant_connected", self._on_participant_connected)
            self._room.on("participant_disconnected", self._on_participant_disconnected)
            self._room.on("track_subscribed", self._on_track_subscribed)
            self._room.on("track_unsubscribed", self._on_track_unsubscribed)
            self._room.on("disconnected", self._on_disconnected)
            
            # Connect to room
            await self._room.connect(self.url, token)
            self._connected = True
            
            logger.info(f"Connected to room: {room_name} as {participant_name}")
            
            # Start track processor
            self._track_processor_task = asyncio.create_task(self._process_pending_tracks())
            
            # Process existing participants
            for participant in self._room.remote_participants.values():
                self._participants[participant.identity] = participant.name or participant.identity
                if self.on_participant_joined:
                    self.on_participant_joined(participant.identity)
                
                # Queue existing audio tracks
                for track_pub in participant.track_publications.values():
                    if track_pub.track and track_pub.kind == rtc.TrackKind.KIND_AUDIO:
                        self._pending_tracks.put_nowait((participant.identity, track_pub.track))
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to LiveKit: {e}")
            return False
    
    def _create_token(self, room_name: str, participant_name: str) -> str:
        """Create an access token for joining the room."""
        token = api.AccessToken(self.api_key, self.api_secret)
        token.with_identity(participant_name)
        token.with_name(participant_name)
        token.with_grants(api.VideoGrants(
            room_join=True,
            room=room_name,
            can_subscribe=True,
            can_publish=False,  # Bot doesn't publish audio
        ))
        return token.to_jwt()
    
    def _on_participant_connected(self, participant: rtc.RemoteParticipant):
        """Handle new participant joining."""
        self._participants[participant.identity] = participant.name or participant.identity
        logger.info(f"Participant joined: {participant.identity}")
        
        if self.on_participant_joined:
            self.on_participant_joined(participant.identity)
    
    def _on_participant_disconnected(self, participant: rtc.RemoteParticipant):
        """Handle participant leaving."""
        if participant.identity in self._participants:
            del self._participants[participant.identity]
        
        if participant.identity in self._audio_tasks:
            self._audio_tasks[participant.identity].cancel()
            del self._audio_tasks[participant.identity]
        
        logger.info(f"Participant left: {participant.identity}")
        
        if self.on_participant_left:
            self.on_participant_left(participant.identity)
    
    def _on_track_subscribed(
        self,
        track: rtc.Track,
        publication: rtc.RemoteTrackPublication,
        participant: rtc.RemoteParticipant,
    ):
        """Handle track subscription - queue for async processing."""
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            logger.info(f"Subscribed to audio from: {participant.identity}")
            # Queue for async processing
            self._pending_tracks.put_nowait((participant.identity, track))
    
    def _on_track_unsubscribed(
        self,
        track: rtc.Track,
        publication: rtc.RemoteTrackPublication,
        participant: rtc.RemoteParticipant,
    ):
        """Handle track unsubscription."""
        if participant.identity in self._audio_tasks:
            self._audio_tasks[participant.identity].cancel()
            del self._audio_tasks[participant.identity]
            logger.info(f"Unsubscribed from audio: {participant.identity}")
    
    def _on_disconnected(self):
        """Handle room disconnection."""
        self._connected = False
        logger.info("Disconnected from room")
    
    async def _process_pending_tracks(self):
        """Process tracks from the queue asynchronously."""
        while self._connected or not self._pending_tracks.empty():
            try:
                participant_id, track = await asyncio.wait_for(
                    self._pending_tracks.get(),
                    timeout=1.0
                )
                
                if participant_id not in self._audio_tasks:
                    self._start_audio_task(participant_id, track)
                    
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error processing track: {e}")
    
    def _start_audio_task(self, participant_id: str, track: rtc.Track):
        """Start processing audio from a track."""
        async def process_audio():
            try:
                if not isinstance(track, rtc.AudioTrack):
                    logger.warning(f"Track from {participant_id} is not an AudioTrack")
                    return
                
                logger.info(f"Creating AudioStream for {participant_id}")
                audio_stream = rtc.AudioStream(track)
                
                logger.info(f"Started audio processing for {participant_id}")
                frame_count = 0
                
                async for frame_event in audio_stream:
                    frame_count += 1
                    if frame_count == 1:
                        logger.info(f"Received FIRST audio frame from {participant_id}")
                    elif frame_count % 500 == 0:
                        logger.info(f"Received {frame_count} frames from {participant_id}")
                    
                    if self.on_audio_frame:
                        audio_frame = AudioFrame(
                            data=frame_event.frame.data.tobytes(),
                            sample_rate=frame_event.frame.sample_rate,
                            channels=frame_event.frame.num_channels,
                            samples_per_channel=frame_event.frame.samples_per_channel,
                            speaker=participant_id,
                        )
                        self.on_audio_frame(audio_frame)
            
            except asyncio.CancelledError:
                logger.info(f"Audio processing cancelled for {participant_id}")
            except Exception as e:
                logger.error(f"Error processing audio from {participant_id}: {e}", exc_info=True)
            finally:
                logger.info(f"Audio processing ended for {participant_id}")
        
        task = asyncio.create_task(process_audio())
        self._audio_tasks[participant_id] = task
    
    async def disconnect(self):
        """Disconnect from the room."""
        self._connected = False
        
        # Cancel all audio processing tasks
        for task in self._audio_tasks.values():
            task.cancel()
        self._audio_tasks.clear()
        
        # Cancel track processor
        if self._track_processor_task:
            self._track_processor_task.cancel()
            try:
                await self._track_processor_task
            except asyncio.CancelledError:
                pass
        
        if self._room:
            await self._room.disconnect()
            self._room = None
        
        self._participants.clear()
        logger.info("Disconnected from LiveKit")
    
    @property
    def is_connected(self) -> bool:
        return self._connected
    
    @property
    def participants(self) -> dict[str, str]:
        return self._participants.copy()
    
    @property
    def room_name(self) -> Optional[str]:
        return self._room.name if self._room else None
