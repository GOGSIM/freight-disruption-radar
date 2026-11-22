# Local GitHub Actions runners

This repository can select dedicated local runners through repository variables:

- `CI_LINUX_RUNNER`: `["self-hosted","linux","x64","freight-radar"]`
- `CI_WINDOWS_RUNNER`: `["self-hosted","windows","x64","freight-radar"]`

When unset, workflows keep their existing GitHub-hosted OS defaults. This does not
change required checks or skip tests. GitHub-hosted billing remains unchanged.
Self-hosted Actions compute is free according to
[GitHub's billing documentation](https://docs.github.com/en/actions/concepts/billing-and-usage).
The PC and Docker Desktop must remain running while jobs execute.

Linux uses the official GitHub runner image, Ubuntu 24.04, a dedicated work volume
and a separate Docker-in-Docker engine. It has no host Docker socket or personal
directory mounts; the engine API is loopback-only inside the shared container
network namespace. This keeps fixed CI ports and Compose project names separate
from the user's demo. DinD needs a privileged container. Run only trusted code
from this private repository. The runner has a reusable tool cache; each checkout
cleans its dedicated repository workspace.

The first Linux startup needs a short-lived registration token from repository
Settings → Actions → Runners. Pass it as the process environment `RUNNER_TOKEN`,
then run Docker Compose from this directory. Never save it in Git or paste it in
chat. Registered credentials persist only in the dedicated `runner-home` volume;
the token is unset before the job listener starts. Stop/start with:

```text
docker compose -f ops/self-hosted/compose.yml stop
docker compose -f ops/self-hosted/compose.yml up -d
```

Windows uses the official `actions/runner` ZIP verified against the release asset
SHA-256, installed under ignored `build/self-hosted/windows`. Its dedicated `_work`
directory is separate from the developer checkout. Start the configured runner
with `run.cmd`; close it only when no job is running. Registration files and logs
are ignored build artifacts, not repository content.

To return to hosted compute, remove the two repository variables after billing
is available. To uninstall a runner, first stop it and remove its registration in
GitHub Settings → Actions → Runners; retain or remove its local cache separately.
