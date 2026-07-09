FROM python:3.12-slim

WORKDIR /app
COPY backend/ /app/backend/
COPY tools/ /app/tools/
COPY db/ /app/db/
WORKDIR /app/backend
RUN pip install --no-cache-dir -e . && pip install --no-cache-dir "ortools>=9.10"

ENV TSURUGI_ENDPOINT=tcp://tsurugi:12345
ENV TSURUGI_USER=tsurugi
ENV PYTHONUNBUFFERED=1

WORKDIR /app
CMD ["python", "tools/db_init.py"]
