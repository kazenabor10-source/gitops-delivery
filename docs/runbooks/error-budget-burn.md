# Error budget burn

**Alerts:** `ErrorBudgetFastBurn` (page), `ErrorBudgetSlowBurn` (ticket)

Too many requests are failing (`slo="availability"`) or slow (`slo="latency"`). At the fast rate, a month's budget is gone in about two days.

## 1. Did a release cause it?

```sh
git log --oneline -5 -- deploy/quotes-api/prod/release.yaml
```

If the errors began shortly after a release, **roll back first and investigate later.** See [rollback](rollback.md).

## 2. Which requests are affected?

```promql
sum by (route, status) (rate(http_requests_total{job="quotes-api", namespace="quotes-prod", status=~"5.."}[5m]))
```

```promql
histogram_quantile(0.99, sum by (route, le) (rate(http_request_duration_seconds_bucket{job="quotes-api", namespace="quotes-prod"}[5m])))
```

One route suggests a code or input problem. Every route suggests the platform.

## 3. Are the pods healthy?

```sh
kubectl -n quotes-prod get pods -o wide
kubectl -n quotes-prod logs deploy/quotes-api --since=15m | grep '"status": 5'
```

| You see | Likely cause | Do this |
| --- | --- | --- |
| Restarts with `OOMKilled` | Memory limit too low, or a leak | Roll back if it is new. Otherwise raise the limit through a pull request. |
| All pods bad on one node | Node fault | `kubectl cordon` the node, then delete its pods |
| The autoscaler is at its maximum | Not enough capacity | Raise `maxReplicas` in `prod/values.yaml` |
| Healthy pods, slow responses | CPU pressure on the nodes | Check node CPU and raise the CPU request |

## 4. Close

The page clears within minutes of recovery. Record the cause, and how much budget was used.
