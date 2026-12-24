import { describe, expect, it } from 'vitest';
import { allocationColumns, allocationRow, progressReport } from '../src/domain/progress-report';

const payload = {
  id: 41,
  status: 'approved',
  lines: [
    { id: 7, quantity: 20, received_quantity: 12, outstanding_quantity: 8,
      allocations: [{ id: 91, demand_line_id: 5, quantity: 12, received_quantity: 12, outstanding_quantity: 0 }] },
    { id: 8, quantity: 4, received_quantity: 0, outstanding_quantity: 4, allocations: [] },
  ],
};

describe('purchase progress as data', () => {
  it('reads the API quantity names into plain ones', () => {
    const report = progressReport(payload);
    expect(report.lines[0]).toMatchObject({ id: 7, quantity: 20, received: 12, outstanding: 8 });
  });

  it('keeps the order the server sent', () => {
    expect(progressReport(payload).lines.map(line => line.id)).toEqual([7, 8]);
  });

  it('keeps each line’s allocations with it', () => {
    const report = progressReport(payload);
    expect(report.lines[0].allocations).toHaveLength(1);
    expect(report.lines[1].allocations).toEqual([]);
  });

  it('carries the allocation id, which the receipt form asks for', () => {
    const [allocation] = progressReport(payload).lines[0].allocations;
    expect(allocation.id).toBe(91);
    expect(allocation.demand_line_id).toBe(5);
  });

  it('puts the allocation id in the first column', () => {
    expect(allocationColumns()[0]).toBe('Allocation');
    expect(allocationRow({ id: 91, demand_line_id: 5, quantity: 12, received_quantity: 12, outstanding_quantity: 0 }))
      .toEqual([91, 5, 12, 12, 0]);
  });

  it('has a column for every value the row carries', () => {
    const row = allocationRow({ id: 91, demand_line_id: 5, quantity: 12, received_quantity: 12, outstanding_quantity: 0 });
    expect(row).toHaveLength(allocationColumns().length);
  });

  it('says it is empty when there is no progress yet', () => {
    expect(progressReport(undefined).empty).toBe(true);
    expect(progressReport({}).empty).toBe(true);
    expect(progressReport({ lines: [] }).empty).toBe(true);
  });

  it('is not empty once a line is there', () => {
    expect(progressReport(payload).empty).toBe(false);
  });

  it('ignores lines and allocations that are not objects', () => {
    const report = progressReport({ id: 1, status: 'draft', lines: [null, 'x', { id: 2, allocations: [null, 7, { id: 3 }] }] });
    expect(report.lines).toHaveLength(1);
    expect(report.lines[0].allocations).toEqual([{ id: 3 }]);
  });

  it('leaves the payload alone', () => {
    const before = JSON.stringify(payload);
    progressReport(payload);
    expect(JSON.stringify(payload)).toBe(before);
  });
});
