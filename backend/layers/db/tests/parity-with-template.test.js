'use strict';

// Prod-parity guard (AGENTS.md rule 4): infra/template.yaml's MainTable must be
// byte-for-byte equivalent to the canonical schema module used by DynamoDB Local
// and the Jest table. Drift fails the suite.

const fs = require('fs');
const path = require('path');
const yaml = require('js-yaml');

const { dbModule } = require('./helpers');
const { tableDefinition } = dbModule('schema.js');

// CloudFormation intrinsic tags used anywhere in the template → plain values.
// If a NEW tag appears, js-yaml throws "unknown tag" — extend this list.
// NOTE: pinned to js-yaml v4 (see backend/package.json) — v5 rewrote this whole API.
const cfTypes = [
  ['!Sub', 'scalar'], ['!Ref', 'scalar'], ['!GetAtt', 'scalar'], ['!GetAZs', 'scalar'],
  ['!Equals', 'sequence'], ['!Join', 'sequence'], ['!If', 'sequence'], ['!FindInMap', 'sequence'],
].map(([tag, kind]) => new yaml.Type(tag, { kind, construct: (data) => data }));
const cfSchema = yaml.DEFAULT_SCHEMA.extend(cfTypes);

const templatePath = path.join(__dirname, '..', '..', '..', '..', 'infra', 'template.yaml');
const template = yaml.load(fs.readFileSync(templatePath, 'utf8'), { schema: cfSchema });
const live = template.Resources.MainTable.Properties;
const want = tableDefinition('irrelevant-name');

const byName = (list) => Object.fromEntries(list.map((x) => [x.AttributeName, x]));
const gsiMap = (gsis) =>
  Object.fromEntries(
    gsis.map((g) => [g.IndexName, { KeySchema: g.KeySchema, Projection: g.Projection }]),
  );

describe('template.yaml MainTable ≡ db/schema.js (todo.md Steps 14/15)', () => {
  test('attribute definitions match', () => {
    expect(byName(live.AttributeDefinitions)).toEqual(byName(want.AttributeDefinitions));
  });

  test('table key schema matches', () => {
    expect(live.KeySchema).toEqual(want.KeySchema);
  });

  test('GSI names, key schemas and projections match', () => {
    expect(gsiMap(live.GlobalSecondaryIndexes)).toEqual(gsiMap(want.GlobalSecondaryIndexes));
  });

  test('billing mode is PAY_PER_REQUEST in both', () => {
    expect(live.BillingMode).toBe('PAY_PER_REQUEST');
    expect(want.BillingMode).toBe('PAY_PER_REQUEST');
  });
});
