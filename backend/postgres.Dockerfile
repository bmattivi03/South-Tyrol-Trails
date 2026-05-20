FROM postgis/postgis:16-3.4

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    postgresql-server-dev-16 \
    git \
    clang-13 \
    llvm-13 \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --branch v0.8.0 https://github.com/pgvector/pgvector.git /tmp/pgvector \
    && cd /tmp/pgvector \
    && make clean \
    && make \
    && make install \
    && rm -rf /tmp/pgvector
