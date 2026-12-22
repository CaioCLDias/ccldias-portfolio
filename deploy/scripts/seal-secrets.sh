#!/usr/bin/env bash
# Creates the production secrets and prints them sealed (safe to commit). Run on the VPS, as the
# user with kubectl access, after the Sealed Secrets controller is up:
#
#   bash seal-secrets.sh /tmp/sealed
#
# Passwords and the encryption key are generated here; the Anthropic key is typed at the prompt
# (not echoed). Plain values only pass through pipes: nothing is written to disk unencrypted.
# Running it again creates NEW passwords: only do that together with the restore steps in
# docs/runbook.md ("Rotate secrets").
set -euo pipefail
export KUBECONFIG="${KUBECONFIG:-/etc/rancher/k3s/k3s.yaml}"

out="${1:?usage: seal-secrets.sh <output-dir>}"
mkdir -p "$out"
umask 077

random() { openssl rand -hex 24; }
fernet_key() { openssl rand -base64 32 | tr '+/' '-_'; }
seal() { kubeseal --controller-namespace kube-system --format yaml; }

read -rsp "Anthropic API key (sk-ant-...): " anthropic_key
echo
[[ "$anthropic_key" == sk-ant-* ]] || { echo "That does not look like an Anthropic key." >&2; exit 1; }

postgres_password="$(random)"
redis_password="$(random)"

kubectl create secret generic postgres-secrets --namespace portfolio --dry-run=client -o yaml \
  --from-literal=POSTGRES_PASSWORD="$postgres_password" | seal > "$out/postgres-secrets.yaml"

kubectl create secret generic api-secrets --namespace portfolio --dry-run=client -o yaml \
  --from-literal=DATABASE_URL="postgresql+psycopg://portfolio:${postgres_password}@postgres:5432/portfolio" \
  --from-literal=DATA_ENCRYPTION_KEY="$(fernet_key)" \
  --from-literal=ANTHROPIC_API_KEY="$anthropic_key" \
  --from-literal=RATE_LIMIT_STORAGE_URI="redis://portfolio:${redis_password}@redis.redis.svc.cluster.local:6379/0" \
  | seal > "$out/api-secrets.yaml"

# One ACL user per project, limited to its own key prefix and to the commands it needs.
acl="user default off
user portfolio on >${redis_password} ~portfolio:* resetchannels -@all +@read +@write +@connection +eval +evalsha +script|load +script|exists +info"
kubectl create secret generic redis-acl --namespace redis --dry-run=client -o yaml \
  --from-literal=users.acl="$acl" | seal > "$out/redis-acl.yaml"

unset anthropic_key postgres_password redis_password acl
echo "Sealed secrets written to $out:"
ls -1 "$out"
