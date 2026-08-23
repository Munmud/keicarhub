'use strict';

// Listings data-access layer (todo.md Step 16) — runs against DynamoDB Local.

const { dbModule, doc, TABLE } = require('./helpers');
const listings = dbModule('listings.js');

const base = (over = {}) => ({
  model: 'Daihatsu Mira Cocoa',
  listing_type: 'PRE_ORDER',
  estimated_total_price_yen: 124202,
  ...over,
});

describe('db/listings (todo.md Step 16)', () => {
  test('createListing builds keys + GSIs and defaults status/sourcing status', async () => {
    const item = await listings.createListing(doc, TABLE, base({ listing_id: 'l-1' }));
    expect(item.pk).toBe('LISTING#l-1');
    expect(item.sk).toBe('METADATA');
    expect(item.status).toBe('ACTIVE');
    expect(item.gsi1pk).toBe('LISTINGTYPE#PRE_ORDER');
    expect(item.gsi1sk).toMatch(/^STATUS#ACTIVE#CREATED#/);
    expect(item.gsi2pk).toBe('MODEL#Daihatsu Mira Cocoa');
    expect(item.gsi3pk).toBe('SOURCINGSTATUS#SOURCING_IN_PROGRESS');
    expect(item.created_at).toEqual(item.updated_at);
  });

  test('createListing rejects an invalid listing_type and missing required fields', async () => {
    await expect(listings.createListing(doc, TABLE, base({ listing_type: 'SOLD' }))).rejects.toThrow(
      /listing_type/,
    );
    await expect(
      listings.createListing(doc, TABLE, { listing_type: 'IN_STOCK', model: 'x' }),
    ).rejects.toThrow(/estimated_total_price_yen/);
  });

  test('createListing refuses duplicate ids', async () => {
    await listings.createListing(doc, TABLE, base({ listing_id: 'l-dup' }));
    await expect(listings.createListing(doc, TABLE, base({ listing_id: 'l-dup' }))).rejects.toThrow(
      /already exists/,
    );
  });

  test('getListing public shape strips internal_* and storage keys; includeInternal keeps them', async () => {
    await listings.createListing(
      doc,
      TABLE,
      base({
        listing_id: 'l-2',
        internal_auction_site: 'AUCNET Kyoyuzaiko',
        internal_lot_no: '78711',
      }),
    );

    const pub = await listings.getListing(doc, TABLE, 'l-2');
    expect(pub.model).toBe('Daihatsu Mira Cocoa');
    expect(pub.pk).toBeUndefined();
    expect(pub.gsi1pk).toBeUndefined();
    expect(Object.keys(pub).filter((k) => k.startsWith('internal_'))).toEqual([]);

    const staff = await listings.getListing(doc, TABLE, 'l-2', { includeInternal: true });
    expect(staff.internal_auction_site).toBe('AUCNET Kyoyuzaiko');
    expect(staff.internal_lot_no).toBe('78711');
  });

  test('getListing returns undefined for unknown ids', async () => {
    expect(await listings.getListing(doc, TABLE, 'nope')).toBeUndefined();
  });

  test('listListings returns ACTIVE listings of the type, newest first', async () => {
    await listings.createListing(doc, TABLE, base({ listing_id: 'l-a', created_at: '2026-08-01T00:00:00Z' }));
    await listings.createListing(doc, TABLE, base({ listing_id: 'l-b', created_at: '2026-08-03T00:00:00Z' }));
    await listings.createListing(doc, TABLE, base({ listing_id: 'l-c', created_at: '2026-08-02T00:00:00Z' }));
    await listings.createListing(doc, TABLE, base({ listing_id: 'l-arch', status: 'ARCHIVED' }));

    const rows = await listings.listListings(doc, TABLE, { type: 'PRE_ORDER' });
    const ids = rows.map((r) => r.listing_id);
    expect(ids.indexOf('l-b')).toBeLessThan(ids.indexOf('l-c')); // newest fixture first…
    expect(ids.indexOf('l-c')).toBeLessThan(ids.indexOf('l-a')); // …oldest fixture last
    expect(ids).not.toContain('l-arch'); // ARCHIVED hidden
    expect(rows.every((r) => r.pk === undefined && r.gsi1pk === undefined)).toBe(true); // public shape
  });

  test('listListingsByModel filters by model and hides ARCHIVED', async () => {
    await listings.createListing(doc, TABLE, base({ listing_id: 'l-m1', model: 'Daihatsu Tanto' }));
    await listings.createListing(
      doc,
      TABLE,
      base({ listing_id: 'l-m2', model: 'Daihatsu Tanto', status: 'ARCHIVED' }),
    );
    const rows = await listings.listListingsByModel(doc, TABLE, 'Daihatsu Tanto');
    expect(rows.map((r) => r.listing_id)).toEqual(['l-m1']);
  });

  test('updateListing applies public patches, rebuilds GSI keys, preserves internals', async () => {
    await listings.createListing(
      doc,
      TABLE,
      base({ listing_id: 'l-u', internal_wholesale_price_yen: 55000, created_at: '2026-08-01T00:00:00Z' }),
    );
    const updated = await listings.updateListing(doc, TABLE, 'l-u', {
      listing_type: 'IN_STOCK',
      estimated_total_price_yen: 130000,
    });
    expect(updated.listing_type).toBe('IN_STOCK');
    expect(updated.estimated_total_price_yen).toBe(130000);
    expect(updated.gsi1pk).toBe('LISTINGTYPE#IN_STOCK'); // rebuilt
    expect(updated.gsi2pk).toBe('MODEL#Daihatsu Mira Cocoa'); // model untouched → kept
    expect(updated.internal_wholesale_price_yen).toBe(55000); // internals survive
    expect(updated.updated_at >= updated.created_at).toBe(true);
  });

  test('updateListing rejects unknown listings and refuses to patch internal fields', async () => {
    await expect(listings.updateListing(doc, TABLE, 'ghost', { model: 'x' })).rejects.toThrow(
      /not found/,
    );
    await listings.createListing(doc, TABLE, base({ listing_id: 'l-u2' }));
    await expect(
      listings.updateListing(doc, TABLE, 'l-u2', { internal_sourcing_status: 'WON' }),
    ).rejects.toThrow(/internal_/);
  });

  test('archiveListing soft-deletes and hides the listing from public lists', async () => {
    await listings.createListing(doc, TABLE, base({ listing_id: 'l-arch2' }));
    const archived = await listings.archiveListing(doc, TABLE, 'l-arch2');
    expect(archived.status).toBe('ARCHIVED');
    const rows = await listings.listListings(doc, TABLE, { type: 'PRE_ORDER' });
    expect(rows.find((r) => r.listing_id === 'l-arch2')).toBeUndefined();
    expect(await listings.getListing(doc, TABLE, 'l-arch2')).toBeDefined(); // still gettable
  });
});
