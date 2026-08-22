// Step 12 — verifies the full local loop in one shot:
//   frontend dev server (:5173) -> sam local HTTP API (:3000) -> DynamoDB Local (:8000)
// Pure Node (global fetch) — no SDK needed. Exits non-zero on any failure.
const API = process.env.API_BASE_URL ?? 'http://localhost:3000';
const WEB_ORIGIN = process.env.WEB_ORIGIN ?? 'http://localhost:5173';

const results = [];
async function step(name, fn) {
  try {
    const detail = await fn();
    results.push({ name, ok: true, detail });
    console.log(`PASS  ${name}${detail ? ` — ${detail}` : ''}`);
  } catch (err) {
    results.push({ name, ok: false, detail: err.message });
    console.error(`FAIL  ${name} — ${err.message}`);
  }
}

console.log(`Verifying local loop (API: ${API}, web: ${WEB_ORIGIN})\n`);

await step('GET /hello returns 200 with CORS for the dev origin', async () => {
  const res = await fetch(`${API}/hello`, { headers: { Origin: WEB_ORIGIN } });
  if (res.status !== 200) throw new Error(`status ${res.status}`);
  const allowOrigin = res.headers.get('access-control-allow-origin');
  if (!allowOrigin || !allowOrigin.includes('5173')) throw new Error(`missing CORS allow-origin (got '${allowOrigin}')`);
  const body = await res.json();
  if (!/keicarhub/i.test(body.message ?? '')) throw new Error(`unexpected message: ${body.message}`);
  return `message="${body.message}"`;
});

await step('GET /health reaches DynamoDB Local through sam local', async () => {
  const res = await fetch(`${API}/health`);
  if (res.status !== 200) throw new Error(`status ${res.status}`);
  const body = await res.json();
  if (body.status !== 'ok') throw new Error(`status field = ${body.status}`);
  if (body.table !== 'keicarhub-local-main') throw new Error(`wrong table: ${body.table}`);
  return `dynamo table="${body.table}" itemCount=${body.itemCount}`;
});

await step('POST /local-auth/token issues a Cognito-shaped JWT', async () => {
  const res = await fetch(`${API}/local-auth/token`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', Origin: WEB_ORIGIN },
    body: JSON.stringify({ email: 'demo@keicarhub.local' }),
  });
  if (res.status !== 200) throw new Error(`status ${res.status}`);
  const body = await res.json();
  const parts = (body.token ?? '').split('.');
  if (parts.length !== 3) throw new Error('token is not a JWS compact token (expected 3 segments)');
  const payload = JSON.parse(Buffer.from(parts[1], 'base64url').toString('utf8'));
  for (const claim of ['sub', 'iss', 'aud', 'token_use', 'email', 'cognito:groups', 'iat', 'exp']) {
    if (!(claim in payload)) throw new Error(`missing claim '${claim}'`);
  }
  return `claims ok (sub=${payload.sub.slice(0, 8)}…, groups=${payload['cognito:groups'].join(',')})`;
});

await step('frontend dev server is serving the SPA', async () => {
  const res = await fetch(WEB_ORIGIN);
  if (res.status !== 200) throw new Error(`status ${res.status}`);
  const html = await res.text();
  if (!html.includes('<div id="root">')) throw new Error('unexpected HTML (missing #root mount point)');
  return `${WEB_ORIGIN} serves index.html`;
});

const failed = results.filter((r) => !r.ok).length;
console.log(`\n${results.length - failed}/${results.length} checks passed.`);
if (failed > 0) {
  console.error('Local loop FAILED. Ensure: docker compose up -d · table script · sam local start-api · npm run dev');
  process.exit(1);
}
console.log('Local loop OK: SPA -> sam local API -> DynamoDB Local all verified.');
