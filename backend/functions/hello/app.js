// Step 12 smoke-test handler — proves the HTTP API → Lambda path (unit-tested in app.test.js).
exports.handler = async (event) => {
  const requestId = event?.requestContext?.requestId ?? 'direct-invoke';
  return {
    statusCode: 200,
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ message: 'hello from keicarhub lambda', requestId }),
  };
};
