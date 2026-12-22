import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent
CHART = ROOT / "charts" / "web-service"
DEPLOY = ROOT / "deploy" / "quotes-api"
ENVIRONMENTS = ("dev", "staging", "prod")


def helm(environment, *extra):
    """Render exactly what Argo CD renders: same release name, same value files, same order."""
    files = [
        DEPLOY / "common.yaml",
        DEPLOY / environment / "values.yaml",
        DEPLOY / environment / "release.yaml",
        *extra,
    ]
    command = ["helm", "template", "quotes-api", str(CHART), "--namespace", f"quotes-{environment}"]
    for path in files:
        command += ["-f", str(path)]
    return subprocess.run(command, capture_output=True, text=True, check=False)


@pytest.fixture(scope="session")
def rendered():
    result = {}
    for environment in ENVIRONMENTS:
        done = helm(environment)
        assert done.returncode == 0, done.stderr
        result[environment] = [d for d in yaml.safe_load_all(done.stdout) if d]
    return result


def one(documents, kind):
    found = [d for d in documents if d["kind"] == kind]
    assert len(found) == 1, f"expected one {kind}, got {len(found)}"
    return found[0]
