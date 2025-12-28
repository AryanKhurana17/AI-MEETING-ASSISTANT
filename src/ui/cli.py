"""
Interactive CLI for the Meeting Assistant.
Provides commands for querying and controlling the assistant during meetings.
"""

import asyncio
import sys
from typing import Optional

from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich.markdown import Markdown
from rich.live import Live
from rich.spinner import Spinner
from rich.table import Table

from ..core.agent import MeetingAgent


console = Console()


class MeetingCLI:
    """
    Interactive command-line interface for the meeting assistant.
    
    Commands:
    - /summary - Get current meeting summary
    - /topics - Show topics being discussed
    - /decisions - List decisions made
    - /ask <question> - Ask a question about the meeting
    - /speakers - Show speaker statistics
    - /export - Export transcript and summary
    - /help - Show available commands
    - /quit - Exit the assistant
    """
    
    COMMANDS = {
        "/summary": "Get current meeting summary",
        "/topics": "Show topics currently being discussed",
        "/decisions": "List decisions made so far",
        "/ask": "Ask a question about the meeting (e.g., /ask What was decided about the budget?)",
        "/speakers": "Show speaker participation statistics",
        "/export": "Export transcript and summary to file",
        "/transcript": "Show recent transcript",
        "/help": "Show this help message",
        "/quit": "Exit the meeting assistant",
    }
    
    def __init__(self, agent: MeetingAgent):
        self.agent = agent
        self._running = False
    
    def show_banner(self) -> None:
        """Display the welcome banner."""
        banner = """
╔══════════════════════════════════════════════════════════════╗
║                 AI Meeting Assistant                         ║ 
║                                                              ║
║  Real-time transcription and AI-powered insights             ║
║  Type /help for available commands                           ║
╚══════════════════════════════════════════════════════════════╝
        """
        console.print(banner, style="bold cyan")
    
    def show_help(self) -> None:
        """Display help information."""
        table = Table(title="Available Commands", show_header=True)
        table.add_column("Command", style="cyan", width=20)
        table.add_column("Description", style="white")
        
        for cmd, desc in self.COMMANDS.items():
            table.add_row(cmd, desc)
        
        console.print(table)
    
    async def handle_command(self, command: str) -> bool:
        """
        Handle a user command.
        Returns False if should exit, True otherwise.
        """
        command = command.strip()
        
        if not command:
            return True
        
        # Parse command
        parts = command.split(maxsplit=1)
        cmd = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""
        
        if cmd == "/quit" or cmd == "/exit":
            console.print("\nGoodbye! Meeting summary exported.", style="bold yellow")
            return False
        
        elif cmd == "/help":
            self.show_help()
        
        elif cmd == "/summary":
            with console.status("[bold cyan]Generating summary..."):
                summary = await self.agent.get_summary()
            console.print(Panel(
                Markdown(summary),
                title="Meeting Summary",
                border_style="blue"
            ))
        
        elif cmd == "/topics":
            with console.status("[bold cyan]Analyzing topics..."):
                topics = await self.agent.get_topics()
            console.print(Panel(
                Markdown(topics),
                title="Current Topics",
                border_style="green"
            ))
        
        elif cmd == "/decisions":
            with console.status("[bold cyan]Extracting decisions..."):
                decisions = await self.agent.get_decisions()
            console.print(Panel(
                Markdown(decisions),
                title=" Decisions Made",
                border_style="yellow"
            ))
        
        elif cmd == "/ask":
            if not args:
                console.print("Please provide a question. Example: /ask What was discussed about the timeline?", style="red")
            else:
                console.print(f"\nQuestion: {args}\n", style="bold")
                
                # Stream the response
                console.print("Assistant: ", end="")
                async for chunk in self.agent.ask_streaming(args):
                    console.print(chunk, end="")
                console.print("\n")
        
        elif cmd == "/speakers":
            stats = self.agent.get_speaker_stats()
            console.print(Panel(
                Markdown(stats),
                title="Speaker Statistics",
                border_style="magenta"
            ))
        
        elif cmd == "/transcript":
            transcript = self.agent.get_transcript()
            if transcript:
                console.print(Panel(
                    transcript[-2000:] if len(transcript) > 2000 else transcript,  # Last 2000 chars
                    title="Recent Transcript",
                    border_style="white"
                ))
            else:
                console.print("No transcript recorded yet.", style="dim")
        
        elif cmd == "/export":
            filepath = self.agent.export()
            console.print(f"Exported to: {filepath}", style="bold green")
        
        else:
            console.print(f"Unknown command: {cmd}. Type /help for available commands.", style="yellow")
        
        return True
    
    async def run(self) -> None:
        """Run the interactive CLI loop."""
        self._running = True
        self.show_banner()
        
        console.print(f"Connected to room: [bold]{self.agent.room_name}[/bold]")
        console.print("Listening for audio and transcribing...\n", style="dim")
        
        try:
            while self._running:
                try:
                    console.print("\n[cyan]Commands:[/cyan] /summary | /topics | /decisions | /ask <question> | /quit")
                    # Use asyncio-compatible input
                    command = await asyncio.get_event_loop().run_in_executor(
                        None, 
                        lambda: Prompt.ask("\n[bold cyan]>[/bold cyan]")
                    )
                    
                    should_continue = await self.handle_command(command)
                    if not should_continue:
                        self._running = False
                        break
                        
                except (KeyboardInterrupt, EOFError):
                    console.print("\n\nInterrupted. Exiting...", style="yellow")
                    self._running = False
                    break
                    
        except Exception as e:
            console.print(f"\nError: {e}", style="red")
        
        finally:
            # Export before exiting
            try:
                self.agent.export()
            except Exception:
                pass
    
    def stop(self) -> None:
        """Stop the CLI loop."""
        self._running = False
