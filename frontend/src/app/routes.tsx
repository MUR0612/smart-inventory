import type { RouteObject } from "react-router";
import { CatalogPage } from "../features/catalog/CatalogPage.tsx";
import { CollectionPage } from "../features/collection/CollectionPage.tsx";
import { ExchangePage } from "../features/exchange/ExchangePage.tsx";
import { EditItemPage } from "../features/item-form/EditItemPage.tsx";
import { NewItemPage } from "../features/item-form/NewItemPage.tsx";
import { CustomizePage } from "../features/items/CustomizePage.tsx";
import { ItemPage } from "../features/items/ItemPage.tsx";
import { MergePage } from "../features/items/MergePage.tsx";
import { OverviewPage } from "../features/overview/OverviewPage.tsx";
import { PreordersPage } from "../features/preorders/PreordersPage.tsx";
import { SettingsPage } from "../features/settings/SettingsPage.tsx";
import { WishlistPage } from "../features/wishlist/WishlistPage.tsx";
import { CrashPage, NotFoundPage } from "./errors.tsx";
import { Shell } from "./Shell.tsx";

export const routes: RouteObject[] = [
  {
    element: <Shell />,
    errorElement: <CrashPage />,
    children: [
      { index: true, element: <OverviewPage /> },
      { path: "collection", element: <CollectionPage /> },
      { path: "collection/new", element: <NewItemPage /> },
      { path: "preorders", element: <PreordersPage /> },
      { path: "wishlist", element: <WishlistPage /> },
      { path: "catalog", element: <CatalogPage /> },
      { path: "exchange", element: <ExchangePage /> },
      { path: "settings", element: <SettingsPage /> },
      { path: "models/:id", element: <ItemPage /> },
      { path: "models/:id/edit", element: <EditItemPage /> },
      { path: "models/:id/merge", element: <MergePage /> },
      { path: "models/:id/customize", element: <CustomizePage /> },
      // Only on the development server: the shared states next to each other.
      ...(import.meta.env.DEV
        ? [{ path: "dev/states", lazy: async () => ({ Component: (await import("../dev/StatesPage.tsx")).StatesPage }) }]
        : []),
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];
