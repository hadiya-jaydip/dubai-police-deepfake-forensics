FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg libsndfile1 libglib2.0-0 libgl1 && \
    rm -rf /var/lib/apt/lists/*

COPY veritrace_df/requirements.txt ./veritrace_df/requirements.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch torchvision torchaudio && \
    pip install --no-cache-dir flask flask-cors gunicorn certifi numpy pillow opencv-python-headless reportlab transformers timm safetensors huggingface-hub soundfile scipy yt-dlp peft einops boto3

COPY veritrace_df ./veritrace_df
COPY third_party/aasist ./third_party/aasist

ENV PORT=7860
ENV HF_HOME=/tmp/hf_cache
EXPOSE 7860

CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT:-7860} --workers 1 --threads 4 --timeout 120 veritrace_df.api.app:app"]
