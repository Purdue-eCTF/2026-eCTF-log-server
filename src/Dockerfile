FROM docker:27-dind

RUN apk update && apk upgrade && apk add python3 py3-pip

RUN pip install wheel --break-system-packages

COPY . /app
WORKDIR /app

RUN pip install -r requirements.txt --break-system-packages

CMD [ "python3", "log_server.py" ]
