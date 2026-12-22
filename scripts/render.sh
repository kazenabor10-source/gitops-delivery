#!/usr/bin/env bash
# Render every environment into rendered/, plus the prod alert rules in Prometheus format.
set -euo pipefail
cd "$(dirname "$0")/.."

rm -rf rendered tests/rendered
mkdir -p rendered tests/rendered
for environment in dev staging prod; do
  helm template quotes-api charts/web-service \
    --namespace "quotes-$environment" \
    -f deploy/quotes-api/common.yaml \
    -f "deploy/quotes-api/$environment/values.yaml" \
    -f "deploy/quotes-api/$environment/release.yaml" \
    > "rendered/$environment.yaml"
done

python3 - <<'PY'
from pathlib import Path

import yaml

documents = yaml.safe_load_all(Path("rendered/prod.yaml").read_text())
rule = next(d for d in documents if d and d["kind"] == "PrometheusRule")
Path("tests/rendered/slo-rules.yaml").write_text(yaml.safe_dump(rule["spec"], width=1000))
PY
