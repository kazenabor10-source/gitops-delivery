# gitops-delivery

The path from a code change to production for one small service, using GitHub Actions, Helm and Argo CD. The service is simple on purpose. The delivery around it is the point.

This is a reference implementation. Try it in a test cluster first.

## How a change reaches production

```mermaid
flowchart LR
  A[Merge code] --> B[Test, build,<br/>scan, sign]
  B --> C[PR: dev]
  C -->|merge| D[dev]
  D --> E[PR: staging]
  E -->|merge| F[staging]
  F --> G[PR: prod]
  G -->|review and merge| H[prod]
```

- CI never gets access to a cluster. It only changes git, and Argo CD pulls from git.
- Each environment runs an image digest, not a tag, so prod gets exactly what staging tested.
- `scripts/release.py` moves a release one step at a time and refuses to skip staging.
- A rollback is a `git revert`.

## Layout

| Path | Purpose |
| --- | --- |
| `services/quotes-api` | FastAPI service that prices parcels, with metrics and JSON logs |
| `charts/web-service` | Helm chart for any stateless HTTP service, with SLO alerts built in |
| `deploy/quotes-api` | Values and the released image for each environment |
| `argocd` | Project limits and one application per environment |
| `scripts/release.py` | Records and promotes releases |
| `docs/runbooks` | One for every alert, plus rollback |

## What the chart gives a service

- **No dropped requests on deploy.** Pods keep serving while load balancers remove them, then finish open requests.
- **Restricted pods.** Non-root, read-only filesystem, no capabilities, no service account token.
- **Closed network.** Only listed namespaces can call the service. Outgoing traffic is DNS only, until you add more.
- **SLO alerts.** Burn-rate alerts for availability and latency. They page on fast burns and open tickets for slow ones.
- **Early failures.** A schema rejects unknown keys, tags in place of digests, and missing memory limits.

## Run the checks

You need Python 3.13, Helm, [kubeconform](https://github.com/yannh/kubeconform) and [promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/).

```sh
pip install pyyaml pytest httpx ruff mypy -r services/quotes-api/requirements.in
make check
```

This tests the service, validates every rendered manifest against the Kubernetes 1.36 schemas, and runs unit tests on the alerts. For example, a 1% error rate must open a ticket but must not page.

## Set up

The cluster needs Argo CD, the Prometheus Operator, metrics-server and, for prod, ingress-nginx and cert-manager.

1. If you fork this, replace `kazenabor10-source` across the repository with your own GitHub username, in lowercase.
2. Set your own `host` in `deploy/quotes-api/prod/values.yaml`.
3. In the repository settings, allow Actions to create pull requests. Protect `main`, require the `ci` checks, and require review from code owners.
4. Add a `RELEASE_BOT_TOKEN` secret from a GitHub App or a fine-grained token. Without it, release pull requests open but CI does not run on them.
5. Merge a change to `services/quotes-api`, then merge the pull request it opens for dev. Promote with the `promote` workflow. The digests in git are zeros until then, so nothing can start.
6. Make the package public, or add an image pull secret.
7. Run `kubectl apply -f argocd/root.yaml`.

## Known limits

- All environments share one cluster, to keep the example small. Use a separate cluster for prod.
- Images are signed, but nothing in the cluster checks the signature yet. That needs an admission policy, for example Kyverno.
- Self-healing restores deleted resources and changed values. It does not remove a setting that someone added by hand, such as an extra environment variable, because Argo CD does not own that field.
- Rollouts are rolling updates. There is no canary step.
- Burn-rate alerts are noisy when traffic is very low, because one error is a large share of requests.
