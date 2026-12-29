FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg libsndfile1 libglib2.0-0 libgl1 && \
    rm -rf /var/lib/apt/lists/*

COPY veritrace_df/requirements.txt ./veritrace_df/requirements.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch torchvision torchaudio && \
    pip install --no-cache-dir flask flask-cors numpy pillow opencv-python-headless reportlab transformers timm safetensors huggingface-hub soundfile scipy

COPY veritrace_df ./veritrace_df
COPY third_party/aasist ./third_party/aasist

EXPOSE 5000
CMD ["python", "-m", "veritrace_df.api.app"]
