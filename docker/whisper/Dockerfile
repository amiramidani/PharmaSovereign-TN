FROM debian:bookworm-slim AS builder

RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake git ca-certificates && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch v1.7.6 https://github.com/ggml-org/whisper.cpp.git /src

RUN cmake -S /src -B /src/build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=ON -DWHISPER_BUILD_SERVER=ON

RUN cmake --build /src/build --target whisper-server -j 2

FROM debian:bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libstdc++6 && rm -rf /var/lib/apt/lists/*

COPY --from=builder /src/build/bin/whisper-server /usr/local/bin/whisper-server

USER 1000:1000

ENTRYPOINT ["/usr/local/bin/whisper-server"]
