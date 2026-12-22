#!/usr/bin/env bash
# Seals the Cloudflare R2 keys for image uploads (safe to commit). Run on the VPS, as the user
# with kubectl access:
#
#   bash seal-media-secret.sh /tmp/sealed
#
# The keys are typed at the prompt (not echoed) and only pass through pipes. Unlike
# seal-secrets.sh, this touches nothing else, so it can be run again to rotate the R2 token.
set -euo pipefail
export KUBECONFIG="${KUBECONFIG:-/etc/rancher/k3s/k3s.yaml}"

out="${1:?usage: seal-media-secret.sh <output-dir>}"
mkdir -p "$out"
umask 077

read -rp "R2 S3 endpoint (https://<account-id>.r2.cloudflarestorage.com): " endpoint
[[ "$endpoint" =~ ^https://[0-9a-f]{32}\.r2\.cloudflarestorage\.com/?$ ]] \
  || { echo "That does not look like an R2 account endpoint (no bucket in the path)." >&2; exit 1; }
read -rsp "R2 Access Key ID: " key_id
echo
read -rsp "R2 Secret Access Key: " secret
echo
[[ -n "$key_id" && -n "$secret" ]] || { echo "Both keys are required." >&2; exit 1; }

kubectl create secret generic media-secrets --namespace portfolio --dry-run=client -o yaml \
  --from-literal=R2_ENDPOINT_URL="${endpoint%/}" \
  --from-literal=R2_ACCESS_KEY_ID="$key_id" \
  --from-literal=R2_SECRET_ACCESS_KEY="$secret" \
  | kubeseal --controller-namespace kube-system --format yaml > "$out/media-secrets.yaml"

unset key_id secret
echo "Sealed secret written to $out/media-secrets.yaml"
