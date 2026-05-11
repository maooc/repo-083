FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN git init && \
    git config user.email "docker@local.dev" && \
    git config user.name "Docker" && \
    git add -A && \
    git commit -m "Initial baseline"

EXPOSE 5000

ENV FLASK_APP=run.py
ENV FLASK_ENV=development
ENV PYTHONPATH=/app

CMD ["python", "run.py"]
