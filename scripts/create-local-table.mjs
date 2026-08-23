#!/usr/bin/env node
// Creates the keicarhub single table in DynamoDB Local from the CANONICAL schema module
// (backend/layers/db/nodejs/node_modules/db/schema.js) — the same definition the SAM
// template mirrors and Jest parity-tests (todo.md Steps 14/15/20).
//
// Idempotent: skips creation when the table exists with the current schema.
// If the existing table's schema has drifted (e.g. the pre-Section-B skeleton without
// GSIs), it is DELETED and recreated — local dev data is in-memory and disposable.
//
// DynamoDB Local -sharedDb namespaces data by (region + credentials); the identity
// below MUST match scripts/start-local-api.ps1 or sam local functions see an "empty" DB.

'use strict';

import { createRequire } from 'module';
import path from 'path';
import { fileURLToPath } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const requireFromLayer = createRequire(
  path.join(here, '..', 'backend', 'layers', 'db', 'nodejs', 'node_modules', 'db', 'schema.js'),
);
const {
  DynamoDBClient,
  DescribeTableCommand,
  CreateTableCommand,
  DeleteTableCommand,
} = requireFromLayer('@aws-sdk/client-dynamodb');
const { tableDefinition } = requireFromLayer('./schema.js');

const TABLE_NAME = 'keicarhub-local-main';
const client = new DynamoDBClient({
  endpoint: 'http://localhost:8000',
  region: 'ap-northeast-1',
  credentials: { accessKeyId: 'local', secretAccessKey: 'local' },
});

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const normAttrs = (attrs) =>
  [...attrs].sort((a, b) => a.AttributeName.localeCompare(b.AttributeName));
const normKeys = (keys) =>
  keys.map((k) => `${k.AttributeName}:${k.KeyType}`).join('|');
const normGsis = (gsis) =>
  [...gsis]
    .sort((a, b) => a.IndexName.localeCompare(b.IndexName))
    .map((g) => `${g.IndexName}[${normKeys(g.KeySchema)}]+${g.Projection.ProjectionType}`);

const schemaMatches = (live) => {
  const want = tableDefinition(TABLE_NAME);
  return (
    JSON.stringify(normAttrs(live.AttributeDefinitions)) ===
      JSON.stringify(normAttrs(want.AttributeDefinitions)) &&
    normKeys(live.KeySchema) === normKeys(want.KeySchema) &&
    JSON.stringify(normGsis(live.GlobalSecondaryIndexes || [])) ===
      JSON.stringify(normGsis(want.GlobalSecondaryIndexes))
  );
};

const describe = async (name) => {
  try {
    const { Table } = await client.send(new DescribeTableCommand({ TableName: name }));
    return Table;
  } catch (err) {
    if (err.name === 'ResourceNotFoundException') return undefined;
    throw new Error(
      `DynamoDB Local not reachable on http://localhost:8000 — run "docker compose up -d" first. (${err.message})`,
    );
  }
};

const waitForActive = async () => {
  for (let i = 0; i < 50; i += 1) {
    const table = await describe(TABLE_NAME); // throws if the emulator dies mid-create
    const gsisOk = (table.GlobalSecondaryIndexes || []).every((g) => g.IndexStatus === 'ACTIVE');
    if (table.TableStatus === 'ACTIVE' && gsisOk) return table;
    await sleep(200);
  }
  throw new Error(`Timed out waiting for ${TABLE_NAME} to become ACTIVE`);
};

(async () => {
  const existing = await describe(TABLE_NAME);
  if (existing) {
    if (schemaMatches(existing)) {
      console.log(`Table ${TABLE_NAME} already exists with the current schema - nothing to do.`);
      console.log(`GSIs: ${(existing.GlobalSecondaryIndexes || []).map((g) => g.IndexName).join(', ')}`);
      return;
    }
    console.log(`Table ${TABLE_NAME} exists but its schema drifted (pre-Section-B skeleton?) - recreating.`);
    console.log('(Local dev data is in-memory and disposable.)');
    await client.send(new DeleteTableCommand({ TableName: TABLE_NAME }));
    await sleep(500);
  }

  await client.send(new CreateTableCommand(tableDefinition(TABLE_NAME)));
  const table = await waitForActive();
  console.log(`Table ${TABLE_NAME} ready. GSIs: ${(table.GlobalSecondaryIndexes || [])
    .map((g) => g.IndexName)
    .join(', ')}`);
})().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
