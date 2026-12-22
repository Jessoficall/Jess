FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home quant && mkdir /state && chown quant /state
WORKDIR /state
COPY requirements.txt .
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
COPY --chmod=755 jess /app/jess
ENV JESS_DB=/state/paper.sqlite
ENV PYTHONPATH=/app
USER quant
EXPOSE 8000
CMD ["python","-m","uvicorn","jess.api:app","--host","0.0.0.0"]
