import asyncio
import websockets
import sys
import os
import time
import argparse

# Configuration
# Note: Port 8001 is from settings.py. Change if you configured differently.
SERVER_URL = "ws://localhost:8001/ws/session/test_session_manual_01"
FILE_PATH = "audio_2.mp3"  # Place an mp3 file here to test real transcription

async def send_audio(token=None):
    url = SERVER_URL
    if token:
        url = f"{SERVER_URL}?token={token}"
        
    print(f"Connecting to {url}...")
    try:
        async with websockets.connect(SERVER_URL) as websocket:
            print("Connected! Connection ID established.")
            
            if os.path.exists(FILE_PATH):
                print(f"Sending content of {FILE_PATH}...")
                chunk_size = 8192 # 8KB chunks
                total_bytes = 0
                
                with open(FILE_PATH, 'rb') as f:
                    while True:
                        data = f.read(chunk_size)
                        if not data:
                            break
                        await websocket.send(data)
                        total_bytes += len(data)
                        # Simulate real-time streaming delay (optional, but good for testing)
                        # Remove sleep for faster upload
                        await asyncio.sleep(0.05) 
                        sys.stdout.write(f"\rSent {total_bytes} bytes...")
                        sys.stdout.flush()
                print("\nFile sent completely.")
            else:
                print(f"WARNING: '{FILE_PATH}' not found.")
                print("Sending dummy silence bytes to verify connection and pipeline trigger.")
                print("Note: Transcription will likely fail or return empty for silence.")
                
                # Send 3 seconds of dummy silence (approx for 16khz mono 16bit, but this is just raw zeros)
                # 3 * 16000 * 2 = 96000 bytes
                dummy_chunk = b'\x00' * 4096
                for _ in range(20):
                    await websocket.send(dummy_chunk)
                    await asyncio.sleep(0.1)
                print("Dummy data sent.")

            print("Closing connection to trigger processing pipeline...")
            # The context manager exit closes the socket
            
        print("Connection closed. Check server logs for pipeline execution.")
            
    except ConnectionRefusedError:
        print(f"Error: Could not connect to {SERVER_URL}.")
        print("Make sure the backend is running (python main.py)")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    # Check if websockets is installed
    try:
        import websockets
    except ImportError:
        print("Error: 'websockets' library is required.")
        print("Run: pip install websockets")
        sys.exit(1)

    try:
        parser = argparse.ArgumentParser(description="Test Client for Speechbrain API")
        parser.add_argument("--token", type=str, help="Firebase ID Token for authentication", default=None)
        args = parser.parse_args()
        
        asyncio.run(send_audio(args.token))
    except KeyboardInterrupt:
        print("\nTest stopped by user.")
