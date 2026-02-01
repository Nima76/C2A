# syntax=docker/dockerfile:1
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
COPY mapper_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY common /app/app/common
COPY mapper_service /app/app/mapper_service
CMD ["python", "-m", "app.mapper_service.main"]