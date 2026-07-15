FROM python:3.12-slim

# ffmpeg = převod na MP3, yt-dlp = stahování
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && pip install --no-cache-dir -U yt-dlp \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY app.py .

# Cloud hosting předává port přes proměnnou PORT
ENV PORT=8500
EXPOSE 8500

CMD ["python", "app.py"]
