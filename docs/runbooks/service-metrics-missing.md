# Service metrics missing

**Alert:** `ServiceMetricsMissing` (page)

Prometheus cannot scrape any pod. Either the service is down, or monitoring is. **Check users first.**

## 1. Is the service answering?

```sh
curl -sS -o /dev/null -w '%{http_code}\n' https://quotes.example.com/healthz
```

- **Fails:** it is an outage. Go to step 2.
- **Works:** only monitoring is affected. Go to step 3.

## 2. The service is down

```sh
kubectl -n quotes-prod get deploy,pods,endpointslices
kubectl -n quotes-prod describe pods -l app.kubernetes.io/name=quotes-api | tail -40
```

If a release caused it, [roll back](rollback.md). If there are no pods, check that the Argo CD application `quotes-api-prod` is synced.

## 3. Only monitoring is affected

1. In Prometheus, open **Status > Targets** and find `quotes-api`.
2. If there is no target, Prometheus may not be selecting the ServiceMonitor. Check its `serviceMonitorSelector`.
3. If the target times out, check that Prometheus runs in a namespace listed in `networkPolicy.allowFromNamespaces`.

Until it is fixed, the SLO alerts for this service cannot fire.
