import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL || 'https://app.group-17-m7011e-ltu.se/'
const path = __ENV.TARGET_PATH || '/';
const target = `${baseUrl}${path.startsWith('/') ? path : `/${path}`}`;
const headers = __ENV.TOKEN
  ? { Authorization: `Bearer ${__ENV.TOKEN}` }
  : {};

export const options = {
  scenarios: {
    capacity_ramp: {
      executor: 'ramping-arrival-rate',
      startRate: 10,
      timeUnit: '1s',
      preAllocatedVUs: 100,
      maxVUs: 1000,
      stages: [
        { duration: '1m', target: 10 },
        { duration: '1m', target: 25 },
        { duration: '1m', target: 50 },
        { duration: '1m', target: 100 },
        { duration: '1m', target: 200 },
        { duration: '1m', target: 400 },
      ],
      gracefulStop: '10s',
    },
  },
  thresholds: {
    http_req_duration: [
      { threshold: 'p(95)<1000', abortOnFail: true, delayAbortEval: '30s' },
    ],
    http_req_failed: [
      { threshold: 'rate<0.0001', abortOnFail: true, delayAbortEval: '10s' },
    ],
  },
};

export default function () {
  const response = http.get(target, {
    headers,
    tags: { endpoint: path },
  });
  check(response, {
    'response status is below 400': (res) => res.status < 400,
  });
}
