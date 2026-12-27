FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PORTFOLIO_ASSETS=/app/data/assets
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl libgomp1 && rm -rf /var/lib/apt/lists/* && useradd -m -u 1000 runner && chown runner /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY --chown=runner app.py search.py memory_limits.py price_language.py e5.py fetch.py sources.json metrics.json index.html ./
USER runner
RUN python fetch.py && python search.py
EXPOSE 7860
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","7860"]
