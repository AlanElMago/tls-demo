FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

# Ubuntu 24.04 (noble) ships Python 3.12 as the default python3 package.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3.12 \
        python3-pip \
        curl \
        ca-certificates \
        iproute2 \
    && rm -rf /var/lib/apt/lists/*

RUN python3 --version

# Install the `step` CLI -- this is the client used to talk to step-ca
# (the CA server itself runs as its own container, see docker-compose.yml).
RUN curl -fsSL -o /tmp/step-cli.deb \
        https://dl.smallstep.com/cli/docs-cli-install/latest/step-cli_amd64.deb \
    && dpkg -i /tmp/step-cli.deb \
    && rm /tmp/step-cli.deb

WORKDIR /home/bob
COPY server.py .

# Keep the container running so you can `docker exec` into it to bootstrap
# trust in the CA, request a certificate, and start server.py, as in the
# demo run sheet.
CMD ["sleep", "infinity"]
