FROM python:3.11-slim AS runtime

WORKDIR /app
COPY 05-scaling-reliability/production/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system agent \
    && useradd --system --gid agent --home-dir /app agent

COPY 05-scaling-reliability/production/app.py .
COPY utils/mock_llm.py ./utils/mock_llm.py
RUN chown -R agent:agent /app

USER agent
ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
