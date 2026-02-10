FROM docker:27-dind

RUN apk update && apk upgrade && apk add python3 py3-pip

RUN pip install wheel --break-system-packages && pip install pyzmq psycopg2-binary pydantic --break-system-packages

COPY . /app
WORKDIR /app

CMD [ "python3", "log_server.py" ]
