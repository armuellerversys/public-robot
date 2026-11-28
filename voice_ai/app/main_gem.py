import os
import queue
from collections import deque
import numpy as np
import sounddevice as sd
from openwakeword.model import Model as WakeWordModel
from faster_whisper.vad import get_vad_model
from config import Config
from clients.tts_client import TTSClient
from clients.sound_client import SoundClient
from stt.whisper_stt import WhisperSTT
from commands.router import CommandRouter


# --- Configuration ---
DEVICE_NAME = os.getenv("AUDIO_DEVICE", "usb_mic")
SAMPLE_RATE = 16000
CHANNELS = 1
FRAME_SAMPLES = 1280       # 80 ms per frame (required native step for openWakeWord)
SILERO_WINDOW = 512        # 32 ms per window (required native step for Silero VAD at 16 kHz)

WAKEWORD_MODEL = os.getenv("WAKEWORD_MODEL", "/models/alexa_v0.1.onnx")
WAKEWORD_THRESHOLD = float(os.getenv("WAKEWORD_THRESHOLD", "0.5"))
SPEAKER_DEVICE = os.getenv("SPEAKER_DEVICE", "usb_speaker")

# Silero VAD & Recording Timing (1 frame = 80 ms -> 12.5 frames/sec)
VAD_SPEECH_THRESHOLD = 0.5      # Probability [0.0 - 1.0]; raise to 0.65 in noisy rooms
SILENCE_TIMEOUT_SEC = 1.0       # Stop recording after 1.0s of non-speech
MAX_COMMAND_SEC = 5.0          # Safety cap on command duration
PRE_ROLL_SEC = 0.4              # Keep 400ms before wake-word trigger completes

SILENCE_FRAMES_LIMIT = int(SILENCE_TIMEOUT_SEC * SAMPLE_RATE / FRAME_SAMPLES)
MAX_COMMAND_FRAMES = int(MAX_COMMAND_SEC * SAMPLE_RATE / FRAME_SAMPLES)
PRE_ROLL_FRAMES = int(PRE_ROLL_SEC * SAMPLE_RATE / FRAME_SAMPLES)

# --- States ---
STATE_WAKEWORD = "WAKEWORD"
STATE_RECORDING = "RECORDING"

audio_queue: queue.Queue[np.ndarray] = queue.Queue()

logger = Config.getLogger(__name__)

def audio_callback(indata: np.ndarray, frames: int, time_info, status: sd.CallbackFlags) -> None:
    """High-priority PortAudio thread: push 80 ms int16 frames into queue."""
    #logger.info(f"Audio callback: status={status}, queue size={audio_queue.qsize()}")
    if status:
        logger.warning(f"Warning Audio status warning: {status}")
    #logger.info(f"Audio callback: status={status}, queue size={audio_queue.qsize()}")
    audio_queue.put(indata[:, 0].copy())


def main() -> None:

    
    # 1. Initialize Whisper STT
    stt = WhisperSTT()
    router = CommandRouter()
    tts = TTSClient()
    soundClient = SoundClient()

    tts.speak("Hallo! ich bin dein intelligenter Assistent. Wie kann ich dir heute helfen?")

    # 2. Load faster-whisper's bundled Silero VAD ONNX model
    logger.info("Loading Silero VAD ONNX model...")
    vad_model = get_vad_model()
    logger.info("Silero VAD ready")

    # 3. Initialize openWakeWord with your downloaded ONNX model
    logger.info(f"Loading wake-word model: {WAKEWORD_MODEL}")
    oww_model = WakeWordModel(
        wakeword_models=[WAKEWORD_MODEL],
        inference_framework="onnx",
    )
    wakeword_name = list(oww_model.models.keys())[0]
    logger.info(f"Wake-word ready ({wakeword_name}, threshold={WAKEWORD_THRESHOLD})")

    state = STATE_WAKEWORD
    pre_roll_buffer: deque[np.ndarray] = deque(maxlen=PRE_ROLL_FRAMES)
    command_frames: list[np.ndarray] = []
    vad_remainder = np.array([], dtype=np.float32)
    speech_started = False
    silent_frames = 0

    with sd.InputStream(
        device=DEVICE_NAME,
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="int16",
        blocksize=FRAME_SAMPLES,
        callback=audio_callback,
    ):
        logger.info(f"\n[1/2] Listening continuously for wake word '{wakeword_name}'...")

        try:
            while True:
                frame = audio_queue.get()

                # ---------------------------------------------------------
                # STATE 1: Continuous Wake-Word Detection
                # ---------------------------------------------------------
                if state == STATE_WAKEWORD:
                    pre_roll_buffer.append(frame)
                    prediction = oww_model.predict(frame)
                    score = prediction.get(wakeword_name, 0.0)

                    if score >= WAKEWORD_THRESHOLD:
                        logger.info(f"\n[3/4] Wake word detected! (score={score:.2f}) Recording command...")
                        state = STATE_RECORDING
                        soundClient.play_wav("beep-04.wav")
                        command_frames = list(pre_roll_buffer)
                        vad_remainder = np.array([], dtype=np.float32)
                        speech_started = False
                        silent_frames = 0
                        oww_model.reset()

                # ---------------------------------------------------------
                # STATE 2: Command Recording + Silero VAD Speech Tracking
                # ---------------------------------------------------------
                elif state == STATE_RECORDING:
                    command_frames.append(frame)

                    logger.info(f"[6/7] Recording command... (frames={len(command_frames)})")

                    # Convert 1280-sample int16 frame to float32 and slice into 512-sample windows
                    frame_f32 = frame.astype(np.float32) / 32768.0
                    vad_remainder = np.concatenate((vad_remainder, frame_f32))

                    max_speech_prob = 0.0
                    while len(vad_remainder) >= SILERO_WINDOW:
                        window = vad_remainder[:SILERO_WINDOW]
                        vad_remainder = vad_remainder[SILERO_WINDOW:]
                        # faster-whisper's SileroVADModel accepts a 1D float32 array
                        probs = vad_model(window)
                        prob = float(np.max(probs))
                        if prob > max_speech_prob:
                            max_speech_prob = prob

                    logger.info(f"[6/7] Recording command... (frames={len(command_frames)}, max_speech_prob={max_speech_prob:.2f})")

                    if max_speech_prob >= VAD_SPEECH_THRESHOLD:
                        if not speech_started:
                            logger.info(f"[5/6] Speech detected (prob={max_speech_prob:.2f})...")
                            speech_started = True
                        silent_frames = 0
                    else:
                        silent_frames += 1

                    # Stop after 1.0s of non-speech (once speech started) or max timeout
                    done_speaking = speech_started and (silent_frames >= SILENCE_FRAMES_LIMIT)
                    timed_out = len(command_frames) >= MAX_COMMAND_FRAMES

                    if done_speaking or timed_out:
                        reason = "Silero VAD silence" if done_speaking else "max duration reached"
                        logger.info(f"[7/8] Stopping recording ({reason}).")

                        full_int16 = np.concatenate(command_frames)
                        audio_float32 = full_int16.astype(np.float32) / 32768.0

                        # WhisperSTT: extract text from audio using Whisper STT
                        text = stt.transcribe(audio_float32)
                        # -------------------------
                        # PROCESS command
                        # -------------------------
                        if text:
                            ## Text extracted
                            tts.speak(f"Kommando: {text}")
                            # Continue with your existing command router,
                            # vehicle/camera clients and TTS.     
                            command = router.process(text)
                            logger.info(f"[8/9] Command processed: {command}")
                            if command["intent"] != "unknown":
                                router.execute_command(
                                    command
                                )
                        else:
                            tts.speak(f"Kein Kommando empfangen")

                        # Drain stale queue frames accumulated during Whisper inference
                        while not audio_queue.empty():
                            try:
                                audio_queue.get_nowait()
                            except queue.Empty:
                                break

                        command_frames.clear()
                        pre_roll_buffer.clear()
                        vad_remainder = np.array([], dtype=np.float32)
                        oww_model.reset()
                        state = STATE_WAKEWORD
                        logger.info(f"\n[12/13] Resumed wake-word detection for '{wakeword_name}'...")

        except KeyboardInterrupt:
            logger.info("\nShutting down voice assistant.")


if __name__ == "__main__":
    main()