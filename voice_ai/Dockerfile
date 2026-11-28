FROM python:3.12-slim

WORKDIR /app

# System audio libraries for ALSA and PortAudio (sounddevice)
RUN apt-get update && apt-get install -y --no-install-recommends \
    alsa-utils \
    libasound2 \
    libasound2-dev \
    portaudio19-dev \
    ffmpeg \
    iputils-ping \
    curl \
    nano \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir --upgrade pip

COPY requirements.txt .

# Core STT, ONNX runtime, audio capture, and openWakeWord dependencies
RUN pip install --no-cache-dir \
    faster-whisper \
    sounddevice \
    soundfile \
    numpy \
    requests \
    onnxruntime \
    scipy \
    scikit-learn \
    tqdm
    

# Install openwakeword without heavy TFLite/PyTorch dependencies
RUN pip install --no-cache-dir --no-deps "openwakeword==0.6.0"

# Pre-download melspectrogram.onnx & embedding_model.onnx so the container works offline
RUN python3 -c "import openwakeword; openwakeword.utils.download_models(model_names=[])"

RUN pip install --no-cache-dir -r requirements.txt

COPY app/ /app/

CMD ["python", "main_gem.py"]