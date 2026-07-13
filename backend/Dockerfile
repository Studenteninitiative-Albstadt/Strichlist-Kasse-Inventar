FROM python:3.13-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# postgresql-client -> pg_isready (used by entrypoint wait loop)
# tesseract-ocr (+deu) -> OCR fallback for scanned supplier invoices
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        postgresql-client \
        tesseract-ocr \
        tesseract-ocr-deu \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first for better layer caching.
COPY requirements/ requirements/
ARG REQUIREMENTS=dev
RUN pip install -r requirements/${REQUIREMENTS}.txt

COPY . .

RUN chmod +x entrypoint.sh

EXPOSE 8000
# Invoke via bash so a missing +x bit on a bind-mounted host file can't break dev.
ENTRYPOINT ["bash", "entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
