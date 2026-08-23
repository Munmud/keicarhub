'use strict';

// Customers data-access layer (todo.md Step 18) — against DynamoDB Local.

const { dbModule, doc, TABLE } = require('./helpers');
const customers = dbModule('customers.js');

describe('db/customers (todo.md Step 18)', () => {
  test('createCustomer builds keys + email GSI and lowercases the email', async () => {
    const item = await customers.createCustomer(doc, TABLE, {
      customer_id: 'c-1',
      email: 'Tanaka@Example.jp',
      name: 'Tanaka',
    });
    expect(item.pk).toBe('CUSTOMER#c-1');
    expect(item.sk).toBe('METADATA');
    expect(item.email).toBe('tanaka@example.jp');
    expect(item.gsi1pk).toBe('EMAIL#tanaka@example.jp');
    expect(item.gsi1sk).toBe('CUSTOMER#c-1');
  });

  test('createCustomer validates email and name', async () => {
    await expect(customers.createCustomer(doc, TABLE, { email: 'nope' })).rejects.toThrow(/email/);
    await expect(
      customers.createCustomer(doc, TABLE, { email: 'a@b.jp' }),
    ).rejects.toThrow(/name/);
  });

  test('duplicate emails are refused', async () => {
    await customers.createCustomer(doc, TABLE, { email: 'dup@example.jp', name: 'A' });
    await expect(
      customers.createCustomer(doc, TABLE, { email: 'DUP@example.jp', name: 'B' }),
    ).rejects.toThrow(/already/);
  });

  test('getCustomerByEmail is case-insensitive; getCustomer returns the public shape', async () => {
    await customers.createCustomer(doc, TABLE, { customer_id: 'c-find', email: 'Find@Example.jp', name: 'Sato' });
    const hit = await customers.getCustomerByEmail(doc, TABLE, 'find@example.jp');
    expect(hit.customer_id).toBe('c-find');

    const pub = await customers.getCustomer(doc, TABLE, 'c-find');
    expect(pub.pk).toBeUndefined();
    expect(pub.gsi1pk).toBeUndefined();
    expect(pub.email).toBe('find@example.jp');
  });

  test('lookups return undefined for unknown email/id', async () => {
    expect(await customers.getCustomerByEmail(doc, TABLE, 'ghost@example.jp')).toBeUndefined();
    expect(await customers.getCustomer(doc, TABLE, 'ghost')).toBeUndefined();
  });

  test('updateCustomer patches fields and rebuilds the email GSI when the email changes', async () => {
    await customers.createCustomer(doc, TABLE, { customer_id: 'c-upd', email: 'old@example.jp', name: 'Old' });
    const updated = await customers.updateCustomer(doc, TABLE, 'c-upd', {
      email: 'New@Example.jp',
      phone: '090-1234-5678',
    });
    expect(updated.email).toBe('new@example.jp');
    expect(updated.gsi1pk).toBe('EMAIL#new@example.jp');
    expect(updated.name).toBe('Old');
    expect(await customers.getCustomerByEmail(doc, TABLE, 'old@example.jp')).toBeUndefined();
    expect(await customers.getCustomerByEmail(doc, TABLE, 'new@example.jp')).toBeDefined();
  });

  test('updateCustomer rejects unknown ids', async () => {
    await expect(
      customers.updateCustomer(doc, TABLE, 'ghost', { name: 'x' }),
    ).rejects.toThrow(/not found/);
  });
});
