# Runbook

Operations for ccldias.com. Everything runs on one Hostinger VPS (Ubuntu 24.04) with single-node k3s
behind the host's Caddy, with Cloudflare in front.

```
visitor → Cloudflare (DNS, proxy, WAF, Access) → Caddy :443 on the VPS (Origin CA cert, Cloudflare IPs only,
          Authenticated Origin Pulls) → Traefik 127.0.0.1:8081 → k3s: web (nginx), api (FastAPI) → postgres
                                                                         api → redis (shared, namespace redis)
GitHub tag vX.Y.Z → Actions: tests → images + Trivy → approval → commit tag to deploy/k8s/overlays/prod
                  → Argo CD (in the cluster) syncs → health check by version → rollback commit if it fails
```

Shared with other services on the VPS, and never touched by this project: Ollama (`127.0.0.1:11434`),
the `ia-hml.ccldias.com` block in `/etc/caddy/Caddyfile` and its firewall rules, and the stopped
`valheim` and `palworld` containers.

| What | Where |
| --- | --- |
| Manifests | `deploy/k8s/base`, `deploy/k8s/overlays/prod` (kustomize) |
| Cluster add-ons | `deploy/platform/` (Traefik, Sealed Secrets, Redis, Argo CD) |
| Argo CD apps | `deploy/argocd/` |
| Caddy site | `deploy/caddy/ccldias.com.caddy` → `/etc/caddy/sites/` |
| Backups | `/opt/backups/portfolio` on the VPS, daily at 04:30 (São Paulo), 7 days kept |
| Argo CD UI | https://argocd.ccldias.com (Cloudflare Access, then Argo CD login) |

## Deploy

1. Merge to `main` with CI green.
2. Tag and push:

   ```bash
   git checkout main && git pull
   git tag v1.2.3 && git push origin v1.2.3
   ```

   Or on GitHub: Releases → Draft a new release → Create new tag `v1.2.3` on `main` → Publish.
   The release you wrote is kept; the workflow only creates one when the tag came from git.

3. In GitHub → Actions → Release, approve the `production` deployment when it asks.
4. The workflow commits the new tags to `deploy/k8s/overlays/prod/kustomization.yaml`. Argo CD
   notices within about 2 minutes (or press **Refresh** in its UI), runs the migration job, rolls
   the API and the site, and runs the smoke-test job.
5. The workflow waits until `https://<site>/api/health` reports the new version. If that does not
   happen within 15 minutes it commits the previous tags back (automatic rollback) and fails.
6. A GitHub Release with the changelog is created.

## Rollback

- **Recommended:** GitHub → Actions → Rollback → Run workflow with the version (e.g. `v1.2.2`). It
  is a normal deploy of an older release: approval, Argo CD sync, health check. The summary of each
  successful deploy links to this workflow and names the version it replaced.
- **Emergency (UI):** Argo CD → `portfolio` → History and Rollback. This disables auto-sync for the
  app; afterwards run the Rollback workflow so git matches, then re-enable auto-sync.
- Database migrations are not reversed automatically. If a release changed the schema in a way the
  older version cannot use, restore the backup taken before the release (below).

## Restore a backup

```bash
ls -lh /opt/backups/portfolio                 # pick the file
kubectl -n portfolio scale deploy/api --replicas=0
kubectl -n portfolio exec -i postgres-0 -- \
  pg_restore -U portfolio -d portfolio --clean --if-exists --no-owner < /opt/backups/portfolio/portfolio-YYYY-MM-DD-HHMM.dump
kubectl -n portfolio scale deploy/api --replicas=2
```

Test a restore every few months into a scratch database (`createdb -U portfolio restore_test`, restore
with `-d restore_test`, check a few rows, `dropdb`).

Take a backup by hand before a risky release:

```bash
kubectl -n portfolio create job --from=cronjob/postgres-backup backup-before-v1-2-3
```

## Admin and content

```bash
kubectl -n portfolio exec -it deploy/api -- python -m app.cli create-admin --email you@example.com
kubectl -n portfolio exec -it deploy/api -- python -m app.cli seed --email contact@example.com --translate
kubectl -n portfolio exec -it deploy/api -- python -m app.cli purge-chat-questions --days 90
```

## Image uploads (Cloudflare R2)

Uploads from the admin go to the R2 bucket `ccldias-media` and are served from
`https://cdn.ccldias.com` (custom domain, proxied; the `r2.dev` URL stays off). The API
re-encodes every upload as WebP without metadata, so phone photos lose their GPS position.

The keys live in their own Sealed Secret, `media-secrets`; without it the API still starts and
uploads answer `storage_not_configured`. To create or rotate it:

1. Cloudflare → R2 → Manage API tokens → **Create Account API token**: Object Read & Write, only the
   `ccldias-media` bucket. Keep the Access Key ID and Secret in the password manager.
2. On the VPS: `bash seal-media-secret.sh /tmp/sealed` (prompts for the S3 endpoint and the two
   keys, echoes nothing). It touches no other secret, so it is safe to run again.
3. Copy `/tmp/sealed/media-secrets.yaml` to `deploy/k8s/overlays/prod/sealed-secrets/`, add it to
   that folder's `kustomization.yaml`, commit and let Argo CD sync; then
   `kubectl -n portfolio rollout restart deploy/api`. When rotating, delete the old token in R2.

## Rotate secrets

Production secrets are Sealed Secrets in `deploy/k8s/overlays/prod/sealed-secrets/` and
`deploy/platform/redis/sealed-acl.yaml`: encrypted with the cluster's key, readable only inside the
cluster.

- **Anthropic key** (every 90 days, or right away if it may have leaked): create a new key in the
  Claude Console, run `deploy/scripts/seal-secrets.sh` on the VPS, commit the new sealed files, let
  Argo CD sync, restart the API (`kubectl -n portfolio rollout restart deploy/api`), then delete the
  old key in the Console. Note that the script also generates new database and Redis passwords: also
  set the new database password inside postgres before the API restarts:
  `kubectl -n portfolio exec -it postgres-0 -- psql -U portfolio -c "ALTER USER portfolio PASSWORD '<new>'"`
  (read it with `kubectl -n portfolio get secret postgres-secrets -o jsonpath='{.data.POSTGRES_PASSWORD}' | base64 -d`).
- **DATA_ENCRYPTION_KEY** encrypts admin TOTP secrets: after changing it, recreate the admin
  account (`create-admin`) and enrol the authenticator again.
- **Sealed Secrets controller key:** back it up once after installing, and keep it outside the VPS
  (password manager): `kubectl -n kube-system get secret -l sealedsecrets.bitnami.com/sealed-secrets-key -o yaml`.
  Without it, a rebuilt cluster cannot open the committed secrets.
- **Argo CD admin password:** Argo CD → User Info → Update Password.

## Look at the cluster

```bash
kubectl -n portfolio get pods
kubectl -n portfolio logs deploy/api --tail=100
kubectl -n argocd get applications
kubectl top pods -A                            # memory budget: the portfolio stays under 1.5 GB
sudo tail -f /var/log/caddy/ccldias.log | jq . # edge access log (JSON)
```

## First-time setup

Done once, in this order. Each step on the VPS is shown to Caio and run only after his OK.

### 1. Cloudflare (Caio, in the dashboard)

1. Add `ccldias.com` to Cloudflare (Free plan). Compare the imported records with the Hostinger DNS
   zone one by one (A, AAAA, CNAME, MX, TXT for SPF/DKIM/DMARC): the scan misses records (it missed
   `ia-hml`). Records for other servers stay **DNS only**, as they were.
2. `ia-hml` → `76.13.67.236`, **DNS only** (grey cloud). `ccldias.com` and `www` keep their current
   values until the switch (step 7). Add `next` and `argocd` → `76.13.67.236`, **Proxied**.
3. SSL/TLS → **Full (strict)**; Edge Certificates → Always Use HTTPS on, minimum TLS 1.2.
4. At Hostinger: turn DNSSEC off if it is on, and change the nameservers to the two Cloudflare
   shows. Wait until Cloudflare says **Active**. Then DNSSEC can be enabled in Cloudflare.
5. SSL/TLS → Origin Server → **Create certificate** for `ccldias.com`, `www.ccldias.com`,
   `next.ccldias.com`, `argocd.ccldias.com` (15 years). **No wildcard:** Caddy serves a loaded
   certificate to every name it matches, so `*.ccldias.com` replaced `ia-hml`'s public Let's Encrypt
   certificate and broke it. Keep the private key: it goes to `/etc/caddy/certs/` on the VPS
   (step 2.6) and nowhere else.
6. Speed / Scrape Shield: Rocket Loader and Email Obfuscation **off** (they inject scripts that the
   site's Content-Security-Policy blocks). Leave Bot Fight Mode off: it challenges the release
   workflow's health check and cannot be bypassed on the Free plan.
7. Security → WAF → Rate limiting rule: path starts with `/api/`, 60 requests per 10 seconds per IP →
   Block for 10 seconds. Managed rules: the free managed ruleset on.
8. Zero Trust → Access → Applications → Self-hosted: `argocd.ccldias.com`, `ccldias.com/admin`,
   `ccldias.com/api/v1/admin`, `next.ccldias.com/admin`, `next.ccldias.com/api/v1/admin`. Policy:
   Allow, include Caio's e-mail (one-time PIN); add a rule requiring country Brazil.
9. SSL/TLS → Origin Server → Authenticated Origin Pulls → **Global** on (Cloudflare's shared client
   certificate; "Zone-level" there means uploading your own), only after Caddy requires it
   (step 2.6). Until it is on, the proxied hosts answer 520.

### 2. VPS

1. SSH by key only: `/etc/ssh/sshd_config.d/10-hardening.conf` with `PasswordAuthentication no`,
   `KbdInteractiveAuthentication no`, `PermitRootLogin prohibit-password`; `sshd -t`, then reload. (No
   `deploy` user: with GitOps nothing connects to the server to deploy.)
2. k3s: `curl -sfL https://get.k3s.io | INSTALL_K3S_VERSION=v1.37.4+k3s1 sh -s - --disable traefik --disable servicelb --write-kubeconfig-mode 600`
   and `ufw allow from 10.42.0.0/16` / `ufw allow from 10.43.0.0/16` (pod and service networks).
3. Backups folder: `install -d -o 70 -g 70 -m 700 /opt/backups/portfolio`.
4. Argo CD: `kubectl apply -k deploy/platform/argocd`, then `kubectl apply -f deploy/argocd/`.
   Initial admin password: `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d`
   (change it, then delete that secret).
5. Sealed secrets: install `kubeseal` (same version as the controller), run
   `deploy/scripts/seal-secrets.sh /tmp/sealed`, commit the three files (sealed files are safe in
   git), back up the controller key (see Rotate secrets).
6. Caddy: copy the Origin CA certificate and key to `/etc/caddy/certs/` (`root:caddy`, `640`), add
   Cloudflare's origin-pull CA as `cloudflare-origin-pull-ca.pem`, copy
   `deploy/caddy/ccldias.com.caddy` to `/etc/caddy/sites/`, add `import sites/*.caddy` as the last
   line of `/etc/caddy/Caddyfile`, then validate **as the caddy user**
   (`sudo -u caddy HOME=/var/lib/caddy caddy validate --config /etc/caddy/Caddyfile`: run as root it
   creates the log file owned by root and the reload then fails) and only if it passes
   `systemctl reload caddy`. Right after, check `ia-hml` still serves its Let's Encrypt certificate
   (`openssl s_client -servername ia-hml.ccldias.com`) and restore the backup if not.
7. Firewall: allow 443 from each range in `https://www.cloudflare.com/ips-v4` and `ips-v6`
   (`ufw allow proto tcp from <range> to any port 443 comment cloudflare`), next to the existing
   `ia-hml` rules. SSH is `LIMIT` in ufw: more than 6 connections in 30 seconds are dropped for a
   while, so batch commands into one session.
8. CrowdSec (SSH and Caddy logs, firewall bouncer) and fail2ban for SSH.

### 3. GitHub (Caio)

1. Settings → Environments → **production**: required reviewer Caio; deployment branches and tags:
   tags `v*`. Variable `SITE_URL` = `https://next.ccldias.com` (later `https://ccldias.com`).
2. After the first release, make the two packages public (Packages → `ccldias-api` / `ccldias-web`
   → Package settings → Public), so the cluster pulls them without credentials.
3. Settings → Code security: secret scanning and push protection on.

### 4. First release and the switch

1. `git tag v0.1.0 && git push origin v0.1.0`; approve; check https://next.ccldias.com.
2. Create the admin and seed the content (Admin and content above).
3. Switch DNS: in Cloudflare point `ccldias.com` and `www` to `76.13.67.236`, Proxied. Change
   `SITE_URL` in `deploy/k8s/overlays/prod/kustomization.yaml` and the `production` environment
   variable to `https://ccldias.com`.
4. Turn `CaioCLDias.github.io` into a redirect to `https://ccldias.com`.
