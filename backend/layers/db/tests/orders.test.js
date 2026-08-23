'use strict';

// Orders data-access layer (todo.md Step 17) — CRUD + status machine, against DynamoDB Local.

const { dbModule, doc, TABLE } = require('./helpers');
const orders = dbModule('orders.js');

const base = (over = {}) => ({
  customer_id: 'c-1',
  listing_id: 'l-1',
  listing_type: 'PRE_ORDER',
  order_kind: 'DEPOSIT',
  deposit_amount_yen: 18630,
  total_amount_yen: 124202,
  ...over,
});

describe('db/orders create + read (todo.md Step 17)', () => {
  test('createOrder writes order AND initial status event, keyed correctly', async () => {
    const { order } = await orders.createOrder(
      doc,
      TABLE,
      base({ order_id: 'o-1', created_at: '2026-08-23T10:00:00Z' }),
    );
    expect(order.pk).toBe('ORDER#o-1');
    expect(order.internal_status).toBe('DEPOSIT_PAID');
    expect(order.gsi2sk).toBe('ORDER#2026-08-23T10:00:00Z#o-1');
    expect(order.gsi3pk).toBe('ORDERSTATUS#DEPOSIT_PAID');

    const history = await orders.getOrderStatusHistory(doc, TABLE, 'o-1');
    expect(history).toHaveLength(1);
    expect(history[0]).toMatchObject({
      pk: 'ORDER#o-1',
      from_status: null,
      to_status: 'DEPOSIT_PAID',
      changed_by: 'SYSTEM',
    });
  });

  test('createOrder validates kind/type consistency and required deposit', async () => {
    await expect(
      orders.createOrder(doc, TABLE, base({ listing_type: 'IN_STOCK', order_kind: 'DEPOSIT' })),
    ).rejects.toThrow(/FULL_PAYMENT/);
    await expect(
      orders.createOrder(doc, TABLE, { ...base(), deposit_amount_yen: undefined }),
    ).rejects.toThrow(/deposit_amount_yen/);
  });

  test('getOrder public shape: derived label, no internal_status, no storage keys', async () => {
    await orders.createOrder(doc, TABLE, base({ order_id: 'o-2' }));
    const pub = await orders.getOrder(doc, TABLE, 'o-2');
    expect(pub.status_label).toBe('Deposit Received');
    expect(pub.internal_status).toBeUndefined();
    expect(pub.pk).toBeUndefined();
    expect(pub.gsi3pk).toBeUndefined();

    const staff = await orders.getOrder(doc, TABLE, 'o-2', { includeInternal: true });
    expect(staff.internal_status).toBe('DEPOSIT_PAID');
  });

  test('getOrder returns undefined for unknown ids', async () => {
    expect(await orders.getOrder(doc, TABLE, 'ghost')).toBeUndefined();
  });

  test('listOrdersByCustomer returns the customer orders newest first', async () => {
    await orders.createOrder(doc, TABLE, base({ order_id: 'o-a', customer_id: 'c-list', created_at: '2026-08-01T00:00:00Z' }));
    await orders.createOrder(doc, TABLE, base({ order_id: 'o-b', customer_id: 'c-list', created_at: '2026-08-05T00:00:00Z' }));
    const rows = await orders.listOrdersByCustomer(doc, TABLE, 'c-list');
    expect(rows.map((r) => r.order_id)).toEqual(['o-b', 'o-a']);
    expect(rows.every((r) => r.internal_status === undefined)).toBe(true); // public shape
  });

  test('listOrdersByStatus returns the staff queue (internal fields included)', async () => {
    await orders.createOrder(doc, TABLE, base({ order_id: 'o-q' }));
    const rows = await orders.listOrdersByStatus(doc, TABLE, 'DEPOSIT_PAID');
    expect(rows.map((r) => r.order_id)).toContain('o-q');
    expect(rows.find((r) => r.order_id === 'o-q').internal_status).toBe('DEPOSIT_PAID');
  });
});

describe('db/orders status machine (todo.md Step 17 / labels per Step 38)', () => {
  test('happy path DEPOSIT_PAID → SOURCING_IN_PROGRESS → WON; history and gsi3 follow', async () => {
    await orders.createOrder(doc, TABLE, base({ order_id: 'o-t' }));

    const sourcing = await orders.transitionStatus(doc, TABLE, {
      orderId: 'o-t',
      toStatus: 'SOURCING_IN_PROGRESS',
      changedBy: 'staff-1',
      note: 'bid submitted',
    });
    expect(sourcing.internal_status).toBe('SOURCING_IN_PROGRESS');

    const won = await orders.transitionStatus(doc, TABLE, {
      orderId: 'o-t',
      toStatus: 'WON',
      changedBy: 'staff-1',
    });
    expect(won.internal_status).toBe('WON');
    expect(won.gsi3pk).toBe('ORDERSTATUS#WON');

    const pub = await orders.getOrder(doc, TABLE, 'o-t');
    expect(pub.status_label).toBe('Car Secured');

    const history = await orders.getOrderStatusHistory(doc, TABLE, 'o-t');
    expect(history.map((h) => h.to_status)).toEqual([
      'DEPOSIT_PAID',
      'SOURCING_IN_PROGRESS',
      'WON',
    ]);
    expect(history[1].from_status).toBe('DEPOSIT_PAID');
    expect(history[1].changed_by).toBe('staff-1');
    expect(history[1].note).toBe('bid submitted');

    const stillOldQueue = await orders.listOrdersByStatus(doc, TABLE, 'DEPOSIT_PAID');
    expect(stillOldQueue.find((r) => r.order_id === 'o-t')).toBeUndefined();
  });

  test('invalid transitions are rejected with the allowed next states and change nothing', async () => {
    await orders.createOrder(doc, TABLE, base({ order_id: 'o-bad' }));
    await expect(
      orders.transitionStatus(doc, TABLE, { orderId: 'o-bad', toStatus: 'DELIVERED', changedBy: 's' }),
    ).rejects.toThrow(/allowed/);
    const after = await orders.getOrder(doc, TABLE, 'o-bad', { includeInternal: true });
    expect(after.internal_status).toBe('DEPOSIT_PAID');
    expect(await orders.getOrderStatusHistory(doc, TABLE, 'o-bad')).toHaveLength(1);
  });

  test('unknown target status and unknown order are rejected', async () => {
    await orders.createOrder(doc, TABLE, base({ order_id: 'o-x' }));
    await expect(
      orders.transitionStatus(doc, TABLE, { orderId: 'o-x', toStatus: 'TELEPORTED', changedBy: 's' }),
    ).rejects.toThrow(/status/);
    await expect(
      orders.transitionStatus(doc, TABLE, { orderId: 'ghost', toStatus: 'WON', changedBy: 's' }),
    ).rejects.toThrow(/not found/);
  });

  test('every internal status maps to a public label (single source of truth)', () => {
    const labels = orders.ORDER_STATUS_LABELS;
    for (const status of Object.keys(orders.ALLOWED_TRANSITIONS)) {
      expect(typeof labels[status]).toBe('string');
      expect(labels[status].length).toBeGreaterThan(0);
    }
    expect(labels.LOST).toBe('Car Unavailable');
  });
});
