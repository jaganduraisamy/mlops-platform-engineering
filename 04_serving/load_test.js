// Run:  k6 run 04_serving/load_test.js
// Other address:  k6 run -e URL=http://localhost:8001 04_serving/load_test.js
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  stages: [
    { duration: '10s', target: 10 },  // ramp up to 10 users
    { duration: '20s', target: 50 },  // hold 50 users
    { duration: '10s', target: 0 },   // ramp down
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],    // under 1% errors
    http_req_duration: ['p(95)<200'],  // 95% of requests under 200 ms
  },
};

const body = JSON.stringify({
  season: 2, yr: 1, mnth: 6, hr: 8, holiday: 0, weekday: 2,
  workingday: 1, weathersit: 1, temp: 0.6, atemp: 0.58, hum: 0.5, windspeed: 0.2,
});

export default function () {
  const res = http.post(`${__ENV.URL || 'http://localhost:8000'}/predict`, body, {
    headers: { 'Content-Type': 'application/json' },
  });
  check(res, { 'status is 200': (r) => r.status === 200 });
}
