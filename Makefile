CRDS := https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json

.PHONY: check service manifests alerts lint

check: lint service manifests alerts

lint:
	ruff check .
	ruff format --check .

service:
	cd services/quotes-api && mypy && python3 -m pytest -q

manifests:
	bash scripts/render.sh
	kubeconform -strict -summary -kubernetes-version 1.36.0 \
	  -schema-location default -schema-location '$(CRDS)' rendered argocd
	python3 -m pytest -q tests

alerts:
	bash scripts/render.sh
	promtool check rules tests/rendered/slo-rules.yaml
	promtool test rules tests/slo_rules_test.yaml
