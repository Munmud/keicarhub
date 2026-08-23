'use strict';

// The serializer is what todo.md Step 31's "no auction leakage" contract rides on.

const { dbModule } = require('./helpers');
const { stripInternal, toPublic, assertNoInternalLeak } = dbModule('serialize.js');

const item = {
  pk: 'LISTING#l1',
  sk: 'METADATA',
  listing_id: 'l1',
  model: 'Daihatsu Mira Cocoa',
  status: 'ACTIVE',
  internal_auction_site: 'AUCNET Kyoyuzaiko',
  internal_lot_no: '78711',
  internal_target_bid_yen: 60000,
  gsi1pk: 'LISTINGTYPE#PRE_ORDER',
  gsi1sk: 'STATUS#ACTIVE#CREATED#2026-08-23T09:00:00Z',
};

describe('db/serialize (docs/data-model.md principle 3)', () => {
  test('stripInternal removes every internal_* key and keeps the rest', () => {
    const out = stripInternal(item);
    expect(Object.keys(out).filter((k) => k.startsWith('internal_'))).toEqual([]);
    expect(out.pk).toBe('LISTING#l1'); // storage keys kept — stripInternal is for admin paths
    expect(out.model).toBe('Daihatsu Mira Cocoa');
  });

  test('toPublic removes internal_* AND storage keys', () => {
    const out = toPublic(item);
    expect(Object.keys(out).sort()).toEqual(['listing_id', 'model', 'status']);
  });

  test('toPublic handles null/undefined input', () => {
    expect(toPublic(undefined)).toBeUndefined();
    expect(toPublic(null)).toBeNull();
  });

  test('assertNoInternalLeak throws on a nested internal field', () => {
    expect(() =>
      assertNoInternalLeak({ body: { listing: { internal_lot_no: '78711' } } }, 'GET /listings'),
    ).toThrow(/internal field leaked into GET \/listings/);
  });

  test('assertNoInternalLeak passes clean payloads', () => {
    expect(() =>
      assertNoInternalLeak({ body: { listing: { model: 'Tanto', photos: ['p1'] } } }),
    ).not.toThrow();
  });
});
