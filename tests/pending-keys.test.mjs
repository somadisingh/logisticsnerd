import { describe, expect, it } from 'vitest';
import { PendingKeys } from '../src/pending-keys';

const ids = (n) => { let i = 0; return () => `key-${++i}`; };

describe('a command keeps its idempotency key until a refresh confirms it', () => {
  it('mints one key per identity and reuses it', () => {
    const keys = new PendingKeys(ids());
    const first = keys.keyFor('/receipts:{"quantity":5}');
    expect(keys.keyFor('/receipts:{"quantity":5}')).toBe(first);
  });

  it('gives different commands different keys', () => {
    const keys = new PendingKeys(ids());
    expect(keys.keyFor('/receipts:{"quantity":5}')).not.toBe(keys.keyFor('/receipts:{"quantity":6}'));
  });

  it('holds a key after the command succeeds', () => {
    const keys = new PendingKeys(ids());
    const key = keys.keyFor('/approve:{"id":3}');
    keys.remember('/approve:{"id":3}');
    expect(keys.keyFor('/approve:{"id":3}')).toBe(key);
  });

  it('keeps the key when the refresh fails, so a retry is the same command', () => {
    const keys = new PendingKeys(ids());
    const key = keys.keyFor('/receipts:{"quantity":5}');
    keys.remember('/receipts:{"quantity":5}');
    // the refresh threw, so settle() was never called
    expect(keys.keyFor('/receipts:{"quantity":5}')).toBe(key);
  });

  it('forgets the key once a refresh succeeds', () => {
    const keys = new PendingKeys(ids());
    const first = keys.keyFor('/receipts:{"quantity":5}');
    keys.remember('/receipts:{"quantity":5}');
    keys.settle();
    expect(keys.keyFor('/receipts:{"quantity":5}')).not.toBe(first);
  });

  it('leaves a key that was never sent alone', () => {
    const keys = new PendingKeys(ids());
    const held = keys.keyFor('/quotes:{"price":100}');
    keys.settle();
    expect(keys.keyFor('/quotes:{"price":100}')).toBe(held);
  });

  it('settles several commands at once', () => {
    const keys = new PendingKeys(ids());
    keys.keyFor('/a:{}'); keys.remember('/a:{}');
    keys.keyFor('/b:{}'); keys.remember('/b:{}');
    expect(keys.pendingCount).toBe(2);
    keys.settle();
    expect(keys.pendingCount).toBe(0);
  });

  it('settling twice changes nothing', () => {
    const keys = new PendingKeys(ids());
    keys.keyFor('/a:{}'); keys.remember('/a:{}');
    keys.settle();
    keys.settle();
    expect(keys.pendingCount).toBe(0);
  });

  it('ignores remembering an identity it never minted', () => {
    const keys = new PendingKeys(ids());
    keys.remember('/never-sent:{}');
    expect(() => keys.settle()).not.toThrow();
    expect(keys.pendingCount).toBe(0);
  });

  it('mints a distinct key for each of many commands', () => {
    const keys = new PendingKeys(ids());
    const minted = new Set(Array.from({ length: 50 }, (_, i) => keys.keyFor(`/cmd:{"i":${i}}`)));
    expect(minted.size).toBe(50);
  });
});
