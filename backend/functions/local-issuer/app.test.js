// TDD red-first: written BEFORE app.js exists (todo.md Step 6 — local mock JWT issuer).
// Contract: tokens must mimic a Cognito ID token's claim shape (docs/decisions/local-auth.md).
const { jwtVerify } = require('jose');

const { handler } = require('./app');

const SECRET = 'local-dev-only-secret';
const ISSUER = 'https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool';
const AUDIENCE = 'local-client';
const event = (body) => ({ body: JSON.stringify(body) });

beforeEach(() => {
  process.env.LOCAL_JWT_SECRET = SECRET;
  process.env.TOKEN_ISSUER = ISSUER;
  process.env.TOKEN_AUDIENCE = AUDIENCE;
});

describe('local-issuer handler', () => {
  it('issues a verifiable HS256 JWS compact token for a valid email', async () => {
    const res = await handler(event({ email: 'demo@keicarhub.local' }));
    expect(res.statusCode).toBe(200);
    const { token } = JSON.parse(res.body);
    expect(token.split('.')).toHaveLength(3);
    const { protectedHeader, payload } = await jwtVerify(token, new TextEncoder().encode(SECRET), {
      issuer: ISSUER,
      audience: AUDIENCE,
    });
    expect(protectedHeader.alg).toBe('HS256');
    expect(payload.email).toBe('demo@keicarhub.local');
  });

  it('mimics the Cognito ID-token claim shape', async () => {
    const res = await handler(event({ email: 'demo@keicarhub.local' }));
    const { token } = JSON.parse(res.body);
    const { payload } = await jwtVerify(token, new TextEncoder().encode(SECRET), {
      issuer: ISSUER,
      audience: AUDIENCE,
    });
    expect(payload.token_use).toBe('id');
    expect(payload['cognito:username']).toBe('demo@keicarhub.local');
    expect(payload['cognito:groups']).toEqual(['customers']);
    expect(payload.sub).toMatch(/[0-9a-f-]{36}/);
    expect(payload.exp - payload.iat).toBe(3600);
  });

  it('honors an explicit groups claim (e.g. staff) for role testing', async () => {
    const res = await handler(event({ email: 'staff@keicarhub.local', groups: ['staff'] }));
    const { token } = JSON.parse(res.body);
    const { payload } = await jwtVerify(token, new TextEncoder().encode(SECRET), {
      issuer: ISSUER,
      audience: AUDIENCE,
    });
    expect(payload['cognito:groups']).toEqual(['staff']);
  });

  it('rejects a missing email with 400 and a JSON error body', async () => {
    const res = await handler(event({}));
    expect(res.statusCode).toBe(400);
    expect(JSON.parse(res.body).error).toMatch(/email/i);
  });

  it('rejects a malformed JSON body with 400', async () => {
    const res = await handler({ body: '{not-json' });
    expect(res.statusCode).toBe(400);
  });
});
