# DCMS V1.0 — Claude Design brief
Status: DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. Requirements approved, ADR-065/075 explicitly confirmed in 1F.5.3 A; actual visual design not yet created or approved. ADR-065–107.

## Product and creative direction
Diecast Collection Management System: a private automotive archive for a serious collector, not ecommerce. Premium editorial automotive feeling inspired by luxury car sites such as Porsche, but independent DCMS brand, original layout, typography, photography/illustration and components. Do not reproduce Porsche marks, proprietary assets, exact pages or copy. Restrained color, precise type, intentional whitespace on home, efficient dense data tables on work pages. No generic AI gradient/dashboard filler or decorative noise. Use legal local assets only, synthetic examples; no real collection upload, no model photo feature V1.0. 
Start with 2–3 distinct visual concepts for Frank; after selected concept, design all seven pages and shared states. Visual creative freedom (palette, type, spacing, layout within spec) not authority to change fields/action flows or add features. Claude Design delivers visuals/spec/prototype; Claude Code reviews any code before reuse, owns engineering. Extract final design tokens only from approved design; use CSS Custom Properties. React + TS + Vite, React Router, custom CSS; no new library or external links/assets without approval.
 
## Information architecture and interaction
Top brand/header with clearly labeled menu trigger and language switch, hidden navigation panel (current destination, close/Esc, focus return); preserve route, filter, drawer and form state when switching language. Desktop-first; accessible on smaller viewports. 
| Page | Required content and interactions |
|---|---|
| Home | editorial presentation, accurate aggregate owned/preorder/wishlist overview, quick new item/search/import and data-page entry; no fictional counts or empty decorative charts |
| Collection | searchable filterable sortable paginated data table; adjustable shown columns; All includes zero rows; new/edit/detail, quantity correction, merge, customize, delete |
| Preorders | preorder>0; partial arrival and cancel with before/after quantities, confirmation, updated result; shared detail |
| Wishlist | wishlist flag even if owned/preorder; convert to one state with qty, keep-wish option; shared detail |
| Catalog | separate countries, vehicle brands, model makers, tags subareas; countries are a read-only list (AMD-02); edits and reference-in-use feedback for brands, makers and tags |
| Data Exchange | five-step import wizard, field mapping, duplicate/row error resolution, preview/confirmation; export format/scope full or filtered; CLI backup info |
| Settings | non-sensitive language/table preferences/reset, version/status info; no role/security settings and no web restore |
 
Common detail panel: view fields grouped required/common/advanced; same item across pages, original values untouched; close confirmation for unsaved edits; preserve table/filter/scroll; server validation alongside field and summary; action preview, focused confirm and visible result.
Common states: initial, loading (no invented data), empty archive, no filter matches, network unavailable, validation, duplicate exact/potential, stale revision, uncertain mutation, successful operation, import progress/errors, disabled submit during request, safe high-risk confirmation. Do not rely on color alone. Provide selected column preferences and nonsensitive locale in localStorage, not collection/cache/import data.
 
## Localization and accessibility
Default Traditional Chinese zh-TW; switch English and Japanese. Lightweight React context/translation dictionary, stable enum/field IDs; no translation of user names/notes/codes. Glossary: 收藏 Collection コレクション; 預購 Preorders 予約; 願望清單 Wishlist ウィッシュリスト; 分類管理 Catalog 分類管理; 資料交換 Data Exchange データ交換; 設定 Settings 設定 (terminology candidate, owner review). Locale-aware display labels/dates, invariant exchange keys/counts and UTC transport. All strings localized incl validation/status/ARIA labels; lang changes; long English/Japanese/CJK truncation/overflow tests.
WCAG 2.2 AA target: semantic controls/tables, named inputs, visible focus, keyboard menu/panel/wizard/actions, modal focus containment and restore, no keyboard trap, error association/status announcement, sufficient contrast (4.5:1 normal, 3:1 large, 3:1 relevant control contrast), 200% zoom and reflow where applicable, desktop table horizontal scroll usable; reduced motion; no autoplay/flash. Use legal local CJK font stack/woff2 assets approved with licenses, offline.
 
## Design deliverables and acceptance
Concept board, selected visual system (color/type/spacing/shape/icon/focus/motion), all seven pages at representative desktop and compact sizes, shared component state library, field layouts, interactions/keyboard notes, design token reference and legal-asset manifest, synthetic sample data and prototype if useful. Proposed viewports 1920×1080, 1440×900, 1280×720, 768×1024, 390×844 plus 320 CSS px reflow case. No production tokens until Frank chooses design.
Visual Design Gate: coherent original brand, requirements and seven pages/states, three-language layouts, accessibility annotations, owner approves concept and final mockups. Frontend Implementation Gate: match approved tokens/layout, functional API, cross-browser real CSS checks, keyboard/contrast/manual + automated a11y, no runtime CDN, no regressions. P0 data loss/security/blocker, P1 core flow unusable, P2 significant behavior/accessibility/spec violation, P3 minor, P4 polish (definitions review). No P0/P1 or release-blocking P2; Frank accepts documented remaining low severity. Evidence screenshots with synthetic data only; compare against approved design, not Porsche website. 

## Final reconciliation
E-04 confirms separate Visual Design Gate (Frank approval) and Frontend Implementation Gate (actual API, browser, localization and accessibility evidence). Preserve user state across language changes, show high-risk impact preview and explicit confirmation; stale revision requires refresh/re-preview. Unknown brand origin can be left unknown, never fabricated. Exact tokens/assets and visual concepts remain design deliverables; no approval inferred.
