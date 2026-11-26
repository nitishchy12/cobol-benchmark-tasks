FROM ubuntu@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
RUN apt-get -o Acquire::Retries=3 update \
 && apt-get -o Acquire::Retries=3 install -y --no-install-recommends \
      gnucobol3=3.1.2-5.1ubuntu1 \
      python3=3.12.3-0ubuntu2.1 \
      python3-pytest=7.4.4-1 \
 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --shell /bin/bash app \
 && install -d -o app -g app /app /logs/verifier
WORKDIR /app
COPY --chown=app:app src/ /app/src/
COPY --chown=app:app build.sh check_examples.sh /app/
COPY --chown=app:app examples/ /app/examples/
RUN chmod 755 /app/build.sh /app/check_examples.sh
USER app
