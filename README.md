# Real-Time AI Meeting Assistant

**[ View Logs, Diagrams & Demos (Google Drive)](https://drive.google.com/drive/folders/1Of0Omq7uhqtEpbbbG_NI-fbzgQXTP1Hf?usp=sharing)**

A modular, scalable AI-powered meeting assistant that joins LiveKit meetings, transcribes conversations in real-time with speaker diarization, and provides intelligent insights using LLMs.

## Features

### Core Features
- Join LiveKit meeting rooms as a bot participant
- Real-time audio transcription using Deepgram
- AI-powered meeting insights using Groq (Llama 3)
- Live evolving summaries
- Answer contextual questions during meetings

### Bonus Features
- **Speaker Diarization**: Identify and label different speakers
- **Interruption Handling**: Detect and handle overlapping speech
- **Memory Management**: Sliding window + summarization for long meetings
- **Latency Optimization**: Async processing with streaming responses
- **Interactive CLI**: Command-line interface for real-time interaction

## Architecture

```
meeting-assistant/
├── src/
│   ├── core/                 # Core business logic
│   │   ├── agent.py          # Main meeting agent orchestrator
│   │   ├── transcriber.py    # Audio-to-text with diarization
│   │   └── intelligence.py   # LLM reasoning engine
│   ├── services/             # External service integrations
│   │   ├── livekit_client.py # LiveKit connection handler
│   │   ├── deepgram_stt.py   # Deepgram STT service
│   │   └── groq_llm.py       # Groq LLM service
│   ├── utils/                # Utility modules
│   │   ├── memory.py         # Memory management for long meetings
│   │   ├── config.py         # Configuration management
│   │   └── logger.py         # Logging utilities
│   └── ui/                   # User interface
│       └── cli.py            # Interactive CLI
├── config/
│   └── settings.yaml         # Application settings
├── main.py                   # Application entry point
├── requirements.txt          # Python dependencies
├── .env                      # Environment variables
├── logs/                     # Log files
├── README.md                 # Project documentation
├── tests/                    # Test files
├── venv/                     # Virtual environment
```

## Prerequisites

- Python 3.10+
- LiveKit Cloud account (or self-hosted LiveKit server)
- Deepgram API key (free tier available)
- Groq API key (free tier available)

## Quick Start

### 1. Clone and Install

```bash
cd meeting-assistant
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Get API Keys

#### Deepgram (Speech-to-Text)
1. Go to [https://console.deepgram.com/signup](https://console.deepgram.com/signup)
2. Sign up for a free account
3. Navigate to API Keys → Create Key
4. Copy your API key

#### Groq (LLM)
1. Go to [https://console.groq.com/](https://console.groq.com/)
2. Sign up / Log in
3. Navigate to API Keys → Create API Key
4. Copy your API key

#### LiveKit
1. Go to [https://cloud.livekit.io/](https://cloud.livekit.io/)
2. Sign up for a free account
3. Create a new project
4. Go to Settings → Keys → Add new key
5. Copy your API Key and API Secret
6. Note your WebSocket URL (e.g., `wss://your-project.livekit.cloud`)

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 4. Run the Assistant

```bash
# Start the meeting assistant
python main.py

# Or with a specific room
python main.py --room my-meeting-room
```

## Key Assumptions

1.  **Connectivity**: Users have stable internet connections for WebSocket streams.
2.  **Environment**: The host environment has Python 3.10+ and necessary build tools.
3.  **API Limits**: Free tier limits for Groq and Deepgram are sufficient for testing.
4.  **Audio Quality**: Participants have reasonable microphones; extreme background noise may affect transcription.
5.  **Room access**: The bot has permission to join the target LiveKit room.

## Current Limitations & Future Improvements

### Known Limitations
- **Diarization**: Accuracy depends heavily on Deepgram's model and audio clarity.
- **Context Window**: Very long meetings rely on summary compression, potentially losing fine details.
- **Latency**: Network latency impacts the "real-time" feel of responses.

### What would you improve with more time?
- **Web Dashboard**: A visual UI to see live transcripts and insights alongside the video call.
- **Enhanced Memory**: Vector database integration (e.g., Pinecone/Chroma) for semantic search over long meetings.
- **Action Integrations**: Automatically creating Jira tickets or Calendar events from meeting decisions.
- **Local LLM Support**: Option to run models like Llama 3 locally for privacy.

## Usage

### CLI Commands (During Meeting)

| Command | Description |
|---------|-------------|
| `/summary` | Get current meeting summary |
| `/topics` | Show topics currently being discussed |
| `/decisions` | List decisions made so far |
| `/ask <question>` | Ask a question about the meeting |
| `/speakers` | Show speaker participation statistics |
| `/export` | Export transcript and summary to file |
| `/transcript` | Show recent transcript |
| `/help` | Show available commands |
| `/quit` | Exit the assistant |

## Configuration

Edit `config/settings.yaml` to customize:

```yaml
meeting:
  summary_interval_seconds: 30
  max_context_tokens: 4000

transcription:
  language: en
  enable_diarization: true
  interim_results: true

memory:
  window_size_minutes: 10
  enable_summarization: true
```


