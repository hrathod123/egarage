# eGarage — Deployment verification and acceptance

Run automated tests on Windows development or a separate disposable test stack, not the public production database. The new `qualitygate.test_deployment` has eight tests (DB/Redis health, failure confidentiality, GET/HEAD-only behavior, media authorization gate, unsafe paths, file format and response headers). Existing test suites should be rerun. The deployment files have been checked statically; no running VPS or Docker build is certified by this document.

## Automated commands (Windows, after Redis starts)
```powershell
python manage.py check --settings=config.payment_settings
python manage.py test qualitygate.test_deployment --settings=config.payment_settings
python manage.py test --keepdb --settings=config.payment_settings
python manage.py audit_egarage --strict --settings=config.payment_settings
python manage.py audit_source --settings=config.payment_settings
python manage.py profile_egarage --runs 5 --days 30 --settings=config.payment_settings
```

## Deployed smoke commands (server)
```bash
./deployment/dc.sh ps
./deployment/dc.sh exec db pg_isready -U postgres -d egarage_project_db
./deployment/dc.sh exec redis redis-cli ping
./deployment/dc.sh exec app python manage.py check --deploy --settings=config.production_settings
sh deployment/smoke.sh YOUR_DOMAIN
```
Smoke checks public routes, assets, custom 404 and unsigned webhook rejection. It does not send a valid payment. Use the actual domain, no scheme or path. Inspect HTTPS certificate and HTTP redirect in a real browser. WebSocket test: open a booked service chat as customer and provider in separate browser sessions; DevTools → Network → WS should show a successful `wss://` connection and messages/status updates. Test inactive user and denied object access as well.

## Acceptance matrix (record actual result, evidence and date)
| ID | Scenario | Expected | Actual |
|---|---|---|---|
| D01 | HTTPS and redirect | Valid cert, HTTP redirects to HTTPS | Pending |
| D02 | Health endpoint | 200, status ok; 503 if isolated DB/Redis unavailable | Pending |
| D03 | Network isolation | DB/Redis/Daphne not publicly reachable | Pending |
| D04 | Static assets/Chart.js | CSS/JS/admin charts render | Pending |
| D05 | Garage/service images | Intended-public images survive restart; no private media exposed | Pending |
| D06 | Customer registration and vehicle | Valid demo user and owned compatible vehicle | Pending |
| D07 | Provider onboarding and approval | Pending/rejected not public; approved active service visible | Pending |
| D08 | Search/filter/maps | Location, type, price, rating, proximity and popularity work | Pending |
| D09 | Booking concurrency | No double allocation | Pending |
| D10 | Tracking and chat | WSS across separate sessions; unauthorized access denied | Pending |
| D11 | Test wallet payment | Captured gateway evidence, correct amount and invoice | Pending |
| D12 | Test card and UPI | Supported simulated transactions verified independently | Pending |
| D13 | Webhook valid delivery | Razorpay dashboard 2xx, matching local receipt | Pending |
| D14 | Webhook replay/invalid signature | No duplicate payment/invoice; invalid signature rejected | Pending |
| D15 | Invoice access | Owner only (or authorized role), other customer denied | Pending |
| D16 | Reviews/replies | Completed-only, duplicate prevented, hidden excluded from public rating | Pending |
| D17 | Support | Private conversation, assignment, resolution, status history | Pending |
| D18 | Analytics/exports | Date-range results and test-only figures; CSV/PDF downloads | Pending |
| D19 | Role security | Customer/provider denied Admin; account deactivation rules | Pending |
| D20 | Mobile UI | 360, 390, 768, 1024, 1440 px; no navigation overflow | Pending |
| D21 | Errors and sessions | No debug traceback; secure cookies; CSRF and logout checks | Pending |
| D22 | Backup/restore | Verified offsite copy and separate restore drill | Pending |
| D23 | Login abuse controls | Rate limiting enabled and validated | Pending |
| D24 | Dependencies and source audit | No unresolved critical/high risks for public demo | Pending |

## Release decision
Record deployment date, commit hash, image versions, URL, test output, defects, backup location (not secrets) and responsible operator. If any mandatory check fails, keep release private/restricted, fix and retest. Do not label a test-only payment deployment as commercially production-ready. A successful HTTP check is not proof of all business functionality.
