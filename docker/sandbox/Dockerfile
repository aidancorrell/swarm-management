# Minimal sandbox image for swarm agent tool execution.
#
# Used when SANDBOX_MODE=docker. Each tool call runs:
#   docker run --rm --network none \
#     -v <workspace>:/workspace \
#     -w /workspace \
#     swarm-sandbox:latest \
#     /bin/sh -c "<command>"
#
# Network is disabled so agents can't make outbound calls during execution.
# Build with: docker build -t swarm-sandbox:latest docker/sandbox/
#
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        build-essential \
        make \
        curl \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/* \
    && corepack enable \
    && corepack prepare pnpm@latest --activate

# uv for fast Python dependency installation inside the sandbox.
RUN pip install --no-cache-dir uv

WORKDIR /workspace

# Run as non-root for defence in depth.
RUN useradd -ms /bin/bash sandbox
USER sandbox
