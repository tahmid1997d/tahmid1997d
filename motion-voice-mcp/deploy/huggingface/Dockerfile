FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-core fonts-noto-color-emoji \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 user
WORKDIR /home/user/app
COPY --chown=user . .
RUN pip install --no-cache-dir .

USER user
ENV MOTIONVOICE_OUTPUT=/tmp/motionvoice \
    MOTIONVOICE_FONT=/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf \
    MOTIONVOICE_WORKERS=2 \
    PORT=7860
EXPOSE 7860
CMD ["motion-voice-mcp", "--cloud", "--host", "0.0.0.0", "--port", "7860"]
