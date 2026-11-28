
import sounddevice as sd
import soundfile as sf
import threading
import os
import sys


class AudioPlayer:
    def __init__(self, base_dir="/app/clients/sound"):
        self.stream = None
        self.base_dir = base_dir
        self.file = None
        self.playing = False
        self.finished = threading.Event()
        self.lock = threading.Lock()

    def play_wav(self, filename):
        """Start WAV playback without blocking."""
        filepath = os.path.join(self.base_dir, filename)
        if not os.path.isfile(filepath):
            raise FileNotFoundError(filepath)

        # Stop any previous playback
        self.stop()

        self.file = sf.SoundFile(filepath)

        samplerate = self.file.samplerate
        channels = self.file.channels

        self.finished.clear()
        self.playing = True

        print(f"Playing: {filepath}")
        print(f"Sample rate: {samplerate} Hz")
        print(f"Channels: {channels}")

        self.stream = sd.OutputStream(
            samplerate=samplerate,
            channels=channels,
            dtype="float32",
            callback=self._callback
        )

        self.stream.start()

    def _callback(self, outdata, frames, time, status):
        """PortAudio playback callback."""

        if status:
            print(f"Audio status: {status}")

        data = self.file.read(frames, dtype="float32")

        # Ensure correct dimensions for mono and stereo
        if data.ndim == 1:
            data = data.reshape(-1, 1)

        # Copy available audio data
        valid_frames = len(data)

        outdata[:valid_frames] = data

        # Fill remaining frames with silence
        if valid_frames < frames:
            outdata[valid_frames:] = 0
            raise sd.CallbackStop
    
    def stop(self):
        """Stop playback immediately."""

        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None

        if self.file is not None:
            self.file.close()
            self.file = None

        self.playing = False
        self.finished.set()

    def is_playing(self):
        """Return current playback status."""

        return self.stream is not None and self.stream.active

    def wait(self):
        """Wait for playback completion."""

        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None

        if self.file is not None:
            self.file.close()
            self.file = None

        self.playing = False
        self.finished.set()

##
## python sound_client.py casio-watch.wav
##

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <wave_file> [<wave_file2> ...]")
        sys.exit(1)

    sound_client = AudioPlayer()
    for wav_file in sys.argv[1:]:
        sound_client.play_wav(wav_file)