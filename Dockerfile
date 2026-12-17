FROM python:3.12-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends cowsay fortune-mod fortunes-min \
 && rm -rf /var/lib/apt/lists/*
ENV PATH="/usr/games:${PATH}" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY app.py ./
USER 10001:10001
EXPOSE 4499
ENTRYPOINT ["python", "/app/app.py"]
