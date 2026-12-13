#!/bin/sh
set -eu
DOMAIN=${1:?Usage: sh deployment/smoke.sh your-real-domain}
BASE="https://$DOMAIN"
for route in / /accounts/login/ /services/ /reviews/ /healthz/ /static/css/final-ui.css /static/vendor/chart.umd.min.js; do
  status=$(curl --silent --show-error --max-time 30 --output /dev/null --write-out '%{http_code}' "$BASE$route")
  printf '%s %s\n' "$route" "$status"
  [ "$status" = 200 ] || exit 1
done
redirect=$(curl --silent --show-error --max-time 15 --output /dev/null --write-out '%{http_code} %{redirect_url}' "http://$DOMAIN/")
case "$redirect" in
  "301 $BASE/"|"308 $BASE/") ;;
  *) echo "Expected HTTP-to-HTTPS redirect, got $redirect"; exit 1;;
esac
status=$(curl --silent --show-error --max-time 15 --output /dev/null --write-out '%{http_code}' "$BASE/this-page-must-not-exist-egarage/")
[ "$status" = 404 ] || { echo "Expected 404, got $status"; exit 1; }
status=$(curl --silent --show-error --max-time 15 --output /dev/null --write-out '%{http_code}' "$BASE/media/not-a-known-file.pdf")
[ "$status" = 404 ] || { echo "Expected protected media 404, got $status"; exit 1; }
status=$(curl --silent --show-error --max-time 15 --output /dev/null --write-out '%{http_code}' -X POST -H 'Content-Type: application/json' --data '{}' "$BASE/payments/webhook/")
[ "$status" = 400 ] || { echo "Expected unsigned webhook rejection 400, got $status"; exit 1; }
printf 'Public routes, redirect, missing page, restricted media and unsigned webhook rejection passed. Manual role/payment/WSS tests remain.\n'
