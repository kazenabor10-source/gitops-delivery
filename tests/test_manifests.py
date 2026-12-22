import pytest
import yaml
from conftest import DEPLOY, ENVIRONMENTS, ROOT, helm, one


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_pods_meet_the_restricted_security_standard(rendered, environment):
    pod = one(rendered[environment], "Deployment")["spec"]["template"]["spec"]
    container = pod["containers"][0]
    assert pod["securityContext"]["runAsNonRoot"] is True
    assert pod["securityContext"]["seccompProfile"]["type"] == "RuntimeDefault"
    assert pod["automountServiceAccountToken"] is False
    assert container["securityContext"] == {
        "allowPrivilegeEscalation": False,
        "readOnlyRootFilesystem": True,
        "capabilities": {"drop": ["ALL"]},
    }


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_images_are_pinned_by_digest(rendered, environment):
    pod = one(rendered[environment], "Deployment")["spec"]["template"]["spec"]
    assert "@sha256:" in pod["containers"][0]["image"]


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_shutdown_leaves_time_to_drain_and_finish(rendered, environment):
    pod = one(rendered[environment], "Deployment")["spec"]["template"]["spec"]
    drain = pod["containers"][0]["lifecycle"]["preStop"]["sleep"]["seconds"]
    # The Dockerfile gives uvicorn 20 seconds to finish open requests after SIGTERM.
    assert drain + 20 < pod["terminationGracePeriodSeconds"]


def test_autoscaled_deployments_do_not_set_replicas(rendered):
    assert "replicas" in one(rendered["dev"], "Deployment")["spec"]
    for environment in ("staging", "prod"):
        assert "replicas" not in one(rendered[environment], "Deployment")["spec"]


def test_single_replica_has_no_disruption_budget(rendered):
    assert "PodDisruptionBudget" not in {d["kind"] for d in rendered["dev"]}
    assert one(rendered["prod"], "PodDisruptionBudget")["spec"]["maxUnavailable"] == 1


def test_selectors_never_include_the_chart_version(rendered):
    # Selectors are immutable, so a version here would break the next chart release.
    selector = one(rendered["prod"], "Deployment")["spec"]["selector"]["matchLabels"]
    assert selector == {"app.kubernetes.io/name": "quotes-api"}
    assert one(rendered["prod"], "Service")["spec"]["selector"] == selector


def test_every_page_and_ticket_has_a_runbook(rendered):
    groups = one(rendered["prod"], "PrometheusRule")["spec"]["groups"]
    alerts = [r for g in groups for r in g["rules"] if "alert" in r]
    assert len(alerts) == 5
    for alert in alerts:
        name = alert["annotations"]["runbook_url"].rsplit("/", 1)[1]
        assert (ROOT / "docs" / "runbooks" / name).is_file(), f"{alert['alert']} -> {name}"


@pytest.mark.parametrize(
    "bad",
    [
        {"image": {"digest": "latest"}},
        {"replicaCount": 3},
        {"resources": {"limits": None}},
    ],
)
def test_bad_values_are_rejected(tmp_path, bad):
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(bad))
    assert helm("prod", path).returncode != 0


def test_argocd_uses_the_files_these_tests_render():
    appset = yaml.safe_load((ROOT / "argocd/managed/quotes-api.yaml").read_text())
    elements = [e["env"] for e in appset["spec"]["generators"][0]["list"]["elements"]]
    assert tuple(elements) == ENVIRONMENTS
    source = appset["spec"]["template"]["spec"]["source"]
    for environment in elements:
        paths = [f.replace("{{ .env }}", environment) for f in source["helm"]["valueFiles"]]
        assert [ROOT / p.lstrip("/") for p in paths] == [
            DEPLOY / "common.yaml",
            DEPLOY / environment / "values.yaml",
            DEPLOY / environment / "release.yaml",
        ]


def test_the_project_allows_every_environment_namespace():
    project = yaml.safe_load((ROOT / "argocd/managed/project.yaml").read_text())
    allowed = {d["namespace"] for d in project["spec"]["destinations"]}
    assert allowed == {f"quotes-{e}" for e in ENVIRONMENTS}
