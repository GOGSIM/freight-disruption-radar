#!/bin/bash
set -euo pipefail
cd /home/runner
sudo chown runner:docker /home/runner/_work /opt/hostedtoolcache
if [[ ! -f .runner ]]; then
  : "${RUNNER_TOKEN:?A temporary repository registration token is required}"
  ./config.sh --unattended --url https://github.com/GOGSIM/freight-disruption-radar \
    --token "$RUNNER_TOKEN" --name freight-radar-linux-local \
    --labels freight-radar --work _work
fi
unset RUNNER_TOKEN
exec ./run.sh
