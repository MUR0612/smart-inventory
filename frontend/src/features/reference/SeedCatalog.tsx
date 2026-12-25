import { useState } from "react";
import { read } from "../../api/client.ts";
import { useWrite } from "../../api/useWrite.ts";
import { Button } from "../../components/controls.tsx";
import { WriteNotice } from "../../components/WriteNotice.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { type SeedCounts, seedCatalog } from "./seed.ts";

export function SeedCatalog() {
  const { t } = useI18n();
  const [counts, setCounts] = useState<SeedCounts | null>(null);
  const { state, run, readAgain } = useWrite("catalog seed", async () => {
    await Promise.all([read("/api/v1/car-brands", {}), read("/api/v1/manufacturers", {})]);
  });
  return (
    <div className="stack tight">
      <div>
        <Button pending={state.status === "pending"} disabled={state.status === "must_read"} onClick={() => void run(() => seedCatalog(setCounts))}>
          {t("reference.seed")}
        </Button>
      </div>
      <p className="muted">{t("reference.seedHint")}</p>
      {counts && (
        <p role="status">{t("reference.seedCounts", { brands: counts.brands, makers: counts.makers, skipped: counts.skipped })}</p>
      )}
      {(state.status === "failed" || state.status === "must_read") && <WriteNotice state={state} onReadAgain={() => void readAgain()} />}
    </div>
  );
}
