// TDD red-first: written BEFORE app.js exists (todo.md Steps 6 + 9).
// Verifies the Step 8 contract: local stage overrides the DynamoDB endpoint via env, prod does not.
const mockSend = jest.fn();

jest.mock('@aws-sdk/client-dynamodb', () => ({
  DynamoDBClient: jest.fn(() => ({ send: mockSend })),
  DescribeTableCommand: jest.fn((input) => input),
}));

const { handler } = require('./app');
const { DynamoDBClient } = require('@aws-sdk/client-dynamodb');

describe('health handler', () => {
  beforeEach(() => {
    mockSend.mockReset();
    DynamoDBClient.mockClear();
    delete process.env.DYNAMO_ENDPOINT;
    process.env.TABLE_NAME = 'keicarhub-local-main';
  });

  it('returns 200 ok with the table name and item count', async () => {
    mockSend.mockResolvedValue({ Table: { TableName: 'keicarhub-local-main', ItemCount: 3 } });
    const res = await handler({});
    expect(res.statusCode).toBe(200);
    expect(res.headers).toMatchObject({ 'content-type': 'application/json' });
    expect(JSON.parse(res.body)).toEqual({ status: 'ok', table: 'keicarhub-local-main', itemCount: 3 });
  });

  it('points the client at DYNAMO_ENDPOINT when set (local stage)', async () => {
    process.env.DYNAMO_ENDPOINT = 'http://host.docker.internal:8000';
    mockSend.mockResolvedValue({ Table: { TableName: 'keicarhub-local-main', ItemCount: 0 } });
    await handler({});
    expect(DynamoDBClient).toHaveBeenCalledWith(
      expect.objectContaining({
        endpoint: 'http://host.docker.internal:8000',
        region: 'ap-northeast-1',
      })
    );
  });

  it('always pins an explicit region (DynamoDB Local -sharedDb namespaces by region+credentials)', async () => {
    mockSend.mockResolvedValue({ Table: { TableName: 'keicarhub-local-main', ItemCount: 0 } });
    await handler({});
    expect(DynamoDBClient).toHaveBeenCalledWith({ region: 'ap-northeast-1' });
  });

  it('describes the table named by TABLE_NAME', async () => {
    mockSend.mockResolvedValue({ Table: { TableName: 'keicarhub-local-main', ItemCount: 0 } });
    await handler({});
    const { DescribeTableCommand } = require('@aws-sdk/client-dynamodb');
    expect(DescribeTableCommand).toHaveBeenCalledWith({ TableName: 'keicarhub-local-main' });
  });

  it('returns 500 with the error message when DynamoDB is unreachable', async () => {
    mockSend.mockRejectedValue(new Error('connection refused'));
    const res = await handler({});
    expect(res.statusCode).toBe(500);
    expect(JSON.parse(res.body).error).toBe('connection refused');
  });
});
