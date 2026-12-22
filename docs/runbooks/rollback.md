# Roll back a release

Git decides what runs, so a rollback is a revert.

```sh
git log --oneline -5 -- deploy/quotes-api/prod/release.yaml
git revert --no-edit COMMIT
git push origin HEAD:refs/heads/rollback-quotes-api
```

Open a pull request from that branch and merge it. Argo CD applies it on its next refresh, which can take a few minutes. To apply it at once:

```sh
argocd app get quotes-api-prod --refresh
```

Watch it finish:

```sh
kubectl -n quotes-prod rollout status deploy/quotes-api
```

**Do not use `kubectl rollout undo` or `kubectl edit`.** Argo CD self-heals, so it puts the bad version back. A setting you add by hand can also stay behind unnoticed.

The revert does not change staging, which still runs the bad release. Fix it there before you promote again.
