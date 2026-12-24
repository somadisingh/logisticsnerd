/**
 * The Purchase progress report, as data.
 *
 * Progress is how a person finds the exact allocation to put in a reservation
 * split, so the allocation id is on screen: the receipt form asks for
 * "Allocation ID, Customer line ID, quantity", and an aggregate table without
 * that id cannot be filled in from what is displayed.
 *
 * Kept as a plain function over the API payload so the shape can be tested
 * without a browser; the page renders whatever comes back.
 */

export type ProgressRow = Record<string, unknown>;

export interface ProgressLine {
  id: unknown;
  quantity: unknown;
  received: unknown;
  outstanding: unknown;
  allocations: ProgressRow[];
}

export interface ProgressReport {
  id: unknown;
  status: unknown;
  lines: ProgressLine[];
  /** True when the payload had no usable lines, so the page can say so plainly. */
  empty: boolean;
}

const rows = (value: unknown): ProgressRow[] =>
  Array.isArray(value) ? value.filter((row): row is ProgressRow => Boolean(row) && typeof row === 'object') : [];

export function progressReport(progress: unknown): ProgressReport {
  if (!progress || typeof progress !== 'object') return { id: undefined, status: undefined, lines: [], empty: true };
  const payload = progress as ProgressRow;
  const lines = rows(payload.lines).map(line => ({
    id: line.id,
    quantity: line.quantity,
    received: line.received_quantity,
    outstanding: line.outstanding_quantity,
    allocations: rows(line.allocations),
  }));
  return { id: payload.id, status: payload.status, lines, empty: lines.length === 0 };
}

/** Columns for the allocation table under one purchase line. */
export function allocationColumns(): string[] {
  return ['Allocation', 'Customer line', 'Allocated', 'Received', 'Outstanding'];
}

/** One allocation as a row of those columns. The id first, because it is the value the receipt form asks for. */
export function allocationRow(allocation: ProgressRow): unknown[] {
  return [allocation.id, allocation.demand_line_id, allocation.quantity, allocation.received_quantity, allocation.outstanding_quantity];
}
