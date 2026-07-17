FROM ubuntu:24.04

# curl is NOT included in the base ubuntu image, so we install it explicitly.
# iproute2/iputils-ping are just for troubleshooting connectivity during the demo.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        iproute2 \
        iputils-ping \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /home/alice

# Keep the container running so you can `docker exec` into it and run
# curl commands interactively, as in the demo run sheet.
CMD ["sleep", "infinity"]
