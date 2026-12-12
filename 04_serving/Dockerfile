# Build from 04_serving:  docker build -t bike-api:1 04_serving
FROM python:3.12-slim

WORKDIR /app

# Dependencies first: this layer is cached until requirements-image.txt changes.
COPY requirements-image.txt .
RUN pip install --no-cache-dir -r requirements-image.txt

# Code and model last: these change most often.
COPY serve.py .
COPY model ./model

ENV MODEL_DIR=/app/model
EXPOSE 8000
CMD ["uvicorn", "serve:app", "--host", "0.0.0.0", "--port", "8000"]
