import type { ReportMaterialProblem } from '../../api/reports';

type MaterialRow = { material_name: string; unit: string; quantity: string | number };

const problemText: Record<string, string> = {
  item_not_found: "Not in the stock list. Pick an item from the suggestions so it can come out of stock.",
  item_ambiguous: 'More than one stock item has this name. Pick it by its item code.',
  item_not_consumable: 'This item is not used up from stock. Pick a consumable item.',
  unit_mismatch: 'The unit does not match the stock record. Pick the item from the suggestions to fill it.',
  quantity_invalid: 'Enter a quantity above zero.',
  project_stock_missing: "This project's store holds none of this item.",
  insufficient_project_stock: 'No single project store has enough unreserved stock for this quantity.'
};

export function materialProblemText(message: string) {
  return problemText[message] ?? 'Approval may not be able to take this from stock.';
}

/**
 * Lines that are complete enough to check, with the form row each one came from,
 * so the server's `material_consumption[i]` answers can be mapped back to the right row.
 */
export function checkableMaterialLines(rows: MaterialRow[]) {
  const lines: { material_name: string; unit: string; quantity: string }[] = [];
  const rowIndexes: number[] = [];
  rows.forEach((row, index) => {
    const quantity = Number(row.quantity);
    if (!row.material_name.trim() || !row.unit.trim() || !Number.isFinite(quantity) || quantity <= 0) {
      return;
    }
    lines.push({
      material_name: row.material_name.trim().slice(0, 160),
      unit: row.unit.trim().slice(0, 30),
      quantity: String(row.quantity)
    });
    rowIndexes.push(index);
  });
  return { lines, rowIndexes };
}

/** Maps the server's problems onto form rows. The first problem per row wins. */
export function materialWarningsByRow(
  problems: ReportMaterialProblem[],
  rowIndexes: number[]
): Record<number, string> {
  const warnings: Record<number, string> = {};
  for (const problem of problems) {
    const match = /^material_consumption\[(\d+)\]$/.exec(problem.field);
    if (!match) continue;
    const row = rowIndexes[Number(match[1])];
    if (row === undefined || warnings[row]) continue;
    warnings[row] = materialProblemText(problem.message);
  }
  return warnings;
}
