# SecureNet AI — reproducible environment (TRACEN Topic 7: Docker).
# The trained model files in models/ are baked in; the CIC-IDS2017 CSVs are
# NOT in the repo (see README setup step 3) — mount them at runtime:
#   docker run -p 5000:5000 -v /path/to/dataset:/app/dataset securenet-ai
# Email alerts need env vars: SECURENET_SMTP_USER, SECURENET_SMTP_PASSWORD,
# SECURENET_ALERT_TO (and FLASK_SECRET_KEY). Without them the app still runs;
# alerts are disabled with a clear log line.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py tracen_utils.py ./
COPY templates/ ./templates/
COPY models/ ./models/

RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 5000

CMD ["python", "app.py"]
