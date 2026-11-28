import io
import os
import threading
import wave

import numpy as np
import requests
import sounddevice as sd

from config import Config

TTS_URL = os.getenv("TTS_URL", "http://92.168.4.6:5500/synthesize")
SPEAKER_DEVICE = os.getenv("SPEAKER_DEVICE", "usb_speaker")

headers = {
    "Content-Type": "application/json"
}

logger = Config.getLogger(__name__)


class TTSClient:
    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None

    def speak(self, text):
        if not text:
            logger.info("No speech recognized.")
            return

        thread = threading.Thread(
            target=self._speak_worker,
            args=(text,),
            daemon=True,
        )
        self._thread = thread
        thread.start()

    def stop(self):
        with self._lock:
            sd.stop()

    def _speak_worker(self, text):
        logger.info(f"--> Executing command: '{text}' to url {TTS_URL}")

        try:
            response = requests.post(
                TTS_URL,
                json={"text": text, "length_scale": 1.0, "volume": 2.0},
                headers=headers,
                timeout=10,
            )

            if response.status_code == 200:
                with wave.open(io.BytesIO(response.content), "rb") as wf:
                    samplerate = wf.getframerate()
                    channels = wf.getnchannels()
                    frames = wf.readframes(wf.getnframes())

                    audio_data = (
                        np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
                    )
                    if channels > 1:
                        audio_data = audio_data.reshape(-1, channels)

                logger.info(f"Playing response on '{SPEAKER_DEVICE}'...")
                with self._lock:
                    sd.play(audio_data, samplerate=samplerate, device=SPEAKER_DEVICE)
            else:
                logger.error(
                    f"TTS server returned status code {response.status_code}: {response.text}"
                )

        except Exception as e:
            logger.error(f"Failed to communicate with phoonnx_server: {e}")