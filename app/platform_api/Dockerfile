# syntax=docker/dockerfile:1
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
COPY platform_api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY common /app/app/common
COPY platform_api /app/app/platform_api
CMD ["python", "-m", "app.platform_api.main"]