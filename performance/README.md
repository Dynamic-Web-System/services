# Performance testing

This folder contains a k6 load-test script and a report template. The script
sends `GET` requests to one endpoint. It increases the request rate through
10, 25, 50, 100, 200, and 400 requests per second, holding each step for one
minute. It stops if p95 response time reaches 500 ms or the failed-request
rate reaches 0.01%.

You can use this scripts to create fake trafic to the app.

## Run a test

Start the service and its dependencies, then install
[k6](https://grafana.com/docs/k6/latest/set-up/install-k6/). From this folder,
run the script with the service URL and endpoint path:

```bash
BASE_URL="https://app.group-17-m7011e-ltu.se/" TARGET_PATH="/resources/" k6 run load-test.js
```

For a protected endpoint, you can optionally pass a bearer token:

```bash
BASE_URL="https://app.group-17-m7011e-ltu.se/" TARGET_PATH="/bookings/mine" TOKEN="your-token" k6 run load-test.js
```
