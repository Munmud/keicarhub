// TDD red-first: written BEFORE api.js exists (todo.md Steps 9 + 11 conventions).
// Contract: one place owns the API base URL (env-driven), helpers hit the smoke endpoints.
import { afterEach, describe, expect, it, vi } from 'vitest';

const mockFetch = vi.fn();
vi.stubGlobal('fetch', mockFetch);

// The module reads import.meta.env at import time, so re-import it per test with a stubbed env.
async function loadApi(base) {
  if (base === undefined) {
    vi.unstubAllEnvs();
  } else {
    vi.stubEnv('VITE_API_BASE_URL', base);
  }
  vi.resetModules();
  return import('./api');
}

afterEach(() => {
  mockFetch.mockReset();
});

describe('api client', () => {
  it('targets the configured API base URL', async () => {
    const { API_BASE_URL } = await loadApi('http://api.test');
    expect(API_BASE_URL).toBe('http://api.test');
  });

  it('falls back to the local sam endpoint when the env var is absent', async () => {
    const { API_BASE_URL } = await loadApi(undefined);
    expect(API_BASE_URL).toBe('http://localhost:3000');
  });

  it('fetches and returns parsed JSON for an endpoint path', async () => {
    const { getJson } = await loadApi('http://api.test');
    mockFetch.mockResolvedValue({ ok: true, json: async () => ({ message: 'hi' }) });
    const data = await getJson('/hello');
    expect(mockFetch).toHaveBeenCalledWith('http://api.test/hello');
    expect(data).toEqual({ message: 'hi' });
  });

  it('throws with the HTTP status when the API responds non-2xx', async () => {
    const { getJson } = await loadApi('http://api.test');
    mockFetch.mockResolvedValue({ ok: false, status: 500 });
    await expect(getJson('/health')).rejects.toThrow('500');
  });

  it('exposes helpers for the smoke endpoints /hello and /health', async () => {
    const api = await loadApi('http://api.test');
    mockFetch.mockResolvedValue({ ok: true, json: async () => ({}) });
    await api.getHello();
    expect(mockFetch).toHaveBeenCalledWith('http://api.test/hello');
    await api.getHealth();
    expect(mockFetch).toHaveBeenCalledWith('http://api.test/health');
  });
});
