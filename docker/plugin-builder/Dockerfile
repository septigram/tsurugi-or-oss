# udf-plugin-builder environment (RFC-001 spike)
# Ref: https://github.com/project-tsurugi/tsurugi-udf/blob/master/docs/udf-plugin_ja.md

FROM ubuntu:22.04

ARG TSURUGI_UDF_VERSION=0.4.0
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update -y && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    cmake \
    curl \
    libboost-serialization-dev \
    libgrpc++-dev \
    libgrpc-dev \
    libprotobuf-dev \
    nlohmann-json3-dev \
    ninja-build \
    protobuf-compiler \
    protobuf-compiler-grpc \
    python3 \
    python3-dev \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --no-cache-dir --upgrade pip

RUN curl -fsSL "https://github.com/project-tsurugi/tsurugi-udf/archive/refs/tags/${TSURUGI_UDF_VERSION}.tar.gz" \
    | tar xz -C /opt \
    && mv "/opt/tsurugi-udf-${TSURUGI_UDF_VERSION}" /opt/tsurugi-udf \
    && pip3 install --no-cache-dir /opt/tsurugi-udf/udf-plugin

WORKDIR /work
COPY udtf/proto/ /work/udtf/proto/
COPY docker/plugin-builder/build-plugins.sh /usr/local/bin/build-plugins.sh
RUN chmod +x /usr/local/bin/build-plugins.sh

ENV TSURUGI_UDF_VERSION=${TSURUGI_UDF_VERSION}
ENTRYPOINT ["/usr/local/bin/build-plugins.sh"]
