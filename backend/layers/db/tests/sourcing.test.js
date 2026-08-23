'use strict';

// Internal sourcing-field helpers (todo.md Step 19) — the ONLY module that reads or
// writes auction/sourcing internals. Kept separate so proving they never reach public
// code paths (todo.md Step 31/74) is a matter of inspecting imports, not hunting calls.

const { dbModule, doc, TABLE } = require('./helpers');
const listings = dbModule('listings.js');
const sourcing = dbModule('sourcing.js');

const seedListing = async (id) =>
  listings.createListing(doc, TABLE, {
    listing_id: id,
    model: 'Daihatsu Mira Cocoa',
    listing_type: 'PRE_ORDER',
    estimated_total_price_yen: 124202,
    internal_auction_site: 'AUCNET Kyoyuzaiko',
    internal_lot_no: '78711',
    internal_negotiation_deadline: '2026-09-14T23:59',
    internal_target_bid_yen: 60000,
    internal_sourcing_notes: 'check panels',
  });

describe('db/sourcing (todo.md Step 19)', () => {
  test('getSourcing returns ONLY listing_id + internal_* fields', async () => {
    await seedListing('l-s1');
    const view = await sourcing.getSourcing(doc, TABLE, 'l-s1');
    expect(view.listing_id).toBe('l-s1');
    expect(view.internal_auction_site).toBe('AUCNET Kyoyuzaiko');
    expect(view.internal_lot_no).toBe('78711');
    expect(view.internal_target_bid_yen).toBe(60000);
    const keys = Object.keys(view);
    expect(keys.filter((k) => !k.startsWith('internal_') && k !== 'listing_id')).toEqual([]);
  });

  test('getSourcing returns undefined for unknown listings', async () => {
    expect(await sourcing.getSourcing(doc, TABLE, 'ghost')).toBeUndefined();
  });

  test('updateSourcing patches sourcing fields only', async () => {
    await seedListing('l-s2');
    const updated = await sourcing.updateSourcing(doc, TABLE, 'l-s2', {
      internal_target_bid_yen: 62000,
      internal_sourcing_notes: 'raised ceiling after inspection',
      internal_vehicle_location: 'Shizuoka / Hamamatsu-shi',
    });
    expect(updated.internal_target_bid_yen).toBe(62000);
    expect(updated.internal_sourcing_notes).toBe('raised ceiling after inspection');
    expect(updated.internal_auction_site).toBe('AUCNET Kyoyuzaiko'); // untouched fields survive
  });

  test('updateSourcing refuses public fields and internal_sourcing_status', async () => {
    await seedListing('l-s3');
    await expect(
      sourcing.updateSourcing(doc, TABLE, 'l-s3', { model: 'Daihatsu Tanto' }),
    ).rejects.toThrow(/internal_/);
    await expect(
      sourcing.updateSourcing(doc, TABLE, 'l-s3', { internal_sourcing_status: 'WON' }),
    ).rejects.toThrow(/updateSourcingStatus/);
    await expect(sourcing.updateSourcing(doc, TABLE, 'ghost', { internal_lot_no: '1' })).rejects.toThrow(
      /not found/,
    );
  });

  test('updateSourcingStatus validates the enum and moves the listing between staff queues', async () => {
    await seedListing('l-s4');
    const updated = await sourcing.updateSourcingStatus(doc, TABLE, 'l-s4', 'WON');
    expect(updated.internal_sourcing_status).toBe('WON');
    expect(updated.gsi3pk).toBe('SOURCINGSTATUS#WON');

    const wonQueue = await sourcing.listListingsBySourcingStatus(doc, TABLE, 'WON');
    expect(wonQueue.map((r) => r.listing_id)).toContain('l-s4');
    const inProgress = await sourcing.listListingsBySourcingStatus(
      doc,
      TABLE,
      'SOURCING_IN_PROGRESS',
    );
    expect(inProgress.find((r) => r.listing_id === 'l-s4')).toBeUndefined();

    await expect(
      sourcing.updateSourcingStatus(doc, TABLE, 'l-s4', 'MAYBE'),
    ).rejects.toThrow(/SOURCING_IN_PROGRESS/);
  });

  test('the staff queue view includes internal fields (it is staff-only by construction)', async () => {
    await seedListing('l-s5');
    const queue = await sourcing.listListingsBySourcingStatus(
      doc,
      TABLE,
      'SOURCING_IN_PROGRESS',
    );
    const row = queue.find((r) => r.listing_id === 'l-s5');
    expect(row.internal_auction_site).toBe('AUCNET Kyoyuzaiko');
  });
});
