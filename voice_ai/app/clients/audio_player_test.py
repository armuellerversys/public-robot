import time
from audio_player import AudioPlayer

player = AudioPlayer()

# Start playback (non-blocking)
player.play_wav("beep.wav")

print("Main application continues...")

# Do other work while audio is playing
for i in range(10):
    print(f"Main application: {i}")
    time.sleep(0.5)

# Check playback status
if player.is_playing():
    print("Audio is still playing")

# Stop playback if necessary
# player.stop()