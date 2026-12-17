# Wisecow: container, Kubernetes, CI/CD and TLS

An AI-assisted implementation of the AccuKnox DevOps Trainee practice assignment. The original Apache-2.0 Wisecow files are preserved in [upstream/](upstream/); this deployment uses a small Python HTTP server with the same `fortune` → `cowsay` behavior. The original uses a single FIFO and `nc`; replacing that request loop makes parallel requests, HTTP status codes, health probes, and native TLS straightforward.

```text
HTTPS client -> Kubernetes Service :443 -> Wisecow pods :4499 (TLS)
                                          -> fortune | cowsay
```

## Quick start (Docker)

```bash
docker build -t wisecow:local .
docker run --rm -p 127.0.0.1:4499:4499 wisecow:local
# In a second terminal:
curl -fsS http://127.0.0.1:4499/
```

The standalone quick start uses HTTP on loopback. The Kubernetes manifests mount a certificate from a TLS Secret and serve HTTPS only.

## Deploy to a local kind cluster

Requires Docker, kind, kubectl, OpenSSL and curl. Run from the project root.

```bash
kind create cluster --name wisecow
docker build -t wisecow:local .
kind load docker-image wisecow:local --name wisecow
kubectl apply -f k8s/namespace.yaml
cert_dir="$(mktemp -d)"
tools/dev-cert.sh "$cert_dir"
kubectl -n wisecow create secret tls wisecow-tls \
  --cert="$cert_dir/tls.crt" --key="$cert_dir/tls.key" --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl -n wisecow rollout status deployment/wisecow --timeout=120s
kubectl -n wisecow port-forward svc/wisecow 8443:443 &
forward_pid=$!
curl --retry 10 --retry-connrefused --retry-delay 1 --cacert "$cert_dir/tls.crt" https://localhost:8443/
python3 tools/http_health.py --ca-file "$cert_dir/tls.crt" https://localhost:8443/healthz
kill "$forward_pid"
kind delete cluster --name wisecow
rm -rf "$cert_dir"
```

The generated certificate is for local testing. For a shared cluster, use a certificate signed by your trusted CA for the actual DNS name. Update the Kubernetes Secret through your approved secrets workflow, and roll the Deployment to reload renewed certificates. No private key belongs in Git.

## Pipeline

[GitHub Actions](.github/workflows/ci-cd.yml) runs tests and builds on pushes and pull requests. It automatically deploys the built revision into an ephemeral kind cluster, waits for rollout, and smoke-tests the TLS certificate, the health endpoint and the app through the Service. After verification succeeds on a push or manual run, a separate least-privilege job pushes the revision-tagged image to GHCR (`ghcr.io/<owner>/<repo>:sha-<commit>`). No persistent cluster or AWS account is required. The workflow does not deploy to an external or production cluster.

The public repository does not automatically make the GHCR package public. Use the image locally via kind, or configure read-only registry authentication in a separate cluster if needed. To deploy a GHCR image, update the Deployment image to the exact revision tag or digest instead of using `wisecow:local`.

## Problem statement 2: two Python tools

- **Log analyzer:** `python3 tools/log_analyzer.py /path/to/access.log --top 5`. Reports status counts, 404s, busiest paths and client IPs, and malformed-line count. It supports standard common/combined access logs and groups paths without query strings. Use synthetic samples in a public repo.
- **HTTP health checker:** `python3 tools/http_health.py https://localhost:8443/healthz --ca-file path/to/tls.crt`. A 2xx response exits 0; redirects, HTTP errors, slow connections, TLS failures or unreachable endpoints exit 1. Invalid CLI usage exits 2.

Run local tests with `python3 -m unittest discover -s tests -v`. Tests cover log aggregation and HTTPS, certificate trust, concurrent requests, 404, 503 and connection failure. The TLS integration test substitutes controlled fortune/cowsay fixtures; the container smoke test in GitHub Actions uses the actual packages.

Upstream: [nyrahul/wisecow](https://github.com/nyrahul/wisecow), revision `32b220c9deecb46d621f6c849599d838b39ad488`. See [LICENSE](LICENSE).
