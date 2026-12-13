# COBOL X-Ray in one image: run `docker run --rm <image>` to see the demo.
FROM python:3.12-slim AS build

WORKDIR /src
COPY pyproject.toml README.md LICENSE NOTICE ./
COPY src ./src
RUN python -m pip install --no-cache-dir --prefix=/install .

# The runtime image needs Python for the CLI and a JRE for the javac gate.
FROM python:3.12-slim

# The demo runs the javac compile gate, so the image needs a JDK, not a JRE.
COPY --from=eclipse-temurin:21-jdk /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk
ENV PATH="$JAVA_HOME/bin:$PATH"

LABEL org.opencontainers.image.title="COBOL X-Ray" \
      org.opencontainers.image.description="Legacy COBOL analysis, equivalence harness and deterministic Java emitter" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.source="https://github.com/1this-dc/Legacy-code-modernization"

COPY --from=build /install /usr/local

RUN groupadd --system xray \
    && useradd --system --gid xray --home-dir /work xray \
    && mkdir -p /work \
    && chown xray:xray /work

USER xray
WORKDIR /work

ENTRYPOINT ["xray"]
CMD ["demo", "--out", "/work/demo"]
