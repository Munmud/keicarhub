// TDD red-first: this test is written BEFORE app.js exists (todo.md Step 9).
const { handler } = require('./app');

describe('hello handler', () => {
  it('returns 200 with a JSON body containing a keicarhub message', async () => {
    const res = await handler({ requestContext: { requestId: 'req-123' } });
    expect(res.statusCode).toBe(200);
    expect(res.headers).toMatchObject({ 'content-type': 'application/json' });
    const body = JSON.parse(res.body);
    expect(body.message).toMatch(/keicarhub/i);
  });

  it('echoes the API request id for request tracing', async () => {
    const res = await handler({ requestContext: { requestId: 'req-123' } });
    const body = JSON.parse(res.body);
    expect(body.requestId).toBe('req-123');
  });

  it('does not crash when requestContext is missing (direct invoke)', async () => {
    const res = await handler({});
    expect(res.statusCode).toBe(200);
  });
});
