module.exports = {
  testEnvironment: 'node',
  roots: ['<rootDir>/functions', '<rootDir>/layers'],
  testMatch: ['**/*.test.js'],
  // Section B (todo.md Step 20): db-layer tests run against DynamoDB Local on a dedicated
  // keicarhub-test-main table, recreated per run. Requires `docker compose up -d`.
  globalSetup: '<rootDir>/layers/db/tests/global-setup.js',
  globalTeardown: '<rootDir>/layers/db/tests/global-teardown.js',
};
