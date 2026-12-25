import { useId } from "react";
import { read } from "../../api/client.ts";
import { useRead } from "../../api/useRead.ts";
import { PageTitle } from "../../app/PageTitle.tsx";
import { LanguageSelect } from "../../components/LanguageSelect.tsx";
import { Button, Checkbox, RadioGroup } from "../../components/controls.tsx";
import { Badge, ErrorState, LoadingState } from "../../components/feedback.tsx";
import { useToast } from "../../components/Toasts.tsx";
import { translator, useI18n } from "../../i18n/i18n.ts";
import { usePreferences } from "../../preferences/PreferencesProvider.tsx";
import { DEFAULTS } from "../../preferences/storage.ts";
import { SeedCatalog } from "../reference/SeedCatalog.tsx";

function SystemInformation() {
  const { t } = useI18n();
  const version = useRead("version", (signal) => read("/api/v1/system/version", { signal }));
  // 503 is an answer here: the program runs and says that the database is not ready.
  const health = useRead("health", (signal) => read("/api/v1/system/health", { signal }));
  if (version.error) return <ErrorState error={version.error} onRetry={version.reload} />;
  if (!version.data || (!health.data && !health.error)) return <LoadingState />;
  const ready = health.data?.status === "ok";
  return (
    <>
      <dl className="facts">
        <dt>{t("settings.appVersion")}</dt>
        <dd>{version.data.app}</dd>
        <dt>{t("settings.apiVersion")}</dt>
        <dd>{version.data.api}</dd>
        <dt>{t("settings.database")}</dt>
        <dd>{ready ? <Badge tone="success">{t("settings.ok")}</Badge> : <Badge tone="error">{t("settings.notReady")}</Badge>}</dd>
        <dt>{t("settings.schema")}</dt>
        <dd>
          {health.data ? (
            <Badge tone="success">
              {t("settings.current")}（{health.data.checks.schema_version}）
            </Badge>
          ) : (
            <Badge tone="error">{t("settings.notReady")}</Badge>
          )}
        </dd>
      </dl>
      {health.error && <ErrorState error={health.error} onRetry={health.reload} />}
    </>
  );
}

const BACKUP_COMMANDS = [
  "python scripts/dcms_backup.py backup --output ../dcms-backups",
  "python scripts/dcms_backup.py restore --input ../dcms-backups/<package>.zip --output ../dcms-backups",
  "python scripts/dcms_backup.py switch <volume> --confirm",
  "python scripts/dcms_backup.py resume",
  "python scripts/dcms_backup.py status",
].join("\n");

function BackupAndRestore() {
  const { t } = useI18n();
  return (
    <section className="section">
      <h2>{t("settings.backup")}</h2>
      <p>{t("settings.backupCli")}</p>
      <pre className="backup-commands"><code>{BACKUP_COMMANDS}</code></pre>
      <p>{t("settings.backupSwitch")}</p>
      <ul>
        <li>{t("settings.backupPackage")}</li>
        <li>{t("settings.backupHistory")}</li>
        <li>{t("settings.backupReload")}</li>
      </ul>
      <div>
        <Button onClick={() => window.location.reload()}>{t("settings.reloadPage")}</Button>
      </div>
    </section>
  );
}

export function SettingsPage() {
  const { t } = useI18n();
  const { theme, density, onlineLookup, change, reset } = usePreferences();
  const announce = useToast();
  const language = useId();
  return (
    <>
      <PageTitle title={t("page.settings")} />
      <div className="columns">
        <section className="section">
          <h2>{t("settings.appearance")}</h2>
          <RadioGroup
            label={t("theme")}
            value={theme}
            choices={[
              { value: "night", label: t("theme.night") },
              { value: "factory", label: t("theme.factory") },
            ]}
            onChange={(value) => change({ theme: value })}
          />
          <RadioGroup
            label={t("density")}
            value={density}
            choices={[
              { value: "standard", label: t("density.standard") },
              { value: "compact", label: t("density.compact") },
            ]}
            onChange={(value) => change({ density: value })}
          />
          <div className="field narrow">
            <label htmlFor={language}>{t("language")}</label>
            <LanguageSelect id={language} />
          </div>
          <p className="muted">{t("settings.storage")}</p>
          <div>
            <Button
              onClick={() => {
                reset();
                // In the language that the page now has.
                announce("success", translator(DEFAULTS.locale).t("settings.resetDone"));
              }}
            >
              {t("settings.reset")}
            </Button>
          </div>
        </section>
        <div className="stack">
          <section className="section">
            <h2>{t("settings.system")}</h2>
            <SystemInformation />
          </section>
          <section className="section">
            <h2>{t("reference.title")}</h2>
            <Checkbox asSwitch label={t("reference.online")} checked={onlineLookup} onChange={(on) => change({ onlineLookup: on })} />
            <p className="muted">{t("reference.onlineHint")}</p>
            <SeedCatalog />
          </section>
          <BackupAndRestore />
        </div>
      </div>
    </>
  );
}
