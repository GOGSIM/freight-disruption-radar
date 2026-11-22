FROM docker:29-cli AS docker_cli
FROM ghcr.io/actions/actions-runner:2.338.2

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential cmake python3 python3-venv \
       python-is-python3 libssl-dev libffi-dev libbz2-dev libsqlite3-dev liblzma-dev \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /home/runner/_work /opt/hostedtoolcache \
    && chown runner:docker /home/runner/_work /opt/hostedtoolcache
COPY --from=docker_cli /usr/local/libexec/docker/cli-plugins/docker-compose /usr/local/lib/docker/cli-plugins/docker-compose
COPY start.sh /opt/freight-runner-start.sh
RUN chmod 755 /opt/freight-runner-start.sh
ENV RUNNER_TOOL_CACHE=/opt/hostedtoolcache \
    AGENT_TOOLSDIRECTORY=/opt/hostedtoolcache \
    DOCKER_HOST=tcp://127.0.0.1:2375 \
    PIP_CACHE_DIR=/home/runner/.cache/pip \
    ImageOS=ubuntu24
USER runner
ENTRYPOINT ["/opt/freight-runner-start.sh"]
