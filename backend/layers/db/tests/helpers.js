'use strict';

// Shared plumbing for db-layer tests: doc client pinned to DynamoDB Local with the
// SAME dummy identity the scripts use (sharedDb namespaces by region + credentials —
// a mismatch makes tests see an "empty" table), plus a require helper for the layer.

const path = require('path');

const dbModule = (name) =>
  require(path.join(__dirname, '..', 'nodejs', 'node_modules', 'db', name));

const { createLocalDocClient } = dbModule('client.js');
const { TEST_TABLE_NAME } = dbModule('schema.js');

module.exports = {
  dbModule,
  doc: createLocalDocClient(),
  TABLE: TEST_TABLE_NAME,
};
