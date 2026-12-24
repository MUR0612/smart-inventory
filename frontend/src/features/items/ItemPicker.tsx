import { useCallback, useState } from "react";
import { read } from "../../api/client.ts";
import type { Item } from "../../api/types.ts";
import { useRead } from "../../api/useRead.ts";
import { Button } from "../../components/controls.tsx";
import { ErrorState, LoadingState, orMissing } from "../../components/feedback.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { Search } from "../list/Search.tsx";
import { scaleText } from "./facts.tsx";

interface ItemPickerProps {
  onPick: (item: Item) => void;
  /** Why an item cannot be taken; null when it can. */
  refuse?: (item: Item) => string | null;
}

/** Finds one item among all records, also those without a model at home. The server searches. */
export function ItemPicker({ onPick, refuse }: ItemPickerProps) {
  const { t, number } = useI18n();
  const [q, setQ] = useState("");
  const query = { status: ["all" as const], ...(q.trim() ? { q } : {}), sort: "updated_at" as const, page_size: "25" as const };
  const { data, error, loading, reload } = useRead(`pick ${q}`, (signal) => read("/api/v1/models", { query, signal }), { keepPrevious: true });
  return (
    <div className="stack tight">
      <Search id="item-picker" label={t("picker.search")} value={q} onSearch={useCallback((value: string) => setQ(value), [])} />
      {!data && loading && <LoadingState />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && (
        <div aria-busy={loading} className={loading ? "is-updating" : ""}>
          <p className="muted small" role="status">
            {data.pagination.total_items > data.items.length
              ? t("picker.some", { shown: data.items.length, count: data.pagination.total_items })
              : t("list.matches", { count: data.pagination.total_items })}
          </p>
          <ul className="picker">
            {data.items.map((item) => {
              const reason = refuse?.(item) ?? null;
              const name = `${item.car_brand.name} ${item.model_name}`;
              return (
                <li key={item.id}>
                  <div>
                    <strong>{name}</strong>
                    <p className="muted small">
                      {[item.model_manufacturer.name, scaleText(item), orMissing(item.edition), orMissing(item.color)].join("・")}
                    </p>
                    <p className="muted small">
                      {t("picker.figures", { owned: number(item.collection.owned_quantity), preorder: number(item.collection.preorder_quantity) })}
                      {reason && `・${reason}`}
                    </p>
                  </div>
                  <Button disabled={reason !== null} aria-label={t("picker.pickName", { name })} onClick={() => onPick(item)}>
                    {t("picker.pick")}
                  </Button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
