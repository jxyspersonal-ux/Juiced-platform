FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    JUICED_HOST=0.0.0.0

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080

# Render supplies PORT. The application requires an explicit public-bind
# admin token; configure JUICED_ADMIN_TOKEN as a private service secret.
CMD ["sh", "-c", "export JUICED_PORT=${PORT:-8080}; exec python app.py"]
