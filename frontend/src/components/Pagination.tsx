import { useI18n } from "../i18n/i18n.ts";
import { Button, Field, Select } from "./controls.tsx";

export const PAGE_SIZES = ["25", "50", "100"] as const;
export type PageSize = (typeof PAGE_SIZES)[number];

interface PaginationProps {
  page: number;
  pages: number;
  size: PageSize;
  onPage: (page: number) => void;
  onSize: (size: PageSize) => void;
}

export function Pagination({ page, pages, size, onPage, onSize }: PaginationProps) {
  const { t } = useI18n();
  return (
    <nav className="row at-end" aria-label={t("list.pages")}>
      <Field label={t("list.pageSize")} inline>
        {(control) => (
          <Select
            {...control}
            value={size}
            choices={PAGE_SIZES.map((value) => ({ value, label: value }))}
            onChange={(value) => onSize(value as PageSize)}
          />
        )}
      </Field>
      <span aria-live="polite">{t("list.page", { page, pages: Math.max(pages, 1) })}</span>
      <Button disabled={page <= 1} onClick={() => onPage(page - 1)}>
        {t("list.previous")}
      </Button>
      <Button disabled={page >= pages} onClick={() => onPage(page + 1)}>
        {t("list.next")}
      </Button>
    </nav>
  );
}
