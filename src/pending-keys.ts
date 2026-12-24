/**
 * Idempotency keys for commands sent from a page.
 *
 * A command's key has to outlive the command itself. The server may have
 * committed the write while the follow-up refresh fails, so the page shows an
 * error for a receipt that does exist; a retry that mints a fresh key is a
 * second command rather than a retry of the first. Keys are therefore kept
 * until a refresh after them succeeds, and forgotten only then.
 *
 * Identities are the request path plus the exact body, so the same form sent
 * again is the same identity and reuses its key, while a genuinely different
 * command gets its own.
 */
export class PendingKeys {
  private keys = new Map<string, string>();
  private unsettled = new Set<string>();

  constructor(private readonly makeKey: () => string = () => crypto.randomUUID()) {}

  /** The key for this command, minted once and reused while it is pending. */
  keyFor(identity: string): string {
    const existing = this.keys.get(identity);
    if (existing !== undefined) return existing;
    const key = this.makeKey();
    this.keys.set(identity, key);
    return key;
  }

  /** The command reached the server; hold its key until a refresh confirms it. */
  remember(identity: string): void {
    this.unsettled.add(identity);
  }

  /** A refresh succeeded, so every command sent before it is settled. */
  settle(): void {
    for (const identity of this.unsettled) this.keys.delete(identity);
    this.unsettled.clear();
  }

  /** How many keys are still held, for tests and diagnostics. */
  get pendingCount(): number {
    return this.keys.size;
  }
}
