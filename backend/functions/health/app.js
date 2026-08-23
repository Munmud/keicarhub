// Health handler — proves the Lambda → DynamoDB path (todo.md Step 12).
// Step 8 contract: local stage sets DYNAMO_ENDPOINT (DynamoDB Local); prod leaves it unset so the
// SDK uses the real AWS endpoint. Same code, different config.
// Region is ALWAYS explicit: DynamoDB Local with -sharedDb namespaces data by (region + credentials),
// and sam local containers may not inherit the shell's region — pinning it keeps namespaces aligned.
const { DynamoDBClient, DescribeTableCommand } = require('@aws-sdk/client-dynamodb');

exports.createClient = () =>
  new DynamoDBClient({
    ...(process.env.DYNAMO_ENDPOINT ? { endpoint: process.env.DYNAMO_ENDPOINT } : {}),
    region: process.env.AWS_REGION || 'ap-northeast-1',
  });

exports.handler = async () => {
  try {
    const { Table } = await exports
      .createClient()
      .send(new DescribeTableCommand({ TableName: process.env.TABLE_NAME }));
    return {
      statusCode: 200,
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ status: 'ok', table: Table.TableName, itemCount: Table.ItemCount }),
    };
  } catch (err) {
    return {
      statusCode: 500,
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ error: err.message }),
    };
  }
};
