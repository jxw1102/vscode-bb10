FROM ubuntu:24.04

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    binutils build-essential ca-certificates clang-17 curl file git lld-17 llvm-17 ninja-build \
    nodejs npm patchelf pkg-config python3 python3-jinja2 python3-setuptools xz-utils zip \
    && rm -rf /var/lib/apt/lists/*

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    gperf python3-html5lib && rm -rf /var/lib/apt/lists/*

WORKDIR /work/src
