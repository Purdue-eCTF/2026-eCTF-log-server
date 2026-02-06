# not finished, probably need to add more imports?

FROM docker:27-dind

RUN apk update && apk upgrade && apk add python3 py3-pip

RUN pip install wheel --break-system-packages && pip install pyzmq psycopg2

COPY src /root/src
WORKDIR /root/src

CMD [ "python3", "log_server.py" ]
