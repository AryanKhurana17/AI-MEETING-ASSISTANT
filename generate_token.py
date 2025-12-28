"""
Script to generate LiveKit access tokens.
Usage: python generate_token.py [--room room_name] [--identity user_name]
"""

import os
import argparse
from dotenv import load_dotenv
from livekit.api import AccessToken, VideoGrants

# Load env vars
load_dotenv()

def generate_token(room_name: str, identity: str) -> str:
    api_key = os.getenv("LIVEKIT_API_KEY")
    api_secret = os.getenv("LIVEKIT_API_SECRET")

    if not api_key or not api_secret:
        raise ValueError("LIVEKIT_API_KEY and LIVEKIT_API_SECRET must be set in .env")

    grant = VideoGrants(
        room_join=True,
        room=room_name,
        can_publish=True,
        can_subscribe=True
    )

    token = AccessToken(api_key, api_secret) \
        .with_identity(identity) \
        .with_name(identity) \
        .with_grants(grant) \
        .to_jwt()

    return token

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate LiveKit Access Token")
    parser.add_argument("--room", type=str, default="test-room", help="Room name")
    parser.add_argument("--identity", type=str, default="AdminUser", help="User identity")
    
    args = parser.parse_args()
    
    try:
        token = generate_token(args.room, args.identity)
        print(f"\n✅ Token for user '{args.identity}' in room '{args.room}':\n")
        print(token)
        print("\nCopy the long string above and paste it into the 'Token' field.\n")
    except Exception as e:
        print(f"Error: {e}")
