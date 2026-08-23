'use strict';

// Key builders are the ONLY place key strings exist (docs/data-model.md §2).

const { dbModule } = require('./helpers');
const keys = dbModule('keys.js');

describe('db/keys builders (todo.md Step 13)', () => {
  test('item keys', () => {
    expect(keys.listingKeys('l1')).toEqual({ pk: 'LISTING#l1', sk: 'METADATA' });
    expect(keys.orderKeys('o1')).toEqual({ pk: 'ORDER#o1', sk: 'METADATA' });
    expect(keys.customerKeys('c1')).toEqual({ pk: 'CUSTOMER#c1', sk: 'METADATA' });
    expect(keys.statusEventKeys('o1', '2026-08-23T10:00:00Z')).toEqual({
      pk: 'ORDER#o1',
      sk: 'STATUSEVENT#2026-08-23T10:00:00Z',
    });
    expect(keys.paymentKeys('o1', 'pay_1')).toEqual({ pk: 'ORDER#o1', sk: 'PAYMENT#pay_1' });
  });

  test('listing GSI keys', () => {
    expect(keys.listingGsi1('PRE_ORDER', 'ACTIVE', '2026-08-23T09:00:00Z')).toEqual({
      gsi1pk: 'LISTINGTYPE#PRE_ORDER',
      gsi1sk: 'STATUS#ACTIVE#CREATED#2026-08-23T09:00:00Z',
    });
    expect(keys.listingGsi2('Daihatsu Tanto', 'l2')).toEqual({
      gsi2pk: 'MODEL#Daihatsu Tanto',
      gsi2sk: 'LISTING#l2',
    });
    expect(keys.listingGsi3('SOURCING_IN_PROGRESS', 'l2')).toEqual({
      gsi3pk: 'SOURCINGSTATUS#SOURCING_IN_PROGRESS',
      gsi3sk: 'LISTING#l2',
    });
  });

  test('customer email GSI lowercases the email', () => {
    expect(keys.customerGsi1('A@B.com', 'c1')).toEqual({
      gsi1pk: 'EMAIL#a@b.com',
      gsi1sk: 'CUSTOMER#c1',
    });
  });

  test('order GSI keys end with the order id (same-instant safety)', () => {
    expect(keys.orderGsi2('c1', '2026-08-23T10:00:00Z', 'o1')).toEqual({
      gsi2pk: 'CUSTOMER#c1',
      gsi2sk: 'ORDER#2026-08-23T10:00:00Z#o1',
    });
    expect(keys.orderGsi3('WON', '2026-08-23T11:00:00Z', 'o1')).toEqual({
      gsi3pk: 'ORDERSTATUS#WON',
      gsi3sk: 'ORDER#2026-08-23T11:00:00Z#o1',
    });
  });

  test('all storage attributes stay lowercase (docs/data-model.md principle 2)', () => {
    const items = [
      keys.listingKeys('x'), keys.orderKeys('x'), keys.customerKeys('x'),
      keys.listingGsi1('T', 'S', 't'), keys.listingGsi2('m', 'x'),
      keys.listingGsi3('S', 'x'), keys.customerGsi1('e', 'x'),
      keys.orderGsi2('c', 't', 'o'), keys.orderGsi3('S', 't', 'o'),
    ];
    for (const item of items) {
      for (const attr of Object.keys(item)) {
        expect(attr).toBe(attr.toLowerCase());
      }
    }
  });
});
