import logging
import os
import queue
import sys
import threading
import sounddevice as sd
import soundfile as sf

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
    force=True,
)

logger = logging.getLogger(__name__)


class SoundClient:
    def __init__(self, base_dir="/app/clients/sound"):
        logger.info("Initializing SoundClient...")
        self.base_dir = base_dir
        self._queue = queue.Queue()
        self._state_lock = threading.Lock()
        self._current_audio = None
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

    def _worker_loop(self):
        while True:
            item = self._queue.get()
            try:
                if item is None:
                    break

                filepath, data, samplerate = item
                channels = data.shape[1] if data.ndim > 1 else 1
                duration = len(data) / samplerate

                with self._state_lock:
                    self._current_audio = data

                logger.info(f"Playing: {filepath}")
                logger.info(f"Sample rate: {samplerate} Hz")
                logger.info(f"Channels: {channels}")
                logger.info(f"Duration: {duration:.2f} seconds")

                sd.play(data, samplerate)
                sd.wait()

                logger.info(f"Playback finished: {filepath}")
            except Exception as e:
                logger.error(f"ERROR: Audio playback failed: {e}")
            finally:
                with self._state_lock:
                    self._current_audio = None
                self._queue.task_done()

    def play_wav(self, filename):
        """Queue a WAV file for non-blocking sequential playback."""
        logger.info(f"Queue file: {filename}")
        filepath = os.path.join(self.base_dir, filename)

        if not os.path.isfile(filepath):
            logger.error(f"ERROR: File not found: {filepath}")
            return

        try:
            data, samplerate = sf.read(filepath, dtype="float32")
            self._queue.put((filepath, data, samplerate))
        except Exception as e:
            logger.error(f"ERROR: Failed to read WAV file {filepath}: {e}")

    def stop(self):
        """Clear queued files and stop active playback immediately."""
        with self._state_lock:
            while True:
                try:
                    self._queue.get_nowait()
                    self._queue.task_done()
                except queue.Empty:
                    break
            sd.stop()
            self._current_audio = None

    def wait(self):
        """Block until all queued and active WAV files finish playing."""
        self._queue.join()


##
## python sound_client.py casio-watch.wav
##

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <wave_file> [<wave_file2> ...]")
        sys.exit(1)

    sound_client = SoundClient()
    for wav_file in sys.argv[1:]:
        sound_client.play_wav(wav_file)

    sound_client.wait()