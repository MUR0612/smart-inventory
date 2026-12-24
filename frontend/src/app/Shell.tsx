import { useEffect, useRef, useState } from "react";
import { Link, NavigationType, NavLink, Outlet, useLocation, useNavigate, useNavigationType } from "react-router";
import { Button } from "../components/controls.tsx";
import { LanguageSelect } from "../components/LanguageSelect.tsx";
import { Drawer } from "../components/overlays.tsx";
import { Tooltip } from "../components/Tooltip.tsx";
import { useUnresolvedWarning } from "../features/exchange/unresolved.ts";
import { useI18n } from "../i18n/i18n.ts";
import { usePreferences } from "../preferences/PreferencesProvider.tsx";
import { WORKSPACES } from "./paths.ts";
import { useScrollMemory } from "./scroll.ts";

function Navigation({ onClose }: { onClose: () => void }) {
  const { t } = useI18n();
  return (
    <Drawer title={t("nav.title")} side="left" onClose={onClose}>
      <nav aria-label={t("nav.title")} className="stack">
        {(["main", "manage"] as const).map((group) => (
          <div key={group}>
            <h3 className="muted">{t(`nav.${group}`)}</h3>
            <ul className="nav-list">
              {WORKSPACES.filter((workspace) => workspace.group === group).map(({ path, title }) => (
                <li key={path}>
                  <NavLink to={path} end={path === "/"} onClick={onClose}>
                    {t(title)}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
    </Drawer>
  );
}

export function Shell() {
  const { t } = useI18n();
  const { theme, change } = usePreferences();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const how = useNavigationType();
  const [navigationOpen, setNavigationOpen] = useState(false);
  const shown = useRef(pathname);
  useScrollMemory();
  useUnresolvedWarning();
  // After navigation the focus goes to the new page, not back to the menu. The first page keeps the browser's focus.
  useEffect(() => {
    if (shown.current === pathname) return;
    shown.current = pathname;
    if (document.activeElement?.id !== "collection-search") document.getElementById("page-title")?.focus({ preventScroll: true });
    // Back and forward are left to the browser. ScrollRestoration of React Router would store positions in the browser.
    if (how !== NavigationType.Pop) window.scrollTo(0, 0);
  }, [pathname, how]);

  const current = WORKSPACES.find(({ path }) => path === pathname);
  const other = theme === "night" ? "factory" : "night";
  const otherName = other === "night" ? "Night Motorsport" : "Factory Racing";
  return (
    <div className="app">
      <a className="skip-link" href="#main">
        {t("nav.skip")}
      </a>
      <div className="livery" aria-hidden="true" />
      <header className="masthead">
        <div className="row">
          <Button aria-haspopup="dialog" aria-expanded={navigationOpen} onClick={() => setNavigationOpen(true)}>
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path d="M3 6h18M3 12h18M3 18h18" />
            </svg>
            {t("menu")}
          </Button>
          <Link className="home" to="/" aria-label={t("nav.home")}>
            DCMS
            <span className="speed" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
          </Link>
          <span className="crumb muted">{t(current?.title ?? "page.collection")}</span>
        </div>
        <div className="row">
          <Button
            onClick={() => {
              const search = document.getElementById("collection-search");
              if (search) search.focus();
              else void navigate("/collection", { state: { focusSearch: true } });
            }}
          >
            {t("list.search")}
          </Button>
          <LanguageSelect className="language" />
          <Tooltip text={t("theme.switch", { theme: otherName })}>
            <Button className="theme-button" onClick={() => change({ theme: other })}>
              <span aria-hidden="true">◐</span>
              <span className="name" lang="en">
                {otherName}
              </span>
            </Button>
          </Tooltip>
        </div>
      </header>
      <main id="main" className="main stack" tabIndex={-1}>
        <Outlet />
      </main>
      {navigationOpen && <Navigation onClose={() => setNavigationOpen(false)} />}
    </div>
  );
}
