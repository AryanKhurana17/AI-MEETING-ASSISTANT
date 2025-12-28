#!/usr/bin/env python3
"""
Real-Time AI Meeting Assistant
Main entry point for the application.

Usage:
    python main.py [--room ROOM_NAME] [--name BOT_NAME]

Example:
    python main.py --room my-meeting --name "AI Assistant"
"""

import argparse
import asyncio
import signal
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from src.core.agent import MeetingAgent
from src.ui.cli import MeetingCLI
from src.utils.logger import logger, console
from src.utils.config import config


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Real-Time AI Meeting Assistant",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                          # Join default room
  python main.py --room my-meeting        # Join specific room
  python main.py --room meeting --name Bot # Custom bot name
        """
    )
    
    parser.add_argument(
        "--room", "-r",
        default="meeting-room",
        help="LiveKit room name to join (default: meeting-room)"
    )
    
    parser.add_argument(
        "--name", "-n",
        default="AI Meeting Assistant",
        help="Bot participant name (default: AI Meeting Assistant)"
    )
    
    parser.add_argument(
        "--no-cli",
        action="store_true",
        help="Run without interactive CLI (headless mode)"
    )
    
    return parser.parse_args()


async def main() -> int:
    """Main entry point."""
    args = parse_args()
    
    # Validate configuration
    if not config.livekit_url:
        console.print("LIVEKIT_URL not set. Please configure your .env file.", style="bold red")
        return 1
    
    if not config.deepgram_api_key:
        console.print("DEEPGRAM_API_KEY not set. Please configure your .env file.", style="bold red")
        return 1
    
    if not config.groq_api_key:
        console.print("GROQ_API_KEY not set. Please configure your .env file.", style="bold red")
        return 1
    
    # Create the meeting agent
    agent = MeetingAgent(room_name=args.room)
    
    # Handle shutdown gracefully
    shutdown_event = asyncio.Event()
    
    def signal_handler():
        console.print("\nShutdown signal received...", style="yellow")
        shutdown_event.set()
    
    # Register signal handlers
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, signal_handler)
    
    try:
        # Start the agent
        if not await agent.start(participant_name=args.name):
            console.print("Failed to start the meeting assistant.", style="bold red")
            return 1
        
        if args.no_cli:
            # Headless mode - just wait for shutdown
            console.print(f"Running in headless mode for room: {args.room}")
            console.print("Press Ctrl+C to exit...")
            await shutdown_event.wait()
        else:
            # Interactive CLI mode
            cli = MeetingCLI(agent)
            
            # Run CLI in parallel with shutdown monitoring
            cli_task = asyncio.create_task(cli.run())
            shutdown_task = asyncio.create_task(shutdown_event.wait())
            
            done, pending = await asyncio.wait(
                [cli_task, shutdown_task],
                return_when=asyncio.FIRST_COMPLETED
            )
            
            # Cancel pending tasks
            for task in pending:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        
        return 0
        
    except Exception as e:
        console.print(f"Error: {e}", style="bold red")
        logger.exception("Unhandled exception")
        return 1
        
    finally:
        # Clean shutdown
        await agent.stop()


def run():
    """Entry point for the application."""
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        console.print("\nGoodbye!", style="yellow")
        sys.exit(0)


if __name__ == "__main__":
    run()
