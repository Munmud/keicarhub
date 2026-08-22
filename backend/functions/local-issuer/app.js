// LOCAL-ONLY mock token issuer (todo.md Step 6 — see docs/decisions/local-auth.md).
// Issues HS256 JWTs with a Cognito ID-token claim shape so the rest of the app treats them
// identically to real Cognito tokens. This function is Condition: IsLocal in infra/template.yaml
// and is physically absent from prod deployments.
const crypto = require('crypto');
const { SignJWT } = require('jose');

const TOKEN_TTL_SECONDS = 3600;
const DEFAULT_ISSUER = 'https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool';
const DEFAULT_AUDIENCE = 'local-client';

function parseBody(event) {
  let body = event?.body ?? '{}';
  if (typeof body === 'string') {
    try {
      body = JSON.parse(body);
    } catch {
      const err = new Error('request body must be valid JSON');
      err.statusCode = 400;
      throw err;
    }
  }
  if (!body || typeof body.email !== 'string' || !body.email.includes('@')) {
    const err = new Error('email is required');
    err.statusCode = 400;
    throw err;
  }
  return body;
}

exports.handler = async (event) => {
  try {
    const body = parseBody(event);
    const secret = new TextEncoder().encode(process.env.LOCAL_JWT_SECRET ?? 'local-dev-only-secret');
    const now = Math.floor(Date.now() / 1000);

    const token = await new SignJWT({
      token_use: 'id',
      email: body.email,
      'cognito:username': body.email,
      'cognito:groups': Array.isArray(body.groups) ? body.groups : ['customers'],
    })
      .setProtectedHeader({ alg: 'HS256' })
      .setSubject(crypto.randomUUID())
      .setIssuer(process.env.TOKEN_ISSUER ?? DEFAULT_ISSUER)
      .setAudience(process.env.TOKEN_AUDIENCE ?? DEFAULT_AUDIENCE)
      .setIssuedAt(now)
      .setExpirationTime(now + TOKEN_TTL_SECONDS)
      .sign(secret);

    return {
      statusCode: 200,
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ token }),
    };
  } catch (err) {
    return {
      statusCode: err.statusCode ?? 500,
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ error: err.message }),
    };
  }
};
