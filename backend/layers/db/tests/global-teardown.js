'use strict';

// Jest globalTeardown: drop the disposable test table. Never fatal — a stale
// keicarhub-test-main is harmless (global-setup recreates it next run).

const path = require('path');

const layerRoot = path.join(__dirname, '..', 'nodejs', 'node_modules');
const { DynamoDBClient, DeleteTableCommand } = require(
  path.join(layerRoot, '@aws-sdk', 'client-dynamodb'),
);
const { TEST_TABLE_NAME } = require(path.join(layerRoot, 'db', 'schema.js'));
const { LOCAL_DYNAMO } = require(path.join(layerRoot, 'db', 'client.js'));

module.exports = async () => {
  try {
    await new DynamoDBClient(LOCAL_DYNAMO).send(
      new DeleteTableCommand({ TableName: TEST_TABLE_NAME }),
    );
    console.log(`[global-teardown] ${TEST_TABLE_NAME} deleted`);
  } catch (err) {
    console.warn(`[global-teardown] could not delete ${TEST_TABLE_NAME} (${err.name}) — continuing`);
  }
};
