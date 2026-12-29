# Financial System Build — self-contained image (standard library only)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FIN_DB=/data/financial.db \
    FIN_HOST=0.0.0.0 \
    FIN_PORT=8080

WORKDIR /app
COPY financial_system /app/financial_system
COPY ekae /app/ekae
COPY scripts /app/scripts
COPY sources /app/sources
COPY registries /app/registries
COPY knowledge /app/knowledge
COPY docs /app/docs
COPY PROTOCOL.md README.md LICENSE /app/

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /data
USER appuser

VOLUME ["/data"]
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import json,sys,urllib.request; d=json.load(urllib.request.urlopen('http://127.0.0.1:8080/api/v1/health', timeout=4)); sys.exit(0 if d.get('status')=='ok' else 1)"

CMD ["python3", "-m", "financial_system", "serve", "--host", "0.0.0.0", "--port", "8080", "--db", "/data/financial.db"]
