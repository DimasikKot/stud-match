import http from "k6/http";
import { check, sleep } from "k6";

const BASE_URL = __ENV.BASE_URL || "https://stud-match.mooo.com";
const API = `${BASE_URL}/backend/api/v1`;

const ADMIN_EMAIL = __ENV.K6_ADMIN_EMAIL || "";
const ADMIN_PASSWORD = __ENV.K6_ADMIN_PASSWORD || "";

const VUS = Number(__ENV.VUS || 10);
const DURATION = __ENV.DURATION || "60s";

const ENDPOINTS = [
  { path: "/students/?sort=fullname_asc", weight: 50, name: "students_list" },
  { path: "/users/", weight: 30, name: "teachers_list" },
  { path: "/skills/", weight: 20, name: "skills_list" },
];

const TOTAL_WEIGHT = ENDPOINTS.reduce((sum, e) => sum + e.weight, 0);

export const options = {
  noCookiesReset: true,
  scenarios: {
    business: {
      executor: "constant-vus",
      vus: VUS,
      duration: DURATION,
      exec: "businessFlow",
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<1000"],
  },
};

let loggedIn = false;

function login() {
  if (!ADMIN_EMAIL || !ADMIN_PASSWORD) {
    throw new Error("Set K6_ADMIN_EMAIL and K6_ADMIN_PASSWORD env vars");
  }
  sleep(Math.random() * 3);
  const res = http.post(
    `${API}/users/login`,
    JSON.stringify({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD }),
    { headers: { "Content-Type": "application/json" } },
  );
  loggedIn = check(res, { "login status 200": (r) => r.status === 200 });
  if (!loggedIn) {
    console.error(`login failed: status=${res.status} body=${res.body}`);
  }
  return loggedIn;
}

function pickEndpoint() {
  let roll = Math.random() * TOTAL_WEIGHT;
  for (const ep of ENDPOINTS) {
    roll -= ep.weight;
    if (roll <= 0) return ep;
  }
  return ENDPOINTS[0];
}

export function businessFlow() {
  if (!loggedIn && !login()) {
    sleep(5);
    return;
  }

  const ep = pickEndpoint();
  const res = http.get(`${API}${ep.path}`, {
    tags: { endpoint: ep.name },
  });
  check(res, {
    [`GET ${ep.name} 2xx`]: (r) => r.status >= 200 && r.status < 300,
  });

  sleep(Math.random() * 3 + 2);
}
