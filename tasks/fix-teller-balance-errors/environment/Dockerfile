FROM ubuntu@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
# The pinned packages come from a fixed Ubuntu snapshot, so the build does not
# depend on what the live archive holds today. The snapshot service is HTTPS
# only and the base image has no CA certificates, so ca-certificates (unpinned,
# not part of the graded toolchain) is installed from the live archive first.
# Then the live package lists are deleted, every apt source is pointed at the
# snapshot, and the update must fully succeed, so the pinned packages can only
# come from the snapshot.
ARG SNAPSHOT=20261125T000000Z
RUN apt-get -o Acquire::Retries=5 update \
 && apt-get -o Acquire::Retries=5 install -y --no-install-recommends ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && sed -i "s|^URIs: .*|URIs: https://snapshot.ubuntu.com/ubuntu/$SNAPSHOT/|" \
      /etc/apt/sources.list.d/ubuntu.sources \
 && apt-get -o Acquire::Retries=5 update --error-on=any \
 && apt-get -o Acquire::Retries=5 install -y --no-install-recommends \
      gnucobol3=3.1.2-5.1ubuntu1 \
      python3=3.12.3-0ubuntu2.1 \
      python3-pytest=7.4.4-1 \
 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --shell /bin/bash app \
 && install -d -o app -g app /app
WORKDIR /app
COPY --chown=app:app src/ /app/src/
COPY --chown=app:app build.sh check_examples.sh /app/
COPY --chown=app:app examples/ /app/examples/
RUN chmod 755 /app/build.sh /app/check_examples.sh
USER app
