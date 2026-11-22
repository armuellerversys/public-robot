import os
import requests
import wave
import io
import os
import numpy as np
import sounddevice as sd
from config import Config

TTS_URL = os.getenv("TTS_URL", "http://92.168.4.6:5500/synthesize")
SPEAKER_DEVICE = os.getenv("SPEAKER_DEVICE", "usb_speaker")

# The headers specify that you are sending JSON data
headers = {
    "Content-Type": "application/json"
}

logger = Config.getLogger(__name__)

class TTSClient:

    def speak(self, text):

        if not text:
            logger.info("No speech recognized.")
            return
    
        logger.info(f"--> Executing command: '{text}' to url {TTS_URL}")
    
        try:
            # 1. Request audio synthesis from phoonnx_server
            response = requests.post(
                TTS_URL,
                json={"text": text, "length_scale": 1.0, "volume": 2.0},
                headers=headers, 
                timeout=10
            )
    
            if response.status_code == 200:
                # 2. Parse WAV audio bytes using standard library wave module
                with wave.open(io.BytesIO(response.content), "rb") as wf:
                    samplerate = wf.getframerate()
                    channels = wf.getnchannels()
                    frames = wf.readframes(wf.getnframes())
                    
                    # Convert PCM int16 bytes to normalized float32 numpy array
                    audio_data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
                    if channels > 1:
                        audio_data = audio_data.reshape(-1, channels)
    
                logger.info(f"Playing response on '{SPEAKER_DEVICE}'...")
                
                # 3. Play audio synchronously and wait until playback finishes
                sd.play(audio_data, samplerate=samplerate, device=SPEAKER_DEVICE)
                sd.wait()
                
            else:
                logger.error(f"TTS server returned status code {response.status_code}: {response.text}")
    
        except Exception as e:
            logger.error(f"Failed to communicate with phoonnx_server: {e}")