import type { RouteObject } from "react-router";
import { CatalogPage } from "../features/catalog/CatalogPage.tsx";
import { CollectionPage } from "../features/collection/CollectionPage.tsx";
import { ItemPage } from "../features/items/ItemPage.tsx";
import { OverviewPage } from "../features/overview/OverviewPage.tsx";
import { PendingWorkspace } from "../features/pending/PendingWorkspace.tsx";
import { SettingsPage } from "../features/settings/SettingsPage.tsx";
import { CrashPage, NotFoundPage } from "./errors.tsx";
import { Shell } from "./Shell.tsx";

export const routes: RouteObject[] = [
  {
    element: <Shell />,
    errorElement: <CrashPage />,
    children: [
      { index: true, element: <OverviewPage /> },
      { path: "collection", element: <CollectionPage /> },
      { path: "preorders", element: <PendingWorkspace title="page.preorders" /> },
      { path: "wishlist", element: <PendingWorkspace title="page.wishlist" /> },
      { path: "catalog", element: <CatalogPage /> },
      { path: "exchange", element: <PendingWorkspace title="page.exchange" /> },
      { path: "settings", element: <SettingsPage /> },
      { path: "models/:id", element: <ItemPage /> },
      // Only on the development server: the shared states that no page of this batch can produce yet.
      ...(import.meta.env.DEV
        ? [{ path: "dev/states", lazy: async () => ({ Component: (await import("../dev/StatesPage.tsx")).StatesPage }) }]
        : []),
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];
