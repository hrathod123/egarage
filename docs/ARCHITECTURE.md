# eGarage — Technical architecture and module reference

## Architecture
Browser (HTTPS/WSS) → Caddy → Daphne ASGI → Django apps → PostgreSQL (durable records) / Redis (Channels messages). Django communicates with Razorpay Test API; Razorpay sends signed webhooks back to `/payments/webhook/`. Caddy serves collected static resources from a read-only mounted volume. Django serves permitted raster media after record visibility/ownership checks from its own persistent media volume. Django generates protected invoices in memory. Database, Redis and Daphne do not publish host ports.

## Modules
| App | Responsibility |
|---|---|
| accounts | Custom User, role registration, login, profiles |
| core | Public homepage and common pages |
| dashboard | Customer/provider role dashboards |
| vehicles | Customer vehicle records |
| garages | Garage ownership, registration, approval, location |
| services | Categories, service listing, search and filtering |
| bookings | Availability, appointments and status history |
| communications | Booking chat and real-time communications |
| notifications | Account notifications |
| payments / invoices | Payment and invoice data |
| checkout | Razorpay orders, attempts, callback and webhook verification, invoice export |
| reviews | Verified booking review and provider response |
| support / supportdesk | Booking dispute, general support case, messages, history |
| adminanalytics | Admin user actions, platform aggregates and CSV/PDF reports |
| qualitygate | Security/error handling, audit and profiling commands, regression tests |
| config | Local, payment/realtime and HTTPS production settings, routing and health probe |

## Conceptual data model
User (customer) 1:N Vehicle, User (provider) 1:N Garage, Garage 1:N Service, Category 1:N Service, customer + vehicle + service + available slot → Booking; Booking → status history, payment, invoice, review, messages and related notifications; Booking → Dispute → SupportCase, and general support cases may have no booking. SupportCase 1:N SupportMessage / SupportHistory. CheckoutOrder → GatewayAttempt and WebhookReceipt records preserve gateway evidence. These are conceptual relationships; inspect actual Django models/migrations for field names, on-delete behavior and constraints. This deployment overlay does not change database schema.

## Security design and remaining gates
Role and ownership checks, permissions, secure session cookies, CSRF protection, default HTML escaping, gateway signature checks, server-side amount/currency/capture verification, duplicate prevention, custom error handling and private response no-cache middleware were implemented in prior stages. Deployment uses TLS, restricted ports, non-superuser DB credentials and outside-Git secrets. No claim of exhaustive security audit: validate actual local code, public/private media, rate limiting, WebSocket session revocation, race conditions, dependencies and backup recovery before wider release. This is a single-host architecture with no guaranteed availability.

## Source references
- Original project requirements: `e-grage (1).docx` (provided in project conversation).
- https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/
- https://channels.readthedocs.io/en/stable/deploying.html
- https://docs.docker.com/engine/install/ubuntu/
- https://caddyserver.com/docs/quick-starts/reverse-proxy
- https://caddyserver.com/docs/caddyfile/directives/reverse_proxy
- https://hub.docker.com/_/postgres
- https://razorpay.com/docs/payments/payments/dashboard/
- https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys
