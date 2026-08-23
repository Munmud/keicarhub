'use strict';

// Jest globalSetup (todo.md Step 20): recreates the DEDICATED test table in DynamoDB
// Local from the canonical schema module. Never touches keicarhub-local-main.

const path = require('path');

const layerRoot = path.join(__dirname, '..', 'nodejs', 'node_modules');
const {
  DynamoDBClient,
  CreateTableCommand,
  DeleteTableCommand,
  DescribeTableCommand,
} = require(path.join(layerRoot, '@aws-sdk', 'client-dynamodb'));
const { tableDefinition, TEST_TABLE_NAME } = require(path.join(layerRoot, 'db', 'schema.js'));
const { LOCAL_DYNAMO } = require(path.join(layerRoot, 'db', 'client.js'));

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

module.exports = async () => {
  const client = new DynamoDBClient(LOCAL_DYNAMO);

  // Recreate from scratch every run — tests are free to write anything.
  try {
    await client.send(new DescribeTableCommand({ TableName: TEST_TABLE_NAME }));
    await client.send(new DeleteTableCommand({ TableName: TEST_TABLE_NAME }));
    await sleep(300); // let DynamoDB Local finish the delete before recreating
  } catch (err) {
    if (err.name !== 'ResourceNotFoundException') {
      throw new Error(
        `DynamoDB Local not reachable at ${LOCAL_DYNAMO.endpoint} — run "docker compose up -d" first. (${err.message})`,
      );
    }
  }

  try {
    await client.send(new CreateTableCommand(tableDefinition(TEST_TABLE_NAME)));
  } catch (err) {
    throw new Error(`Failed to create ${TEST_TABLE_NAME}: ${err.message}`);
  }

  for (let i = 0; i < 50; i += 1) {
    const { Table } = await client.send(new DescribeTableCommand({ TableName: TEST_TABLE_NAME }));
    const gsisActive = (Table.GlobalSecondaryIndexes || []).every(
      (g) => g.IndexStatus === 'ACTIVE',
    );
    if (Table.TableStatus === 'ACTIVE' && gsisActive) {
      console.log(
        `[global-setup] ${TEST_TABLE_NAME} ACTIVE; GSIs: ${(Table.GlobalSecondaryIndexes || [])
          .map((g) => g.IndexName)
          .join(', ')}`,
      );
      return;
    }
    await sleep(200);
  }
  throw new Error(`Timed out waiting for ${TEST_TABLE_NAME} to become ACTIVE`);
};
