#!/usr/bin/env python3
"""
Demo script for the Meeting Assistant.
Simulates a realistic 5-minute meeting with timing, pauses, and interruptions.
"""

import asyncio
import sys
import random
from pathlib import Path
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt
from rich.live import Live
from rich.spinner import Spinner

from src.services.groq_llm import GroqLLMService
from src.utils.memory import MemoryManager
from src.utils.logger import MeetingLogger
from src.utils.config import config


console = Console()

# Transcript format: (Speaker, Text, Optional: Pause_After_Seconds)
# If Speaker is "SYSTEM", it simulates a pause/event.
DEMO_TRANSCRIPT = [
    ("Alice", "Alright everyone, thanks for joining. Let's get started with the architecture review for the new real-time notification system.", 1.0),
    ("Bob", "I'm here. I have the diagrams ready if we need them.", 0.5),
    ("Carol", "Joining now. Sorry I'm late, had connection issues.", 0.5),
    ("Alice", "No worries, Carol. We were just kicking off.", 0.2),
    
    ("Alice", "So, the main goal today is to decide whether we stick with polling or migrate to WebSockets for the notification service.", 1.5),
    ("Bob", "I firmly believe WebSockets are the way to go. The latency requirements are under 200ms, and polling just won't cut it without hammering the DB.", 0.0), # Interruption
    ("David", "But Bob, consider the connection state management. WebSockets require stateful servers. Scaling that is harder than stateless polling.", 1.0),
    
    ("Eve", "I agree with David. We have 5 million simultaneous users. Maintaining 5M socket connections is going to be expensive memory-wise.", 1.0),
    ("Bob", "Not if we use a managed gateway or something like API Gateway. We offload the connection holding.", 0.5),
    ("Alice", "That's a valid point. What's the cost difference?", 2.0),
    
    ("SYSTEM", "[Silence while checking cost estimates...]", 2.0),
    
    ("Eve", "Looping up the pricing now... okay, for 5M concurrents, managed WebSocket API is about $3k/month. Polling at 1-second intervals would trigger billions of requests.", 0.5),
    ("Eve", "Actually, the polling cost for Lambda invocations would be astronomically higher. Like $15k+ if my math is right.", 1.5),
    ("David", "Wait, really? That much difference?", 0.5),
    ("Eve", "Yeah, the sheer request volume kills us on API Gateway REST pricing versus the connection minute pricing for Sockets.", 1.0),
    
    ("Alice", "Okay, so cost-wise WebSockets afford us better margins. What about reliability?", 1.0),
    ("Carol", "We used WebSockets in the chat module. We had issues with disconnects on mobile networks.", 0.5),
    ("Bob", "That's because we didn't implement a proper reconnection backoff strategy. We just spammed retries.", 0.2), # Quick response
    ("Carol", "True. But it still requires client-side complexity. SDK updates for iOS and Android.", 1.0),
    
    ("David", "I can handle the backend scaling if we go with Go or Elixir for the socket servers. Node.js might struggle with the event loop at that scale.", 1.5),
    ("Alice", "Let's pause on the language choice. The decision right now is Protocol.", 1.0),
    ("Alice", "It sounds like: \n1. Polling is too expensive.\n2. WebSockets are cheaper but more complex.\n3. Server-Sent Events (SSE) is another option. Did we look at that?", 2.0),
    
    ("Bob", "SSE is one-way only. The requirements say we need bi-directional for read receipts.", 0.5),
    ("Eve", "Actually, read receipts could be a separate REST call. Notifications are strictly server-to-client.", 0.5),
    ("Bob", "Oh, right. Good point.", 2.0), # Thinking
    
    ("Alice", "If SSE works, it's over HTTP, simpler through firewalls, and easier to load balance than WebSockets.", 1.0),
    ("David", "But SSE keeps a connection open too. So the stateful issue remains.", 0.5),
    ("Alice", "Correct, but it reconnections automatically in most browsers.", 1.0),
    
    ("Carol", "I vote for SSE. It's lighter for mobile battery life than a full socket heartbeat.", 0.5),
    ("Alice", "Okay, let's take a straw poll.", 1.0),
    ("Bob", "I'm okay with SSE if it supports the throughput.", 0.5),
    ("David", "SSE is fine by me. Easier to debug.", 0.5),
    ("Eve", "SSE (+1).", 0.2),
    
    ("Alice", "DECISION: We will use Server-Sent Events (SSE) for the notification stream, not WebSockets or Polling.", 2.0),
    ("Alice", "Next topic: Retry logic.", 1.0),
    
    ("Bob", "We need exponential backoff. Start at 500ms, cap at 30 seconds.", 0.5),
    ("Carol", "And jitter. Don't forget jitter or we'll thunder-herd the server.", 0.5),
    ("Alice", "Noted. Carol, can you own the client-side spec for that?", 0.5),
    ("Carol", "Sure. ACTION ITEM: Carol to write reconnection spec with jitter by Friday.", 1.0),
    
    ("Alice", "Great. Moving on to database. DynamoDB vs Postgres.", 1.0),
    ("David", "For notifications? Typically standard ephemeral data.", 0.5),
    ("Eve", "We need 30-day history though.", 0.5),
    ("David", "Postgres for relational queries is better if we want complex filtering.", 0.5),
    ("Bob", "Dynamo is cheaper for massive write throughput. We expect 50k writes/second during peak.", 1.0),
    ("David", "50k? That changes things. Postgres will choke without sharding.", 0.5),
    ("Alice", "Agreed. Let's go NoSQL for the raw event store.", 1.0),
    ("Alice", "DECISION: Use DynamoDB for notification event storage.", 1.5),
    
    ("Alice", "Okay, last item. Who is building the POC?", 1.0),
    ("Bob", "I can start the backend service.", 0.5),
    ("David", "I'll help with the infra Terraform.", 0.5),
    ("Alice", "Perfect. \nACTION ITEM: Bob and David to deliver Notification POC by next sprint planning.", 1.0),
    
    ("Alice", "Thanks everyone. Good session.", 0.5),
    ("All", "Thanks!", 0.0)
]


async def simulate_typing_delay(text: str):
    """Simulate realistic reading/speaking time."""
    words = len(text.split())
    # Average speaking rate ~150 wpm = 2.5 words/sec -> 0.4 sec/word
    # We speed it up slightly for demo purposes to 0.25 sec/word
    delay = words * 0.25
    # Cap very long pauses
    delay = min(delay, 4.0)
    # Minimum delay for short phrases
    delay = max(delay, 1.0)
    
    await asyncio.sleep(delay)


async def run_demo():
    """Run a demonstration of the meeting assistant."""
    console.print(Panel.fit(
        "[bold cyan] Meeting Assistant Demo[/bold cyan]\n\n"
        "This demo simulates a realistic team meeting.\n"
        "No LiveKit connection required.",
        border_style="cyan"
    ))
    
    # Check for Groq API key
    if not config.groq_api_key:
        console.print(" GROQ_API_KEY not set. Please configure your .env file.", style="bold red")
        return
    
    # Initialize components
    memory = MemoryManager(window_size_minutes=30)
    logger = MeetingLogger("demo-meeting")
    llm = GroqLLMService()
    
    await llm.initialize()
    
    console.print("\n[bold]Started meeting simulation...[/bold]\n")
    
    # Background task to run simulation while allowing interaction
    simulation_task = asyncio.create_task(run_simulation(memory, logger))
    
    # Interactive loop
    while not simulation_task.done():
        # We need a non-blocking input method or just intermittent prompts
        # Since standard input blocks, we'll just run simulation to completion 
        # but allow user to ctrl+c to enter interactive mode if they want?
        # Actually better: Just run simulation and print, then enter interactive mode at the end
        # OR interspersed commands? Interspersed is hard without complex input handling.
        await asyncio.sleep(0.1)
    
    await simulation_task
    
    console.print("\n" + "="*60 + "\n")
    console.print("[bold green]Meeting simulation ended[/bold green]")
    console.print("[bold]Now you can interact with the AI assistant[/bold]\n")
    
    # Interactive loop
    while True:
        console.print("\n[cyan]Commands:[/cyan] /summary | /topics | /decisions | /ask <question> | /quit")
        
        try:
            command = await asyncio.get_event_loop().run_in_executor(
                None, 
                lambda: Prompt.ask("\n[bold cyan]>[/bold cyan]")
            )
            command = command.strip().lower()
            
            if command in ["/quit", "/exit"]:
                break
            
            context = memory.get_context_for_llm()
            
            if command == "/summary":
                with console.status("[bold cyan]Generating summary..."):
                    summary = await llm.summarize_meeting(context)
                console.print(Panel(Markdown(summary), title="Meeting Summary", border_style="blue"))
            
            elif command == "/topics":
                with console.status("[bold cyan]Analyzing topics..."):
                    topics = await llm.get_current_topics(context)
                console.print(Panel(Markdown(topics), title=" Topics Discussed", border_style="green"))
            
            elif command == "/decisions":
                with console.status("[bold cyan]Extracting decisions..."):
                    decisions = await llm.get_decisions(context)
                console.print(Panel(Markdown(decisions), title=" Decisions Made", border_style="yellow"))
            
            elif command.startswith("/ask "):
                question = command[5:]
                with console.status("[bold cyan]Thinking..."):
                    answer = await llm.answer_question(question, context)
                console.print(Panel(Markdown(answer), title="Answer", border_style="magenta"))
            
            else:
                console.print(" Unknown command.")
                
        except (KeyboardInterrupt, EOFError):
            break

    console.print("\n Goodbye!")


async def run_simulation(memory, logger):
    """Run the transcript simulation."""
    for item in DEMO_TRANSCRIPT:
        speaker = item[0]
        text = item[1]
        pause = item[2] if len(item) > 2 else 0.5
        
        if speaker == "SYSTEM":
            console.print(f"[dim i]{text}[/dim i]")
            await asyncio.sleep(pause)
            continue
            
        # Simulate speaking time
        with Live(Spinner("dots", text=f"{speaker} is speaking..."), refresh_per_second=10, transient=True):
            await simulate_typing_delay(text)
        
        # Log and print
        memory.add_entry(speaker, text)
        logger.log_transcript(speaker, text)
        
        # Pause before next turn
        if pause > 0:
            await asyncio.sleep(pause)


if __name__ == "__main__":
    try:
        asyncio.run(run_demo())
    except KeyboardInterrupt:
        pass
