import { type ReactNode, useId, useState, useSyncExternalStore } from "react";
import { matchesName, useCatalog } from "../../api/reference.ts";
import { BrandMark, type MarkKind } from "../../components/BrandMark.tsx";
import { Button, Input } from "../../components/controls.tsx";
import { EmptyState } from "../../components/feedback.tsx";
import { Dialog } from "../../components/overlays.tsx";
import { useI18n } from "../../i18n/i18n.ts";
import { usePreferences } from "../../preferences/PreferencesProvider.tsx";
import { MAX_PINS } from "../../preferences/storage.ts";
import type { ListControl } from "./listState.ts";
import type { Candidates } from "./useCandidates.ts";

/** Pinned tuning brands are text of the owner: they last until the page is loaded again and are never stored (D20). */
let tunerPins: readonly string[] = [];
const watchers = new Set<() => void>();
function setTunerPins(next: readonly string[]): void {
  tunerPins = next;
  watchers.forEach((tell) => {
    tell();
  });
}
function useTunerPins(): readonly string[] {
  return useSyncExternalStore(
    (tell) => {
      watchers.add(tell);
      return () => watchers.delete(tell);
    },
    () => tunerPins,
  );
}

interface Candidate {
  /** What the filter takes: the ID of a car brand, the name of a tuning brand. */
  value: string;
  name: string;
  count: number;
}

/** Pinned ones, or those with the most records; what is chosen is always among them. */
export function quickChoices(all: readonly Candidate[], pins: readonly string[], chosen: readonly string[]): Candidate[] {
  const pinned = pins.flatMap((pin) => all.find(({ value }) => value === pin) ?? []);
  const base = pinned.length > 0 ? pinned : [...all].sort((a, b) => b.count - a.count).slice(0, MAX_PINS);
  const missing = chosen.filter((value) => !base.some((one) => one.value === value));
  return [...base, ...missing.map((value) => all.find((one) => one.value === value) ?? { value, name: value, count: 0 })];
}

interface RowProps {
  title: string;
  kind: MarkKind;
  all: readonly Candidate[];
  pins: readonly string[];
  onPins: (pins: string[]) => void;
  chosen: readonly string[];
  onChoose: (values: string[]) => void;
  /** The panel of all names can combine several. A quick button always sets one. */
  several?: boolean;
}

function BrandButton({ on, onClick, mark, children }: { on: boolean; onClick: () => void; mark: ReactNode; children: string }) {
  return (
    <button type="button" className="quick" aria-pressed={on} title={children} onClick={onClick}>
      {mark}
      <span className="name">{children}</span>
    </button>
  );
}

function AllBrands({ title, kind, all, pins, onPins, chosen, onChoose, several = false, onClose }: RowProps & { onClose: () => void }) {
  const { t, number } = useI18n();
  const [search, setSearch] = useState("");
  const [full, setFull] = useState(false);
  // Also finds a name by what the catalog knows it as.
  const catalog = useCatalog(search !== "");
  const found = all.filter(({ name }) => matchesName(catalog?.[kind === "tuner" ? "tuners" : "car_brands"], name, search));
  const pin = (value: string) => {
    if (pins.includes(value)) onPins(pins.filter((one) => one !== value));
    else if (pins.length < MAX_PINS) onPins([...pins, value]);
    setFull(!pins.includes(value) && pins.length >= MAX_PINS);
  };
  return (
    <Dialog title={t("quick.allTitle", { title })} onClose={onClose}>
      <Input type="search" aria-label={t("quick.search")} placeholder={t("quick.search")} value={search} onChange={(event) => setSearch(event.target.value)} />
      <p className="muted small" role="status">
        {full ? t("quick.full", { most: MAX_PINS }) : t(several ? "quick.noteSeveral" : "quick.note", { count: pins.length, most: MAX_PINS })}
      </p>
      {found.length === 0 && <EmptyState title={t("quick.none")} />}
      <ul className="quick-all">
        {found.map(({ value, name, count }) => {
          const on = chosen.includes(value);
          const pinned = pins.includes(value);
          return (
            <li key={value}>
              <BrandButton
                on={on}
                mark={<BrandMark name={name} kind={kind} />}
                onClick={() => {
                  if (several) onChoose(on ? chosen.filter((one) => one !== value) : [...chosen, value]);
                  else {
                    onChoose([value]);
                    onClose();
                  }
                }}
              >
                {name}
              </BrandButton>
              <span className="muted small">{t("quick.items", { count: number(count) })}</span>
              <Button variant="link" className="small" aria-pressed={pinned} aria-label={t(pinned ? "quick.unpinName" : "quick.pinName", { name })} onClick={() => pin(value)}>
                {t(pinned ? "quick.pinned" : "quick.pin")}
              </Button>
            </li>
          );
        })}
      </ul>
      {several && (
        <div className="dialog-actions">
          <Button variant="link" disabled={chosen.length === 0} onClick={() => onChoose([])}>
            {t("quick.clear")}
          </Button>
          <Button variant="primary" onClick={onClose}>
            {t("quick.done")}
          </Button>
        </div>
      )}
    </Dialog>
  );
}

function QuickRow(props: RowProps) {
  const { title, kind, all, pins, chosen, onChoose } = props;
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  return (
    <div className="quick-row" role="group" aria-label={title}>
      <span className="muted quick-title">{title}</span>
      <div className="quick-list">
        <BrandButton on={chosen.length === 0} onClick={() => onChoose([])} mark={<span className="mark shape-2" aria-hidden="true">ALL</span>}>
          {t("list.all")}
        </BrandButton>
        {quickChoices(all, pins, chosen).map(({ value, name }) => (
          <BrandButton key={value} on={chosen.includes(value)} mark={<BrandMark name={name} kind={kind} />} onClick={() => onChoose(chosen.length === 1 && chosen[0] === value ? [] : [value])}>
            {name}
          </BrandButton>
        ))}
      </div>
      <Button aria-haspopup="dialog" onClick={() => setOpen(true)}>
        {t("quick.all", { count: all.length })}
      </Button>
      {open && <AllBrands {...props} onClose={() => setOpen(false)} />}
    </div>
  );
}

/** Below the search. It has no state of its own: the address holds what is chosen, as for the other filters. */
export function QuickBrands({ control: { state, change }, candidates }: { control: ListControl; candidates: Candidates }) {
  const { t } = useI18n();
  const { quickFilter, brandPins, change: changePreference } = usePreferences();
  const pinnedTuners = useTunerPins();
  const content = useId();
  const brands = (candidates.brands.data?.items ?? []).map(({ id, name, model_count }) => ({ value: String(id), name, count: model_count }));
  const tuners = (candidates.tuners.data?.items ?? []).map(({ name, model_count }) => ({ value: name, name, count: model_count }));
  return (
    <section className="quick-filter" aria-label={t("quick.title")}>
      <button type="button" className="quick-toggle" aria-expanded={quickFilter} aria-controls={content} onClick={() => changePreference({ quickFilter: !quickFilter })}>
        {t("quick.title")} <span aria-hidden="true">{quickFilter ? "▴" : "▾"}</span>
      </button>
      <div id={content} hidden={!quickFilter}>
        <QuickRow
          title={t("list.brand")}
          kind="car"
          all={brands}
          pins={brandPins.map(String)}
          onPins={(pins) => changePreference({ brandPins: pins.map(Number) })}
          chosen={state.brand ? [state.brand] : []}
          onChoose={([brand = ""]) => change({ brand })}
        />
        <QuickRow title={t("list.tuner")} kind="tuner" all={tuners} pins={pinnedTuners} onPins={setTunerPins} chosen={state.tuner} onChoose={(tuner) => change({ tuner })} several />
      </div>
    </section>
  );
}
