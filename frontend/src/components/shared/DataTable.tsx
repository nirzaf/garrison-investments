import type { ReactNode } from 'react';

type Column<T> = {
  name: string;
  cell: (row: T) => ReactNode;
  numeric?: boolean;
};

export function DataTable<T>({ label, rows, columns, rowKey, mobileCard }: {
  label: string;
  rows: T[];
  columns: Column<T>[];
  rowKey: (row: T) => string;
  mobileCard?: (row: T) => ReactNode;
}) {
  return <>
    <div role="region" aria-label={label} tabIndex={0}
      className={`overflow-x-auto ${mobileCard ? 'hidden md:block' : ''}`}>
      <table className="w-full text-left text-sm">
        <thead className="bg-theme-main text-theme-text-secondary">
          <tr>
            {columns.map(({ name, numeric }) => (
              <th key={name} scope="col" className={numeric ? 'p-3 text-right' : 'p-3'}>{name}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-theme-border">
          {rows.map((row) => <tr key={rowKey(row)}>
            {columns.map(({ name, cell, numeric }) => <td key={name} className={numeric ? 'whitespace-nowrap p-3 text-right tabular-nums' : 'wrap-anywhere p-3'}>{cell(row)}</td>)}
          </tr>)}
        </tbody>
      </table>
    </div>
    {mobileCard && <ul aria-label={label} className="divide-y divide-theme-border md:hidden">
      {rows.map((row) => <li key={rowKey(row)} className="min-w-0 p-4">{mobileCard(row)}</li>)}
    </ul>}
  </>;
}
