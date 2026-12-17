# FeedMe production operations

FeedMe runs on one Oracle Cloud Ampere A1 node with k3s (ADR 0016). The Kubernetes API is deliberately
not exposed to the internet (ADR 0019). Production changes require authorization.

## Cluster access

Use the node's `opc` account with the local `~/.ssh/feedme_oracle` key. If a verbose SSH connection
reports that the server accepts the key but authentication fails, reload it into the macOS
keychain-backed agent:

```sh
ssh-add --apple-use-keychain ~/.ssh/feedme_oracle
```

Set `FEEDME_NODE` to your configured node address, then:

```sh
ssh -f -N -L 6443:127.0.0.1:6443 "opc@$FEEDME_NODE"
export KUBECONFIG="$HOME/.kube/feedme.yaml"
kubectl get pods -A
```

Restart the tunnel if local `kubectl` cannot connect. On the node the k3s config is
`/etc/rancher/k3s/k3s.yaml`; use `/usr/local/bin/k3s` where `sudo` doesn't inherit its path.

## Release and monitor

The [CI workflow](../../.github/workflows/ci.yml) builds and publishes arm64 images tagged by commit
SHA on main. The [deploy workflow](../../.github/workflows/deploy.yml) releases an already-built
commit on a `v*` tag, checks rollouts, and smoke-tests the live site. See
[ADR 0022](../adr/0022-cicd-build-on-merge-deploy-on-tag.md) for release and rollback details.

When applying FeedMe manifests, use `kubectl apply -k k8s/`. Applying an individual resource without
Kustomize loses the `feedme` namespace (ADR 0020). The monitoring stack is the exception: apply
`k8s/monitoring.yaml` and `k8s/monitoring-rules.yaml` separately because their resources belong in
`monitoring`. Prometheus and Grafana are not public:

```sh
kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090
kubectl port-forward -n monitoring svc/kube-prometheus-stack-grafana 3000:80
```

See [ADR 0025](../adr/0025-monitoring-and-alerting.md) for alerts and
[ADR 0023](../adr/0023-postgres-backups-to-object-storage.md) for backup and restore.
