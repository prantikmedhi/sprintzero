# SprintZero router image. Build from this directory: docker build -t sprintzero .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    SPRINTZERO_HOME=/data

RUN groupadd --system sprintzero \
 && useradd --system --gid sprintzero --home-dir /data --no-create-home sprintzero \
 && mkdir -p /data \
 && chown sprintzero:sprintzero /data

WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY src/ ./src/
RUN pip install --no-cache-dir . && rm -rf /src

WORKDIR /data
USER sprintzero
VOLUME /data
EXPOSE 8080

ENTRYPOINT ["sprintzero"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8080"]
