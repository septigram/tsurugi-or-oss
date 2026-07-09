FROM python:3.12-slim

WORKDIR /app
COPY backend/ /app/backend/
COPY udtf/ /app/udtf/
COPY tools/ /app/tools/
WORKDIR /app/backend
RUN pip install --no-cache-dir -e . && pip install --no-cache-dir "ortools>=9.10"

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app
EXPOSE 50051

WORKDIR /app
CMD ["python", "udtf/server/solve_server.py", "--host", "0.0.0.0", "--port", "50051"]
