FROM ghcr.io/home-assistant/base-debian:bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-dev \
    gcc \
    swig \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --break-system-packages \
    lgpio \
    rpi-lgpio \
    spidev \
    Pillow \
    numpy \
    psutil

COPY tft_stats.py /tft_stats.py

CMD ["python3", "-u", "/tft_stats.py"]
