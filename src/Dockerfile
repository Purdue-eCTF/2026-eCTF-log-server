FROM docker:27-dind

RUN apk update && apk upgrade && apk add python3 py3-pip

RUN pip install wheel --break-system-packages

COPY . /app
WORKDIR /app

RUN pip install "fastapi[standard]" msgspec pydantic pyzmq psycopg2-binary sse-starlette --break-system-packages

CMD [ "python3", "-m", "fastapi", "run", "src/api.py"]
