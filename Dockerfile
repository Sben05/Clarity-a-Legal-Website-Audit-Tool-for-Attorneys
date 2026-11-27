FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY app.py evaluate.py ./
COPY redflag/ redflag/
COPY static/ static/
COPY testbed/ testbed/
COPY demo-site/dist/ demo-site/dist/
ENV HOST=0.0.0.0 PORT=8765 PYTHONUNBUFFERED=1 CLARITY_DATA_DIR=/data CLARITY_DEMO_ONLY=1 CLARITY_LOCK_SETTINGS=1
EXPOSE 8765
CMD ["python3", "app.py", "--no-browser"]
