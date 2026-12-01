# Multi-stage Dockerfile for TEDMind Production Web Application
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH="/app/src:/app/Module_6_Django_Application:/app/Module_6_Django_Application/apps:/app/Module_5_Evaluation_Metrics/src" \
    HF_HOME="/app/.cache/huggingface"

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY Module_6_Django_Application/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Pre-cache Sentence-BERT model during build so runtime can operate completely offline
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

# Copy project code, datasets, evaluation reports, and ML artifacts
COPY src/ src/
COPY scripts/ scripts/
COPY Module_1_Data_Collection/ Module_1_Data_Collection/
COPY Module_3_Feature_Engineering_Vectorization/ Module_3_Feature_Engineering_Vectorization/
COPY Module_4_Recommendation_Engine/ Module_4_Recommendation_Engine/
COPY Module_5_Evaluation_Metrics/ Module_5_Evaluation_Metrics/
COPY Module_6_Django_Application/ Module_6_Django_Application/

# Collect static assets into staticfiles/ for WhiteNoise
RUN DJANGO_DEBUG=True python Module_6_Django_Application/manage.py collectstatic --noinput

# Enable offline transformer mode at runtime using baked cache
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1

EXPOSE 8000

CMD ["sh", "-c", "python Module_6_Django_Application/manage.py migrate --noinput && exec gunicorn --chdir Module_6_Django_Application config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 120"]
