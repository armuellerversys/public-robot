import numpy as np
from math import gcd
import os
from scipy.signal import resample_poly
from faster_whisper import WhisperModel
from config import Config

# =============================
# WHISPER
# =============================
WHISPER_MODEL = os.getenv(
    "WHISPER_MODEL",
    "base"
)

logger = Config.getLogger(__name__)

class WhisperSTT:
    def __init__(self):
        logger.info(f"Loading Whisper model: {WHISPER_MODEL}")
        self.model = WhisperModel(
            WHISPER_MODEL,
            device="cpu",
            compute_type="int8"
        )
        logger.info("Whisper ready")

    def transcribe(self, audio, sample_rate: int = 16000):
        if isinstance(audio, bytes):
            audio = np.frombuffer(audio, dtype=np.int16)

        if audio.dtype != np.float32:
            audio = audio.astype(np.float32) / 32768.0

        if audio.ndim > 1:
            audio = audio.mean(axis=-1)

        if sample_rate != 16000:
            g = gcd(sample_rate, 16000)
            audio = resample_poly(audio, 16000 // g, sample_rate // g).astype(np.float32)

        segments, info = self.model.transcribe(
            audio,
            language="en",
            beam_size=3,
            vad_filter=True
        )

        text = " ".join(segment.text.strip() for segment in segments)
        logger.info(f"Recognized text: {text}")
        return text