# eGarage — Installation and deployment guide

## Scope and prerequisites
This overlay assumes Step 15 is complete and all applications and migrations from Steps 1–15 exist. It is not a complete standalone repository. It targets a single Ubuntu 24.04 LTS x86-64 VPS, Docker Engine + Compose v2, Python 3.14 (same as the Windows development runtime), PostgreSQL 18, Redis 7.4, Caddy 2, Daphne and a public DNS name. The VM and domain are not provisioned by this package. Use synthetic college-demo data and Razorpay Test Mode only; do not enable real payments.

## A. Windows setup and checks
1. Stop the local server. Back up the database and `media/` separately. Commit Step 15 and make a backup branch (`git branch backup-step15`).
2. Copy the contents of `egarage_step16/` into `D:\eGarage`. Replace `config/production_settings.py` and `config/urls.py` only after comparison. Add `config/deployment_health.py`, `config/deployment_media.py`, `qualitygate/test_deployment.py`, the Dockerfile, `.dockerignore`, `compose.production.yaml`, `deployment/` and `docs/`. If any of those new names already exist, compare before merging. Keep the development `.env`, payment/realtime settings, all other source and migrations.
3. Activate `venv`, start local Redis, run:

```powershell
cd D:\eGarage
.\venv\Scripts\Activate.ps1
docker start egarage-redis
python manage.py check --settings=config.payment_settings
python manage.py makemigrations --check --dry-run --settings=config.payment_settings
python manage.py migrate --check --settings=config.payment_settings
python manage.py test qualitygate.test_deployment --settings=config.payment_settings
python manage.py test --keepdb --settings=config.payment_settings
python manage.py audit_egarage --strict --settings=config.payment_settings
python -m pip freeze | Set-Content -Encoding utf8 requirements.txt
python deployment/linux_requirements.py requirements.txt "$env:TEMP\egarage-requirements-linux.txt"
```
The Linux converter accepts normal pinned `name==version` entries and filters a small explicit Windows-only list. It fails rather than silently dropping other packages. Review incompatible packages during the Linux build. Ensure Chart.js and all required CSS/JS are tracked. Do not run `makemigrations` on the live server.

4. Inspect upload fields before deploying:

```powershell
python manage.py shell --settings=config.payment_settings -c "from django.apps import apps; from django.db.models import FileField; print([(m._meta.label,f.name,str(f.upload_to)) for m in apps.get_models() for f in m._meta.fields if isinstance(f,FileField)])"
```
In production, Caddy forwards `/media/` to Django. `config/deployment_media.py` allows only exact stored raster paths for approved active garages/services or authorized owner/customer-booking/admin access. All other uploads (including HTML, SVG and PDF) are denied by default. Verify `Garage.image` and `Service.image` fields and ownership/approval behavior against your local models. If other upload fields exist, add explicit permission-checked serving rules before release. Invoices in Step 11 are generated in memory by an authenticated view; never put them in public media. The view validates format, size (12 MiB) and image dimensions (30 million pixels); upload-time re-encoding, malware scanning and separate media origin are still recommended. Do not use sensitive images in the demo.

## B. GitHub repository
Create an empty **private** GitHub repository named `egarage`, no initial README. Before staging, verify `.env`, media, venv, staticfiles, backups, private keys and dumps are not tracked or staged. Keep environment files/backups outside the project. If credentials were ever committed (even to a private repo), rotate them and remove the secret from history before pushing. Do not paste secret-containing output into chat. Review `.gitignore` manually; this package does not overwrite it.

```powershell
git status
git check-ignore .env venv/ media/ staticfiles/
git ls-files -- .env venv/ media/ staticfiles/ '*.pyc' '*.dump' '*.backup' '*.pem' '*.key'
git log --all --oneline -- .env
# Review all files and history for other secrets too.
git add config/production_settings.py config/urls.py config/deployment_health.py config/deployment_media.py qualitygate/test_deployment.py Dockerfile .dockerignore compose.production.yaml deployment docs requirements.txt
git --no-pager diff --cached --name-only
git commit -m "Step 16: Add HTTPS container deployment, backups, health checks and documentation"
git remote -v
# Only when origin does not already exist; substitute your username.
git remote add origin https://github.com/YOUR_USERNAME/egarage.git
git push -u origin main
```
If origin exists, verify it points to the intended private repository. Use GitHub credential manager or SSH; never put tokens in remote URLs. Use a read-only deploy key for the VPS, not a personal password.

## C. Provision Ubuntu VPS and DNS
Choose a 2-vCPU/4-GB starting size, adjust based on usage. Enable SSH-key login and a provider firewall. Allow TCP 22 only from your IP when possible, TCP 80 and 443 publicly, optional UDP 443 for HTTP/3. Do not expose 5432, 6379 or 8000. Set DNS A record for your actual domain/subdomain to VPS IPv4; set AAAA only if IPv6 is correctly configured. Ensure no other service uses ports 80/443. Domain costs, server charges and backups are separate. Use a non-root sudo-capable SSH user (e.g. `deploy`) and retain recovery console access before changing SSH/firewall rules.

```bash
ssh deploy@YOUR_SERVER_IP
sudo apt update
sudo apt install -y ca-certificates curl git openssl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
printf 'Types: deb\nURIs: https://download.docker.com/linux/ubuntu\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' "$VERSION_CODENAME" "$(dpkg --print-architecture)" | sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```
Log out and reconnect to refresh group membership. Docker group is effectively root access; use only a trusted deployment account. Refer to https://docs.docker.com/engine/install/ubuntu/ if the VPS already has conflicting Docker packages or distribution setup.

```bash
docker version
docker compose version
ssh-keygen -t ed25519 -C egarage-deploy -f ~/.ssh/egarage_deploy
cat ~/.ssh/egarage_deploy.pub
```
Copy **only the public key** into GitHub repository Settings → Deploy keys → Add deploy key. Leave write access disabled. Verify GitHub's SSH host fingerprint using its official documentation before accepting it. If a passphrase was configured, use `ssh-agent` / `ssh-add` as needed.

```bash
git clone --config core.sshCommand="ssh -i $HOME/.ssh/egarage_deploy -o IdentitiesOnly=yes" git@github.com:YOUR_USERNAME/egarage.git ~/egarage
cd ~/egarage
chmod +x deployment/*.sh
```

## D. Configure secrets outside Git
```bash
umask 077
mkdir -p ~/private
cp -n deployment/production.env.example ~/private/egarage.env
chmod 600 ~/private/egarage.env
openssl rand -hex 40
openssl rand -hex 32
openssl rand -hex 32
openssl rand -hex 32
nano ~/private/egarage.env
```
Use four independent random values for SECRET_KEY, POSTGRES_ADMIN_PASSWORD, DB_PASSWORD and RAZORPAY_WEBHOOK_SECRET. Use your actual domain (no scheme or slash), email and actual Razorpay test API keys. Do not reuse your local database password. Use a separate test key if practical; avoid rotating keys while there are unreconciled payments. Use the new webhook secret when configuring the remote webhook. Keep a secure off-host copy of secrets; never commit them. Do not export variables that override these settings in the deployment shell. `.env` is not copied into the container.

`./deployment/dc.sh` wraps `docker compose --env-file ~/private/egarage.env -f compose.production.yaml`. It accepts normal Compose commands. `EGARAGE_ENV_FILE` can override that private file's location. Avoid printing `docker compose config` (it contains secrets); `config --quiet` validates without output.

## E. Build and prepare the database
```bash
./deployment/dc.sh config --quiet
./deployment/dc.sh build app
./deployment/dc.sh up -d --wait db redis
./deployment/dc.sh run --rm --no-deps --user 0:0 app chown -R 10001:10001 /app/media /app/staticfiles
./deployment/dc.sh run --rm --no-deps app python manage.py check --settings=config.production_settings
./deployment/dc.sh run --rm --no-deps app python manage.py check --deploy --settings=config.production_settings
```
Initial PostgreSQL setup creates a distinct non-superuser application owner; changing passwords in the env file after the initial database volume is created does not automatically change DB role passwords. Do not delete a database volume to change passwords. Resolve warnings before public use. The initial one-hour HSTS period and lack of preload/subdomain HSTS are deliberate until DNS/HTTPS is proven.

**Recommended fresh synthetic demo:**
```bash
./deployment/dc.sh run --rm --no-deps app python manage.py migrate --settings=config.production_settings
./deployment/dc.sh run --rm --no-deps app python manage.py createsuperuser --settings=config.production_settings
./deployment/dc.sh run --rm --no-deps app python manage.py collectstatic --noinput --settings=config.production_settings
./deployment/dc.sh run --rm --no-deps app python manage.py audit_egarage --strict --settings=config.production_settings
```
Create demo accounts using unique passwords and fictional data. Do not reuse local test accounts with known weak passwords. If restoring existing data, do the fresh-only restore below **before** running migrations and creating a superuser. Never mix independent local and cloud copies of an in-flight payment order.

## F. Optional transfer of local data
Only transfer sanitized synthetic records and intended-public media. Stop the Windows development server while exporting so no writes occur. On Windows PowerShell:

```powershell
$backup = "$env:USERPROFILE\egarage-local-backup"
New-Item -ItemType Directory -Force $backup
& "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe" -h 127.0.0.1 -p 5432 -U egarage_user -d egarage_project_db -Fc --no-owner --no-privileges -W -f "$backup\database.dump"
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }
tar.exe -czf "$backup\media.tar.gz" -C D:\eGarage\media .
if ($LASTEXITCODE -ne 0) { throw "media backup failed" }
Get-FileHash "$backup\database.dump", "$backup\media.tar.gz" -Algorithm SHA256
scp "$backup\database.dump" "$backup\media.tar.gz" deploy@YOUR_SERVER_IP:~/private/
```
If PostgreSQL was installed elsewhere, adjust executable path. Do not paste passwords or backup data in chat. Verify server-side `sha256sum` equals the Windows hashes before restore. Review the data and archive before transfer.

On the server, **only into a new empty database/media volume before migrations**:
```bash
./deployment/dc.sh exec -T db psql -U postgres -d egarage_project_db -c "SELECT count(*) FROM pg_tables WHERE schemaname='public';"
# Must be 0; if nonzero STOP. Do not restore over existing data.
./deployment/dc.sh exec -T db pg_restore -l < ~/private/database.dump
./deployment/dc.sh exec -T db pg_restore -U postgres --role=egarage_user --no-owner --no-privileges --single-transaction --exit-on-error -d egarage_project_db < ~/private/database.dump
./deployment/dc.sh run --rm --no-deps -T app python deployment/restore_media.py < ~/private/media.tar.gz
./deployment/dc.sh run --rm --no-deps app python manage.py migrate --settings=config.production_settings
./deployment/dc.sh run --rm --no-deps app python manage.py collectstatic --noinput --settings=config.production_settings
./deployment/dc.sh run --rm --no-deps app python manage.py audit_egarage --strict --settings=config.production_settings
```
If any restore fails, stop; do not retry over a partly restored volume. Use a new isolated restore environment and diagnose. Rotate weak credentials in restored accounts and clear inappropriate sessions. Retain the original backup. Do not transfer Redis/session cache as durable business data. Reconcile all pending test gateway orders before moving or using the same Razorpay account across deployments.

## G. Start HTTPS website
```bash
./deployment/dc.sh up -d app caddy
./deployment/dc.sh ps
./deployment/dc.sh logs --tail=100 app caddy
```
Caddy obtains TLS automatically when public DNS resolves and ports are reachable. It serves collected static assets directly; media is served by permission-checked Django views. Once healthy, open `https://YOUR_DOMAIN/`, `/healthz/`, `/accounts/login/`. Do not ignore certificate errors. Verify static images, responsive navbar, login, and WebSocket (WSS) before accepting payments. The only published ports should be Caddy 80/443. Caddy forwards secure requests to private Daphne; Django uses that trusted protocol header. Keep direct port 8000 inaccessible. Do not use `runserver` for the hosted site.

## H. Razorpay Test webhook
Dashboard → Test Mode → Account & Settings → Webhooks → Add New Webhook. URL: `https://YOUR_DOMAIN/payments/webhook/`. Secret: exact RAZORPAY_WEBHOOK_SECRET from the server file. Subscribe to `payment.authorized`, `payment.captured`, `payment.failed`, `order.paid`. Ensure test auto-capture. Disable any duplicate/stale demo webhook destinations that should not receive the same events. Do not switch to Live Mode. A new test booking is preferable; complete service, pay with supported dummy method, check gateway Captured, verify local invoice and webhook delivery HTTP 2xx, then refresh/replay to confirm idempotency. A browser callback alone does not prove webhook delivery. Inspect only non-secret diagnostic details. For reconciliation of a known existing order, use `python manage.py reconcile_checkout BOOKING_ID --settings=config.production_settings` inside app; never manually mark successful.

```bash
./deployment/dc.sh exec app python manage.py shell --settings=config.production_settings -c "from checkout.models import WebhookReceipt; print(list(WebhookReceipt.objects.values('event_type').order_by('-pk')[:10]))"
./deployment/dc.sh exec app python manage.py audit_egarage --strict --settings=config.production_settings
```
This only shows local records. Compare gateway Dashboard events/status too; never disclose webhook secrets or customer data.

## I. Backups and recovery
```bash
./deployment/backup.sh
```
The script pauses Caddy/app briefly to align DB and media, verifies the dump listing and archive, produces SHA256 checksums and attempts to restart services even if backup fails. Copy the output directory securely off-host. Verify backups are readable by the deployment account only; encrypt offsite copies. Keep secrets separately in a secure store. Redis is not the source of durable booking/payment records. Do not run `docker compose down -v` on production.

Restore drill: use a separate VPS or an isolated Compose project (e.g. `./deployment/dc.sh -p egarage-restore up -d --wait db redis`), fresh volumes, no public Caddy. Use `-p egarage-restore` consistently on **every** command (including build app and volume ownership preparation). Restore the backup into the empty DB/media volume using the procedure above, replacing the input paths and `dc.sh` commands with the isolated project. Verify hashes (`sha256sum -c SHA256SUMS` in the backup directory), run migrate/check and compare row counts. A backup is not proven until a restore works. Do not destroy or overwrite the live volumes during the drill.

## J. Update or rollback
Before each update: take offsite backup; record current commit; pull tested changes; build app; stop Caddy/app for migrations; run migrate, collectstatic and checks; start app/Caddy; smoke test. Rollback to previous tested commit only when schema is compatible; otherwise restore into a separate new environment from verified backup. Keep version tags/digests for tested images and review security updates; image tags in this guide track their release lines and should be digest-pinned for reproducible production releases.

## K. Operational limitations
This is a single-host HTTPS **test/demo** deployment, not high availability or a real-money service. Install and verify login rate limiting, upload content validation and private-media authorization if needed, safe WebSocket revocation, monitoring, offsite backups, dependency audits, CSP (including Razorpay/Leaflet/Chart.js requirements), payment reconciliation and concurrency fixes before broader public/real-money use. No CI/CD, provider account or domain is created by these files. No production database tests are run; keep test database separate. See `TESTING.md` for final acceptance criteria.
