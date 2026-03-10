FROM oraclelinux:8

RUN dnf install -y python39 python39-pip && \
    alternatives --set python3 /usr/bin/python3.9 && \
    dnf clean all

WORKDIR /app

COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5001

CMD ["gunicorn", "--config", "gunicorn_config/gunicorn_config.py", "playground.wsgi:app"]
