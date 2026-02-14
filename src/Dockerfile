FROM python:3.13-slim

RUN apk update && apk upgrade && apk add python3 py3-pip

RUN pip install wheel --break-system-packages && \
  pip install "fastapi[standard]" msgspec pydantic pyzmq psycopg2-binary sse-starlette --break-system-packages

COPY . /app
WORKDIR /app

CMD [ "python3", "-m", "fastapi", "run", "api.py"]
