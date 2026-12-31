FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt services.txt .
RUN pip install --no-cache-dir -r requirements.txt -r services.txt && useradd -m studio && chown studio /app
COPY *.py ./
COPY web ./web
USER studio
EXPOSE 8765
CMD ["sh","-c","exec uvicorn server:app --host 0.0.0.0 --port ${PORT:-8765}"]
