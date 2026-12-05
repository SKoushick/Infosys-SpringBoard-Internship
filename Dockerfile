# Production Dockerfile for TEDMind Django + ML Web Application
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

# Install CPU-only PyTorch first to avoid multi-GB CUDA packages on CPU instances, then app requirements
COPY requirements.txt requirements.txt
COPY Module_6_Django_Application/requirements.txt Module_6_Django_Application/requirements.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch>=2.2.0" \
    && pip install --no-cache-dir -r Module_6_Django_Application/requirements.txt

# Pre-cache Sentence-BERT model during build so artifact generation and runtime run offline
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

# Enable offline transformer mode using baked cache
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1

# Copy configuration, application source, datasets, and evaluation assets
COPY config/ config/
COPY src/ src/
COPY scripts/ scripts/
COPY Module_1_Data_Collection/ Module_1_Data_Collection/
COPY Module_3_Feature_Engineering_Vectorization/ Module_3_Feature_Engineering_Vectorization/
COPY Module_4_Recommendation_Engine/ Module_4_Recommendation_Engine/
COPY Module_5_Evaluation_Metrics/ Module_5_Evaluation_Metrics/
COPY Module_6_Django_Application/ Module_6_Django_Application/

# Build ted_talks_features.csv and aligned TF-IDF / Sentence-BERT artifacts with conservative batch size
RUN python scripts/prepare_artifacts.py --force --batch-size 16 \
    && python scripts/verify_artifacts.py

# Collect static assets for WhiteNoise and verify Django artifact readiness
RUN DJANGO_DEBUG=True python Module_6_Django_Application/manage.py collectstatic --noinput \
    && DJANGO_DEBUG=True python Module_6_Django_Application/manage.py check_artifacts

EXPOSE 8000

CMD ["sh", "-c", "python Module_6_Django_Application/manage.py migrate --noinput && exec gunicorn --chdir Module_6_Django_Application config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 120 --max-requests 500 --max-requests-jitter 50"]
