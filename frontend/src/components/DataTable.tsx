import type { ReactNode } from "react";
import { Button } from "./controls.tsx";

export interface Column<Row, Sort extends string = never> {
  key: string;
  label: string;
  /** Percent of the table; the class is in components.css. */
  width?: 7 | 8 | 9 | 12 | 16 | 20 | 22 | 24 | 28;
  align?: "right";
  sort?: Sort;
  cell: (row: Row) => ReactNode;
}

interface DataTableProps<Row, Sort extends string> {
  label: string;
  columns: readonly Column<Row, Sort>[];
  rows: readonly Row[];
  rowKey: (row: Row) => string | number;
  sorted?: { by: Sort; direction: "asc" | "desc" };
  onSort?: (by: Sort) => void;
  /** Keeps its columns readable and scrolls sideways in a narrow window. */
  wide?: boolean;
}

export function DataTable<Row, Sort extends string = never>({
  label,
  columns,
  rows,
  rowKey,
  sorted,
  onSort,
  wide = false,
}: DataTableProps<Row, Sort>) {
  return (
    // It can be scrolled with the arrow keys, so it needs a name and a place in the tab order.
    <div className="table-scroll" role="region" aria-label={label} tabIndex={0}>
      <table className={wide ? "table wide" : "table"}>
        <colgroup>
          {columns.map(({ key, width }) => (
            <col key={key} {...(width ? { className: `width-${width}` } : {})} />
          ))}
        </colgroup>
        <thead>
          <tr>
            {columns.map(({ key, label: name, align, sort }) => {
              const active = sort !== undefined && sorted?.by === sort;
              return (
                <th
                  key={key}
                  scope="col"
                  className={align}
                  {...(active ? { "aria-sort": sorted.direction === "asc" ? "ascending" : "descending" } : {})}
                >
                  {sort !== undefined && onSort ? (
                    <Button variant="link" onClick={() => onSort(sort)}>
                      {name}
                      {active && <span aria-hidden="true"> {sorted.direction === "asc" ? "▲" : "▼"}</span>}
                    </Button>
                  ) : (
                    name
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)}>
              {columns.map(({ key, align, cell }) => (
                <td key={key} className={align}>
                  {cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
