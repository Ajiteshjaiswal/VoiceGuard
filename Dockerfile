
FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY requirements.lock.txt .

RUN python -m pip install --only-binary=:all: -r requirements.lock.txt \
    && python -m pip check

RUN groupadd --system voiceguard \
    && useradd --system --gid voiceguard --create-home voiceguard \
    && mkdir -p /app/data /app/docs/reports \
    && chown -R voiceguard:voiceguard /app

COPY --chown=voiceguard:voiceguard src/ ./src/
COPY --chown=voiceguard:voiceguard tests/ ./tests/
COPY --chown=voiceguard:voiceguard dashboard.py .

USER voiceguard

EXPOSE 8000 8501

CMD ["python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
