FROM python:3.13-slim

RUN pip install wheel --break-system-packages && \
  pip install "fastapi[standard]" msgspec pydantic pyzmq psycopg2-binary sse-starlette --break-system-packages

COPY . /app
WORKDIR /app

ENV PYTHONUNBUFFERED=1
CMD [ "python3", "-m", "fastapi", "run", "api.py", "--port", "8129"]
