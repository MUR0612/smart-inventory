import { useSearchParams } from "react-router";
import { PageTitle } from "../../app/PageTitle.tsx";
import { Tabs } from "../../components/Tabs.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { ExportPanel } from "./ExportPanel.tsx";
import { ImportWizard } from "./ImportWizard.tsx";

export function ExchangePage() {
  const { t } = useI18n();
  const [search, setSearch] = useSearchParams();
  const area = search.get("area") === "export" ? "export" : "import";
  return (
    <div className="stack exchange">
      <PageTitle title={t("page.exchange")} />
      <Tabs label={t("page.exchange")} value={area}
        tabs={[{ value: "import", label: t("exchange.import") }, { value: "export", label: t("exchange.export") }]}
        onChange={(value) => {
          if (value !== area) setSearch((now) => {
            const next = new URLSearchParams(now);
            next.set("area", value);
            return next;
          });
        }}>
        {area === "import" ? <ImportWizard /> : <ExportPanel key={search.toString()} search={search} />}
      </Tabs>
    </div>
  );
}
