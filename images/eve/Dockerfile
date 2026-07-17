FROM ubuntu:24.04

# Avoid interactive debconf prompts during build (tshark's postinst asks
# whether non-superusers may capture packets; irrelevant here since we run as root).
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tshark \
        dsniff \
        iproute2 \
        iputils-ping \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /home/eve

# Keep the container running so you can `docker exec` into it and run
# tshark interactively, as in the demo run sheet.
CMD ["sleep", "infinity"]
