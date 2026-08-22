// Step 11 — single owner of the API base URL.
// Dev: VITE_API_BASE_URL (see .env.development → sam local on :3000).
// Phase 2: .env.production sets the CloudFront/API domain — same code, different config.
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:3000';

export async function getJson(path) {
  const res = await fetch(`${API_BASE_URL}${path}`);
  if (!res.ok) throw new Error(`GET ${path} failed: ${res.status}`);
  return res.json();
}

export const getHello = () => getJson('/hello');
export const getHealth = () => getJson('/health');
