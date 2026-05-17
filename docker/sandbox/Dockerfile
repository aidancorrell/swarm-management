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
# Phase 1: Python projects only. Node/Go/Rust support in Phase 2.

FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        build-essential \
        make \
        curl \
    && rm -rf /var/lib/apt/lists/*

# uv for fast Python dependency installation inside the sandbox.
RUN pip install --no-cache-dir uv

WORKDIR /workspace

# Run as non-root for defence in depth.
RUN useradd -ms /bin/bash sandbox
USER sandbox
