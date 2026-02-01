# syntax=docker/dockerfile:1
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
COPY parser_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY common /app/app/common
COPY parser_service /app/app/parser_service
CMD ["python", "-m", "app.parser_service.main"]