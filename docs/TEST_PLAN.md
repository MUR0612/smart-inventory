# DCMS — Verification and Test Matrix
Date: 2026-12-22. Phase 1F.3 decisions sealed; Phase 1F.5.3 reconciliation A–E approved; DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. All 338 scenario entries below are **planned, NOT RUN**; not a mandatory fixed case quota. Quantitative thresholds are approved (E-01/E-02); exact case-level traceability is completed per implementation slice (E-03); contract specifics remain implementation review obligations (see PROGRESS.md). No implementation results exist for new DCMS. Earlier legacy evidence not a new test pass.

## Sixteen verification domains
1 Architecture/runtime (ARC)
2 MySQL schema/migrations (DB)
3 Identity and duplicates (ID)
4 Model CRUD and catalog (CRUD/CAT)
5 State operations and merge/customization (PRE/MUT)
6 Transaction concurrency/fault (CON)
7 Search/filter/sort/pagination (QRY)
8 REST contract (API)
9 Import (IMP)
10 Export/roundtrip (EXP)
11 Backup/restore (BAK)
12 Real browser/UI (UI)
13 Localization/a11y (L10N)
14 Security (SEC)
15 Performance/capacity (PERF)
16 Evidence, gates, coverage (GATE)
Suite subcodes are for tracing, not extra domains. Unit pure validation/normalization/service calculations; integration API + real MySQL; controlled concurrency separate connections with barriers/timeouts; end-to-end Playwright actual CSS and backend; manual visual/a11y; security and performance isolated. Mocks are supplemental, never substitute for true MySQL constraints, migration, transaction or restore testing.

## Golden vectors
Generate fixtures from explicit approved serialization, independently verify exact byte sequences and SHA-256 using fixed vectors; below are golden values based on DATA_MODEL approved field order. Include Unicode, blank/null, punctuation, race number, leading zeros, stable IDs, customization variants. Golden values must not be regenerated silently on failure. 

- ordinary: [1,2,"supra","a80",null,1998,null,null,"001",64,"red",null,"07",null,false] → 1e90bf762b790c665be492563be94bd2b99113d7f8b97539e2f5f2779a8240b1

- unknown: [1,2,"架空車",null,null,null,null,null,null,null,null,null,null,null,false] → 09888953918e6f09179a3f2d2d6220a6243056a747249de69f7f97750ce678c4

- distinct-custom: [1,2,"supra","a80",null,1998,null,null,"001",64,"red",null,"07","standard",true] → e6237e94a5cf8bb0e2b45b6555f60c8b231a8f9f471ceeaf62e951499946dc6e

## Protocol and approved quantitative targets
Targets confirmed by E-01/E-02; document exact fixture and measurement setup before execution. Reference host record actual CPU/RAM/OS/Docker, allocate documented 4 vCPU/4 GiB Docker candidate. Reproducible deterministic 10k model dataset, 20 warmups then 200 measured requests per synchronous endpoint, concurrency 1 and additional 5-session observation, 3 repetitions for bulk. Record p50/p95/max, throughput, error count, memory/CPU, query plans, versions, configuration and test seed; distinguish cold/warm. Approved targets: list p95 300 ms; search p95 500 ms; writes p95 500 ms; overview p95 500 ms; 10k preview and commit each 60 s; export 30 s; no unexplained failures. 50k exploratory not release blocker unless owner specifies. No comparisons to legacy without comparable harness.
Approved coverage thresholds (statement/line measurement definitions to be reviewed, with critical branches individually enumerated): backend overall 85%, core service 95%, identity 100%, import 90%, frontend 80%, frontend core logic 90%. Track branches and missing paths explicitly, no inflated exclusions. Coverage provider dependency scope verify before adding. Browser Chromium complete workflows; Firefox/WebKit core smoke; test actual computed visibility/screenshot and user action result, not just HTML string (legacy D1/D2). WCAG 2.2 AA target, auto axe plus manual keyboard/focus/contrast/screen reader/zoom/reduced motion; three languages.
 
## Isolated environment
Fresh uniquely labeled Compose project, synthetic credentials/data only, no production volume/bind mounts, no external network dependency for runtime; verify resource labels and inventory before/after, only remove test-created resources. Faults deliberately injected in test DB, never on real collection. Fail if ownership ambiguous. No generic prune/reset. Test reports contain exact commit, environment, command, start/end, suite/case IDs, pass/fail/skip, expected/actual, exit code, artifacts, known defects and redacted logs. Failed or skipped mandatory checks block gate until retested or explicitly approved change in scope; no invented pass. Store synthetic fixtures and redacted reports only; real backups and files outside repo.

## Matrix
Each scenario below states acceptance outcome; implement with arrangement/action/assertions, fixture and evidence links. PENDING for each. Test IDs stable once freeze; mappings below link each approved ADR and requirement to test suites and concrete ranges, while implementing task will record exact case-level links.


### ARC (16 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-ARC-001 | Fresh Compose project starts exactly app+db; ready | NOT RUN |
| TC-ARC-002 | Compiled SPA served by app; API paths never fallback to HTML | NOT RUN |
| TC-ARC-003 | No Redis Nginx Kubernetes or order runtime dependency | NOT RUN |
| TC-ARC-004 | DB internal service has no host port | NOT RUN |
| TC-ARC-005 | Cold offline runtime: seven pages without internet requests | NOT RUN |
| TC-ARC-006 | Build pinned lockfiles with clean installs | NOT RUN |
| TC-ARC-007 | Backend architecture review: router/service/repo/DB responsibilities distinct | NOT RUN |
| TC-ARC-008 | Frontend feature folders and React Router routes reload correctly | NOT RUN |
| TC-ARC-009 | Transient DB unavailable yields safe readiness 503 | NOT RUN |
| TC-ARC-010 | Graceful app shutdown releases connections | NOT RUN |
| TC-ARC-011 | Runtime log correlation and redaction | NOT RUN |
| TC-ARC-012 | Test project unique names and volume labels, no unrelated change | NOT RUN |
| TC-ARC-013 | Fresh environment lacks legacy volume mounts | NOT RUN |
| TC-ARC-014 | Healthcheck and migration gating block serving when unready | NOT RUN |
| TC-ARC-015 | Allowed tooling licenses and lock versions reviewed | NOT RUN |
| TC-ARC-016 | Defined build context contains required compiled assets only | NOT RUN |

### DB (24 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-DB-001 | Fresh migration creates exactly 7 business tables and migration table | NOT RUN |
| TC-DB-002 | System-only seed, no user models/brands/tags | NOT RUN |
| TC-DB-003 | Re-running migrations stable/no duplicate seed | NOT RUN |
| TC-DB-004 | Interrupted migration stops readiness | NOT RUN |
| TC-DB-005 | Checksum mismatch rejected without silently applying | NOT RUN |
| TC-DB-006 | Unknown newer migration version rejected | NOT RUN |
| TC-DB-007 | Migration lock serializes simultaneous startup | NOT RUN |
| TC-DB-008 | Upgrade from synthetic prior schema verified | NOT RUN |
| TC-DB-009 | Brand FK restrict orphan inserts/deletes | NOT RUN |
| TC-DB-010 | Maker FK restrict orphan inserts/deletes | NOT RUN |
| TC-DB-011 | Country origin and market FK integrity | NOT RUN |
| TC-DB-012 | Model delete cascades state and link only | NOT RUN |
| TC-DB-013 | Collection unique model FK; no orphan | NOT RUN |
| TC-DB-014 | Model/tag link composite uniqueness | NOT RUN |
| TC-DB-015 | Tag delete cascades links and advances affected revisions | NOT RUN |
| TC-DB-016 | Duplicate binary digest unique constraint rejects concurrent insertion | NOT RUN |
| TC-DB-017 | Negative and out-of-range quantities rejected | NOT RUN |
| TC-DB-018 | Zero/negative scale rejected, NULL allowed | NOT RUN |
| TC-DB-019 | Boolean invalid domain rejected | NOT RUN |
| TC-DB-020 | Four-digit years valid, invalid boundaries rejected | NOT RUN |
| TC-DB-021 | MySQL normalized-name Unicode equality stable | NOT RUN |
| TC-DB-022 | UTC timestamp precision and BIGINT boundary roundtrip | NOT RUN |
| TC-DB-023 | App account denied DDL or unrelated DB | NOT RUN |
| TC-DB-024 | Actual MySQL indexes and explain plan documented | NOT RUN |

### ID (24 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-ID-001 | Golden vector ordinary model yields exact canonical bytes/hash | NOT RUN |
| TC-ID-002 | Casefold variants yield same digest | NOT RUN |
| TC-ID-003 | Full-width Latin/digits vs ASCII normalize identically | NOT RUN |
| TC-ID-004 | Leading/trailing spaces equivalent | NOT RUN |
| TC-ID-005 | Repeated Unicode whitespace collapses | NOT RUN |
| TC-ID-006 | Blank optional text and null equal | NOT RUN |
| TC-ID-007 | Null vs literal Standard distinct | NOT RUN |
| TC-ID-008 | Product code 001 vs 1 distinct | NOT RUN |
| TC-ID-009 | Product code hyphens preserved | NOT RUN |
| TC-ID-010 | Race #07 vs 07 equivalent | NOT RUN |
| TC-ID-011 | Race 07 vs 7 distinct | NOT RUN |
| TC-ID-012 | Different scale distinct | NOT RUN |
| TC-ID-013 | Different model maker ID distinct | NOT RUN |
| TC-ID-014 | Different real brand ID distinct | NOT RUN |
| TC-ID-015 | Classification rename with same ID stable | NOT RUN |
| TC-ID-016 | Vehicle variant difference distinct | NOT RUN |
| TC-ID-017 | Model edition difference distinct | NOT RUN |
| TC-ID-018 | Livery/color difference distinct | NOT RUN |
| TC-ID-019 | Customized flag changes digest | NOT RUN |
| TC-ID-020 | Counts/wishlist/tags/notes do not change digest | NOT RUN |
| TC-ID-021 | Non-ASCII canonical JSON no ASCII escaping or BOM | NOT RUN |
| TC-ID-022 | Cross-DB new classification IDs recomputed | NOT RUN |
| TC-ID-023 | Exact blocked vs potential warning vs new allowed | NOT RUN |
| TC-ID-024 | Concurrent uniqueness and suspected collision fail safely | NOT RUN |

### CRUD (16 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-CRUD-001 | Create minimal required fields; state row created | NOT RUN |
| TC-CRUD-002 | Create full metadata and tags; retrieved intact | NOT RUN |
| TC-CRUD-003 | Edit model fields with revision; old data remains if validation fails | NOT RUN |
| TC-CRUD-004 | Optional unknown scale and year roundtrip | NOT RUN |
| TC-CRUD-005 | Required blank name rejected | NOT RUN |
| TC-CRUD-006 | Invalid brand or maker rejected | NOT RUN |
| TC-CRUD-007 | Product code and race number leading zeros preserved | NOT RUN |
| TC-CRUD-008 | Separate generation/variant/year and edition/release year | NOT RUN |
| TC-CRUD-009 | Independent brand origin, market, category, tuner | NOT RUN |
| TC-CRUD-010 | Separate model series/maker and customization notes | NOT RUN |
| TC-CRUD-011 | All-zero row retained and visible | NOT RUN |
| TC-CRUD-012 | Delete requires confirmation and fresh revision | NOT RUN |
| TC-CRUD-013 | Delete impacts only target item and links | NOT RUN |
| TC-CRUD-014 | User notes safely displayed as literal characters | NOT RUN |
| TC-CRUD-015 | Count overflow/invalid type rejected | NOT RUN |
| TC-CRUD-016 | Changes to tags/state increment aggregate revision | NOT RUN |

### CAT (12 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-CAT-001 | Country seed code uniqueness | NOT RUN |
| TC-CAT-002 | Historical origin not overwritten by market fields | NOT RUN |
| TC-CAT-003 | Create and rename car brand; stable ID and identity | NOT RUN |
| TC-CAT-004 | Create and rename model maker; stable ID | NOT RUN |
| TC-CAT-005 | Create and rename tag without duplicates | NOT RUN |
| TC-CAT-006 | Normalized duplicate catalog names rejected | NOT RUN |
| TC-CAT-007 | Referenced country/brand/maker deletion blocked | NOT RUN |
| TC-CAT-008 | Unused catalog deletion succeeds | NOT RUN |
| TC-CAT-009 | Tag link many-to-many with correct filters | NOT RUN |
| TC-CAT-010 | Tag deletion impacts preview then remove links and update revisions | NOT RUN |
| TC-CAT-011 | Unknown brand mapping manual, no permanent aliases | NOT RUN |
| TC-CAT-012 | System-only seed excludes fake user records | NOT RUN |

### PRE (16 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-PRE-001 | Add preorder increases only preorder | NOT RUN |
| TC-PRE-002 | Partial arrival moves requested n only | NOT RUN |
| TC-PRE-003 | Full arrival sets preorder 0 and increases owned | NOT RUN |
| TC-PRE-004 | Arrival exceeds preorder rejected | NOT RUN |
| TC-PRE-005 | Zero/negative/fractional arrival rejected | NOT RUN |
| TC-PRE-006 | Cancel partial leaves owned unchanged | NOT RUN |
| TC-PRE-007 | Cancel all leaves zero preorder, no auto deletion | NOT RUN |
| TC-PRE-008 | Cancel exceeding preorder rejected | NOT RUN |
| TC-PRE-009 | Owned and preorder simultaneously allowed | NOT RUN |
| TC-PRE-010 | Wishlist may coexist with owned/preorder | NOT RUN |
| TC-PRE-011 | Wishlist toggle independent of counts | NOT RUN |
| TC-PRE-012 | Wishlist convert to owned clears by default | NOT RUN |
| TC-PRE-013 | Wishlist convert to preorder clears by default | NOT RUN |
| TC-PRE-014 | Retain wishlist flag on conversion explicit | NOT RUN |
| TC-PRE-015 | Purchase on non-wishlist item succeeds: owned increases, wishlist stays false | NOT RUN |
| TC-PRE-016 | Overflow on arrival/conversion rolls back | NOT RUN |

### MUT (16 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-MUT-001 | Correction owned only preserves preorder | NOT RUN |
| TC-MUT-002 | Correction preorder only preserves owned | NOT RUN |
| TC-MUT-003 | Correction explicit zero retained | NOT RUN |
| TC-MUT-004 | Missing/negative/fractional correction rejected | NOT RUN |
| TC-MUT-005 | Customize owned partial into new customized model | NOT RUN |
| TC-MUT-006 | Customize existing target increments owned and revision | NOT RUN |
| TC-MUT-007 | Customize entire owned qty leaves source row | NOT RUN |
| TC-MUT-008 | Customize insufficient source rejects all | NOT RUN |
| TC-MUT-009 | Customize preserves total owned and source wish/preorder | NOT RUN |
| TC-MUT-010 | Merge dry preview no writes | NOT RUN |
| TC-MUT-011 | Merge default sum and tags union | NOT RUN |
| TC-MUT-012 | Merge explicit revised quantities and notes | NOT RUN |
| TC-MUT-013 | Merge wish OR and source removal | NOT RUN |
| TC-MUT-014 | Merge same source/target rejected | NOT RUN |
| TC-MUT-015 | Merge overflow/stale/conflicting target all rolled back | NOT RUN |
| TC-MUT-016 | Cancel preview leaves state unchanged | NOT RUN |

### CON (20 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-CON-001 | Two independent connections same revision only one succeeds | NOT RUN |
| TC-CON-002 | Concurrent arrivals never make preorder negative | NOT RUN |
| TC-CON-003 | Arrival vs cancel same source serialized | NOT RUN |
| TC-CON-004 | Two creates same identity exactly one inserts | NOT RUN |
| TC-CON-005 | Concurrent item edit vs tag update stale revision rejected | NOT RUN |
| TC-CON-006 | Concurrent merge reverse direction fixed lock order/no partial write | NOT RUN |
| TC-CON-007 | Customize opposite target/source locks ascending order | NOT RUN |
| TC-CON-008 | Failure after model insert before state creation rolls back | NOT RUN |
| TC-CON-009 | Failure after source decrement before target increment rolls back | NOT RUN |
| TC-CON-010 | Failure after merge target update before source delete rolls back | NOT RUN |
| TC-CON-011 | Failure midway import selected batch rolls back | NOT RUN |
| TC-CON-012 | Failure after tag link deletion rolls back | NOT RUN |
| TC-CON-013 | Version change between preview and commit prevents write | NOT RUN |
| TC-CON-014 | New exact match after preview prevents unsafe insert | NOT RUN |
| TC-CON-015 | Mapping renamed/deleted during preview detected | NOT RUN |
| TC-CON-016 | Two commit requests same session at most one writes | NOT RUN |
| TC-CON-017 | DB lock timeout rollback; safe error | NOT RUN |
| TC-CON-018 | Injected deadlock rollback; no silent retry | NOT RUN |
| TC-CON-019 | Network timeout after committed mutation reconciles by GET | NOT RUN |
| TC-CON-020 | Disconnected DB mid-transaction no partial persisted changes | NOT RUN |

### QRY (16 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-QRY-001 | Literal product code substring search | NOT RUN |
| TC-QRY-002 | CJK and Latin model search | NOT RUN |
| TC-QRY-003 | Wildcard chars treated literally, no injection | NOT RUN |
| TC-QRY-004 | Origin and market filters distinct | NOT RUN |
| TC-QRY-005 | Brand + maker filters combine correctly | NOT RUN |
| TC-QRY-006 | Known scale and unknown filter distinct | NOT RUN |
| TC-QRY-007 | Category and tag filters correct | NOT RUN |
| TC-QRY-008 | Owned/preorder/wishlist views overlap correctly | NOT RUN |
| TC-QRY-009 | All includes zero rows | NOT RUN |
| TC-QRY-010 | Stable tie-break across pages | NOT RUN |
| TC-QRY-011 | Sort allowlist rejects arbitrary columns | NOT RUN |
| TC-QRY-012 | Invalid page/page_size safe error | NOT RUN |
| TC-QRY-013 | Default and max page bounds enforced | NOT RUN |
| TC-QRY-014 | Total matches full filtered set | NOT RUN |
| TC-QRY-015 | No-match returns empty page with total zero | NOT RUN |
| TC-QRY-016 | Overview totals match aggregate semantics | NOT RUN |

### API (16 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-API-001 | Versioned route returns correct JSON/content type | NOT RUN |
| TC-API-002 | Unknown API path returns safe JSON not SPA | NOT RUN |
| TC-API-003 | BIGINT beyond JS safe integer exact string | NOT RUN |
| TC-API-004 | Revision string exact and incremented | NOT RUN |
| TC-API-005 | Invalid decimal string rejected | NOT RUN |
| TC-API-006 | No unknown writable system fields accepted | NOT RUN |
| TC-API-007 | PATCH omitted vs explicit null differentiated | NOT RUN |
| TC-API-008 | Invalid input field error stable | NOT RUN |
| TC-API-009 | Duplicate exact status/code and matching reference | NOT RUN |
| TC-API-010 | Potential duplication confirmation required | NOT RUN |
| TC-API-011 | Stale revision conflict includes safe latest information | NOT RUN |
| TC-API-012 | Restricted catalog deletion meaningful error | NOT RUN |
| TC-API-013 | Missing model and expired session safe errors | NOT RUN |
| TC-API-014 | Unexpected backend error redacted | NOT RUN |
| TC-API-015 | No old order/auth endpoints | NOT RUN |
| TC-API-016 | Mutation response reflects committed aggregate | NOT RUN |

### IMP (32 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-IMP-001 | Official template parses fixed field keys | NOT RUN |
| TC-IMP-002 | Custom header mapping with missing required fields flagged | NOT RUN |
| TC-IMP-003 | Select workbook sheet/header explicitly | NOT RUN |
| TC-IMP-004 | UTF-8 and BOM CSV parses | NOT RUN |
| TC-IMP-005 | Quoted CSV comma and newline preserved | NOT RUN |
| TC-IMP-006 | XLSX literal product code leading zero retained | NOT RUN |
| TC-IMP-007 | Numeric Excel code warning, no guessed zeros | NOT RUN |
| TC-IMP-008 | 1:64 scale maps to 64 | NOT RUN |
| TC-IMP-009 | Blank scale maps unknown | NOT RUN |
| TC-IMP-010 | Invalid year/scale/boolean/qty rejected per row | NOT RUN |
| TC-IMP-011 | Explicit false and zero distinguished from blank | NOT RUN |
| TC-IMP-012 | Brand/maker mapping existing manual confirmation | NOT RUN |
| TC-IMP-013 | New category mapping staged not persisted in preview | NOT RUN |
| TC-IMP-014 | Exact duplicate within file requires explicit resolution | NOT RUN |
| TC-IMP-015 | Potential duplicate differences shown | NOT RUN |
| TC-IMP-016 | Preview does not mutate DB | NOT RUN |
| TC-IMP-017 | Skip existing no change | NOT RUN |
| TC-IMP-018 | Snapshot explicit values replace | NOT RUN |
| TC-IMP-019 | Incremental explicit counts add | NOT RUN |
| TC-IMP-020 | Blank fields preserve existing values across strategies | NOT RUN |
| TC-IMP-021 | New rows default zero/false correctly | NOT RUN |
| TC-IMP-022 | Notes and tag choices previewed | NOT RUN |
| TC-IMP-023 | Invalid rows explicitly skipped selected batch atomic | NOT RUN |
| TC-IMP-024 | No valid selected rows no writes | NOT RUN |
| TC-IMP-025 | Expired session cannot commit | NOT RUN |
| TC-IMP-026 | Restart invalidates session | NOT RUN |
| TC-IMP-027 | Cancel session cleans temporary data | NOT RUN |
| TC-IMP-028 | Commit single-use, duplicate submission no double increment | NOT RUN |
| TC-IMP-029 | Stale mapping/revision abort entire batch | NOT RUN |
| TC-IMP-030 | 20 MiB boundary and above enforced | NOT RUN |
| TC-IMP-031 | 10,000 data rows boundary and above enforced | NOT RUN |
| TC-IMP-032 | Malformed or unsupported file rejected safely | NOT RUN |

### EXP (16 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-EXP-001 | Full XLSX includes all rows and metadata version | NOT RUN |
| TC-EXP-002 | Filtered XLSX includes all matches not page | NOT RUN |
| TC-EXP-003 | Full CSV header/version and count correct | NOT RUN |
| TC-EXP-004 | Filtered CSV matching set complete | NOT RUN |
| TC-EXP-005 | JSON valid version and stable fields | NOT RUN |
| TC-EXP-006 | Export preserves CJK and original raw strings | NOT RUN |
| TC-EXP-007 | Leading zeros and quoted strings roundtrip | NOT RUN |
| TC-EXP-008 | Unknown null and explicit zero/false distinguish | NOT RUN |
| TC-EXP-009 | Tags roundtrip semantically | NOT RUN |
| TC-EXP-010 | Formula-like text inert XLSX | NOT RUN |
| TC-EXP-011 | CSV reversible escaping formula and apostrophe literals | NOT RUN |
| TC-EXP-012 | Untrusted CSV apostrophe not stripped | NOT RUN |
| TC-EXP-013 | Cross-DB XLSX roundtrip destination identity recomputed | NOT RUN |
| TC-EXP-014 | Cross-DB CSV roundtrip destination identity recomputed | NOT RUN |
| TC-EXP-015 | Auxiliary XLSX sheets not double imported | NOT RUN |
| TC-EXP-016 | No secret/config/host path in any export | NOT RUN |

### BAK (16 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-BAK-001 | Backup CLI valid on Windows | NOT RUN |
| TC-BAK-002 | Backup CLI valid on Linux | NOT RUN |
| TC-BAK-003 | Manifest schema/format/DB version recorded | NOT RUN |
| TC-BAK-004 | SHA-256 verifies all package entries | NOT RUN |
| TC-BAK-005 | Backup outside project path | NOT RUN |
| TC-BAK-006 | Reject corrupted checksum | NOT RUN |
| TC-BAK-007 | Reject unsupported package version | NOT RUN |
| TC-BAK-008 | Reject unsafe path/oversize archive | NOT RUN |
| TC-BAK-009 | Missing required dump/manifest fails | NOT RUN |
| TC-BAK-010 | Mandatory pre-restore backup and verification | NOT RUN |
| TC-BAK-011 | Restore into isolated database validates schema/counts/FKs | NOT RUN |
| TC-BAK-012 | Restored app starts and ready | NOT RUN |
| TC-BAK-013 | Synthetic source and destination semantic equality | NOT RUN |
| TC-BAK-014 | Injected restore failure leaves original intact | NOT RUN |
| TC-BAK-015 | Confirmation required before switch to restored database | NOT RUN |
| TC-BAK-016 | Clean only owned temporary resources | NOT RUN |

### UI (28 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-UI-001 | Home actually visible after load with CSS | NOT RUN |
| TC-UI-002 | All seven routes visible, refresh navigation works | NOT RUN |
| TC-UI-003 | Hidden menu trigger/close and current page | NOT RUN |
| TC-UI-004 | Collection table field columns preferences | NOT RUN |
| TC-UI-005 | Filter/sort/pagination via server query | NOT RUN |
| TC-UI-006 | Detail drawer common across three item views | NOT RUN |
| TC-UI-007 | Drawer retains previous list context | NOT RUN |
| TC-UI-008 | Layered form minimal and advanced fields | NOT RUN |
| TC-UI-009 | Edit invalid field validation visible | NOT RUN |
| TC-UI-010 | Unsaved changes prompt on close | NOT RUN |
| TC-UI-011 | Delete impact preview confirmation | NOT RUN |
| TC-UI-012 | Quantity correction feedback | NOT RUN |
| TC-UI-013 | Preorder arrival preview and partial confirm | NOT RUN |
| TC-UI-014 | Preorder cancel preview and confirm | NOT RUN |
| TC-UI-015 | Wishlist conversion keep option | NOT RUN |
| TC-UI-016 | Merge preview/cancel/confirm | NOT RUN |
| TC-UI-017 | Customization transfer preview/cancel/confirm | NOT RUN |
| TC-UI-018 | Four catalog regions, in-use reference message | NOT RUN |
| TC-UI-019 | Import wizard five steps, invalid rows errors | NOT RUN |
| TC-UI-020 | Import stale preview and retry via refresh | NOT RUN |
| TC-UI-021 | Export formats/scope actual downloads | NOT RUN |
| TC-UI-022 | Settings only preferences/version info | NOT RUN |
| TC-UI-023 | Loading/empty/no-filter-match visibly distinct | NOT RUN |
| TC-UI-024 | Network/validation/conflict/uncertain write states | NOT RUN |
| TC-UI-025 | Double-submit disabled and version conflict safe | NOT RUN |
| TC-UI-026 | Approved tokens and actual app match mockups | NOT RUN |
| TC-UI-027 | Desktop and compact viewport layout | NOT RUN |
| TC-UI-028 | Chromium full workflow, Firefox/WebKit core smoke | NOT RUN |

### L10N (22 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-L10N-001 | zh-TW default locale and html lang | NOT RUN |
| TC-L10N-002 | English switch translates menus and errors | NOT RUN |
| TC-L10N-003 | Japanese switch translates menus and errors | NOT RUN |
| TC-L10N-004 | Language switch while editing retains form values | NOT RUN |
| TC-L10N-005 | Language switch preserves route/filter/page/drawer | NOT RUN |
| TC-L10N-006 | Locale preferences persist without private data | NOT RUN |
| TC-L10N-007 | Raw user text never translated | NOT RUN |
| TC-L10N-008 | Enum and exchange codes invariant across locale | NOT RUN |
| TC-L10N-009 | Long localized labels no clipping/blocking | NOT RUN |
| TC-L10N-010 | Fonts render CJK offline and license recorded | NOT RUN |
| TC-L10N-011 | Keyboard-only menu open/dismiss and navigation | NOT RUN |
| TC-L10N-012 | Drawer focus moves and restores | NOT RUN |
| TC-L10N-013 | Modal focus contained, Escape safe | NOT RUN |
| TC-L10N-014 | Form error summary and per-field association | NOT RUN |
| TC-L10N-015 | Accessible table headings and sort labels | NOT RUN |
| TC-L10N-016 | Visible focus and no keyboard trap | NOT RUN |
| TC-L10N-017 | Contrast checks normal/large/control | NOT RUN |
| TC-L10N-018 | Status not reliant on color | NOT RUN |
| TC-L10N-019 | Reduced motion respect | NOT RUN |
| TC-L10N-020 | 200% zoom and 320 CSS px reflow checks | NOT RUN |
| TC-L10N-021 | Automated axe scan all page/state representatives | NOT RUN |
| TC-L10N-022 | Manual screen reader/core flows documented | NOT RUN |

### SEC (24 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-SEC-001 | Gitleaks working files zero findings | NOT RUN |
| TC-SEC-002 | Gitleaks main and all refs zero findings | NOT RUN |
| TC-SEC-003 | Case-insensitive ignore canaries for sensitive formats | NOT RUN |
| TC-SEC-004 | Build-context canaries excluded, necessary files included | NOT RUN |
| TC-SEC-005 | No real data under repo/static paths | NOT RUN |
| TC-SEC-006 | Fresh secrets and template placeholders refused | NOT RUN |
| TC-SEC-007 | Localhost bind only (external host attempt fails) | NOT RUN |
| TC-SEC-008 | DB no host publish | NOT RUN |
| TC-SEC-009 | Unapproved Host denied | NOT RUN |
| TC-SEC-010 | Unapproved Origin mutation denied | NOT RUN |
| TC-SEC-011 | CORS not permissive, content type enforced | NOT RUN |
| TC-SEC-012 | Security headers and CSP verified browser | NOT RUN |
| TC-SEC-013 | No external CDN requests | NOT RUN |
| TC-SEC-014 | XSS strings literal in model/notes/import errors | NOT RUN |
| TC-SEC-015 | SQL injection payload search/catalog harmless | NOT RUN |
| TC-SEC-016 | Upload byte/row limits and malformed type bounded | NOT RUN |
| TC-SEC-017 | XLSX macro/formula and archive traversal rejected | NOT RUN |
| TC-SEC-018 | CSV injection-safe export and roundtrip | NOT RUN |
| TC-SEC-019 | Backup archive integrity and unsafe paths rejected | NOT RUN |
| TC-SEC-020 | No credentials in logs/errors/export manifests | NOT RUN |
| TC-SEC-021 | Session temporary data inaccessible via static files | NOT RUN |
| TC-SEC-022 | No sensitive collection data in localStorage | NOT RUN |
| TC-SEC-023 | Least privilege DML vs migration/restore | NOT RUN |
| TC-SEC-024 | Test cleanup exact ownership, no foreign resources deleted | NOT RUN |

### PERF (12 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-PERF-001 | Record CPU RAM OS Docker versions and resource limits | NOT RUN |
| TC-PERF-002 | Deterministic 10k synthetic items incl realistic tags/status | NOT RUN |
| TC-PERF-003 | Warm-up and measured list p50/p95/max | NOT RUN |
| TC-PERF-004 | Search plus representative filters p50/p95 | NOT RUN |
| TC-PERF-005 | Write revision operations p95 and correctness | NOT RUN |
| TC-PERF-006 | Overview aggregate p95 | NOT RUN |
| TC-PERF-007 | 10k import preview timing and peak memory | NOT RUN |
| TC-PERF-008 | 10k commit timing and invariant checks | NOT RUN |
| TC-PERF-009 | Full matching export duration and correctness | NOT RUN |
| TC-PERF-010 | Five concurrent sessions observational throughput/errors | NOT RUN |
| TC-PERF-011 | 50k capacity exploratory, no invented measurements | NOT RUN |
| TC-PERF-012 | Compare explain plans, memory and error budgets | NOT RUN |

### GATE (12 scenarios)
| Test ID | Scenario / expected outcome | Status |
|---|---|---|
| TC-GATE-001 | Phase 1A report and deviation retained | NOT RUN |
| TC-GATE-002 | Scope exclusion check and ADR numbering review | NOT RUN |
| TC-GATE-003 | Approved dependency/architecture change check | NOT RUN |
| TC-GATE-004 | Requirements-to-ADR-to-tests completeness | NOT RUN |
| TC-GATE-005 | Coverage reports by module and critical branches | NOT RUN |
| TC-GATE-006 | Design concept and final mockup owner approval | NOT RUN |
| TC-GATE-007 | Frontend actual browser gate vs approved visual | NOT RUN |
| TC-GATE-008 | Each phase gate reports pass/fail/skipped evidence | NOT RUN |
| TC-GATE-009 | Final twelve release conditions checked | NOT RUN |
| TC-GATE-010 | Real import blocked until explicit Frank approval | NOT RUN |
| TC-GATE-011 | Docs/schema/API/tests match deployed candidate | NOT RUN |
| TC-GATE-012 | Defects severity and owner acceptance recorded | NOT RUN |

## Requirements traceability matrix
ADR-to-requirement-to-test ranges are design traceability, not executed results. Range indicates suite coverage candidates; refine exact individual case mapping during each implementation slice per E-03 and verify no uncovered requirements.
| ADR | Requirement(s) | Test cases (candidate range) |
|---|---|---|
| ADR-001 | REQ-01 REQ-07 | TC-PRE-001–016, TC-ARC-001–016 |
| ADR-002 | NFR-01 | TC-ARC-001–016 |
| ADR-003 | NFR-01 | TC-DB-001–024, TC-ARC-001–016 |
| ADR-004 | NFR-01 | TC-ARC-001–016 |
| ADR-005 | REQ-20 SEC-01 | TC-SEC-001–024, TC-ARC-001–016 |
| ADR-006 | REQ-04 | TC-DB-001–024, TC-CAT-001–012 |
| ADR-007 | REQ-05 | TC-DB-001–024, TC-CRUD-001–016 |
| ADR-008 | REQ-06 | TC-ID-001–024 |
| ADR-009 | REQ-14 | TC-IMP-001–032 |
| ADR-010 | NFR-05 | TC-GATE-001–012 |
| ADR-011 | REQ-03 | TC-CAT-001–012, TC-CRUD-001–016 |
| ADR-012 | REQ-03 | TC-CRUD-001–016, TC-ID-001–024 |
| ADR-013 | REQ-03 REQ-09 | TC-CRUD-001–016, TC-MUT-001–016 |
| ADR-014 | REQ-03 | TC-CRUD-001–016 |
| ADR-015 | REQ-03 | TC-DB-001–024, TC-CRUD-001–016 |
| ADR-016 | REQ-03 | TC-CRUD-001–016 |
| ADR-017 | REQ-03 | TC-CRUD-001–016, TC-ID-001–024 |
| ADR-018 | REQ-13 | TC-CAT-001–012 |
| ADR-019 | REQ-05 | TC-CRUD-001–016 |
| ADR-020 | NFR-02 | TC-DB-001–024, TC-PERF-001–012 |
| ADR-021 | REQ-03 | TC-CRUD-001–016, TC-ID-001–024 |
| ADR-022 | REQ-03 | TC-CRUD-001–016, TC-QRY-001–016 |
| ADR-023 | REQ-13 | TC-CAT-001–012, TC-DB-001–024 |
| ADR-024 | REQ-02 UI-01 | TC-UI-001–028 |
| ADR-025 | NFR-02 | TC-DB-001–024 |
| ADR-026 | REQ-01 | TC-GATE-001–012 |
| ADR-027 | REQ-05 | TC-PRE-001–016, TC-CRUD-001–016 |
| ADR-028 | REQ-06 | TC-ID-001–024 |
| ADR-029 | NFR-02 REQ-06 | TC-ID-001–024, TC-DB-001–024 |
| ADR-030 | REQ-07 NFR-03 | TC-PRE-001–016, TC-CON-001–020 |
| ADR-031 | REQ-05 REQ-08 | TC-PRE-001–016 |
| ADR-032 | REQ-09 | TC-MUT-001–016 |
| ADR-033 | REQ-05 REQ-02 | TC-CRUD-001–016, TC-UI-001–028 |
| ADR-034 | NFR-03 NFR-05 | TC-CON-001–020 |
| ADR-035 | REQ-08 | TC-PRE-001–016 |
| ADR-036 | NFR-01 NFR-02 | TC-ARC-001–016 |
| ADR-037 | NFR-02 | TC-API-001–016 |
| ADR-038 | REQ-11 | TC-QRY-001–016 |
| ADR-039 | REQ-10 | TC-MUT-001–016, TC-CON-001–020 |
| ADR-040 | REQ-09 | TC-MUT-001–016 |
| ADR-041 | NFR-03 | TC-CON-001–020, TC-API-001–016 |
| ADR-042 | NFR-02 | TC-API-001–016 |
| ADR-043 | NFR-05 | TC-DB-001–024 |
| ADR-044 | NFR-03 | TC-CON-001–020, TC-API-001–016 |
| ADR-045 | REQ-14 REQ-16 | TC-IMP-001–032, TC-EXP-001–016 |
| ADR-046 | REQ-14 | TC-IMP-001–032 |
| ADR-047 | REQ-14 | TC-IMP-001–032 |
| ADR-048 | REQ-15 | TC-IMP-001–032 |
| ADR-049 | REQ-15 | TC-IMP-001–032, TC-CON-001–020 |
| ADR-050 | REQ-16 | TC-EXP-001–016 |
| ADR-051 | REQ-17 | TC-BAK-001–016 |
| ADR-052 | REQ-17 | TC-BAK-001–016 |
| ADR-053 | NFR-04 | TC-DB-001–024 |
| ADR-054 | SEC-04 REQ-17 | TC-SEC-001–024, TC-IMP-001–032, TC-EXP-001–016, TC-BAK-001–016 |
| ADR-055 | REQ-17 | TC-BAK-001–016 |
| ADR-056 | REQ-14 | TC-IMP-001–032, TC-ARC-001–016 |
| ADR-057 | REQ-14 REQ-15 | TC-IMP-001–032 |
| ADR-058 | REQ-14 | TC-IMP-001–032, TC-CAT-001–012 |
| ADR-059 | REQ-15 SEC-04 | TC-IMP-001–032, TC-CON-001–020 |
| ADR-060 | REQ-15 | TC-IMP-001–032 |
| ADR-061 | REQ-16 | TC-EXP-001–016 |
| ADR-062 | REQ-17 | TC-BAK-001–016 |
| ADR-063 | SEC-06 | TC-GATE-001–012 |
| ADR-064 | SEC-04 | TC-IMP-001–032, TC-SEC-001–024 |
| ADR-065 | NFR-01 | TC-ARC-001–016, TC-UI-001–028 |
| ADR-066 | NFR-08 | TC-UI-001–028 |
| ADR-067 | UI-01 REQ-12 | TC-UI-001–028 |
| ADR-068 | UI-01 | TC-UI-001–028 |
| ADR-069 | NFR-08 | TC-UI-001–028, TC-GATE-001–012 |
| ADR-070 | REQ-19 UI-01 | TC-UI-001–028 |
| ADR-071 | REQ-19 | TC-UI-001–028, TC-SEC-001–024 |
| ADR-072 | NFR-07 | TC-L10N-001–022 |
| ADR-073 | NFR-08 | TC-GATE-001–012 |
| ADR-074 | NFR-01 | TC-ARC-001–016, TC-SEC-001–024 |
| ADR-075 | REQ-18 | TC-L10N-001–022 |
| ADR-076 | REQ-12 | TC-UI-001–028 |
| ADR-077 | REQ-19 | TC-UI-001–028 |
| ADR-078 | REQ-12 REQ-19 | TC-UI-001–028 |
| ADR-079 | REQ-07 UI-02 | TC-UI-001–028, TC-PRE-001–016 |
| ADR-080 | REQ-08 | TC-PRE-001–016, TC-UI-001–028 |
| ADR-081 | REQ-04 | TC-CAT-001–012, TC-UI-001–028 |
| ADR-082 | REQ-14 UI-01 | TC-IMP-001–032, TC-UI-001–028 |
| ADR-083 | REQ-16 | TC-EXP-001–016, TC-UI-001–028 |
| ADR-084 | REQ-20 | TC-UI-001–028, TC-SEC-001–024 |
| ADR-085 | UI-02 | TC-UI-001–028, TC-API-001–016 |
| ADR-086 | UI-02 | TC-UI-001–028, TC-MUT-001–016 |
| ADR-087 | REQ-18 | TC-L10N-001–022 |
| ADR-088 | REQ-18 | TC-L10N-001–022, TC-UI-001–028 |
| ADR-089 | REQ-18 | TC-L10N-001–022 |
| ADR-090 | REQ-18 NFR-02 | TC-L10N-001–022, TC-CAT-001–012 |
| ADR-091 | REQ-18 REQ-16 | TC-L10N-001–022, TC-EXP-001–016 |
| ADR-092 | NFR-07 | TC-UI-001–028, TC-L10N-001–022 |
| ADR-093 | NFR-07 | TC-L10N-001–022 |
| ADR-094 | NFR-07 | TC-L10N-001–022 |
| ADR-095 | UI-03 | TC-L10N-001–022, TC-SEC-001–024 |
| ADR-096 | NFR-07 | TC-L10N-001–022 |
| ADR-097 | NFR-07 UI-03 | TC-L10N-001–022 |
| ADR-098 | NFR-08 | TC-UI-001–028 |
| ADR-099 | NFR-08 | TC-GATE-001–012 |
| ADR-100 | NFR-08 | TC-GATE-001–012 |
| ADR-101 | UI-01 UI-02 | TC-UI-001–028 |
| ADR-102 | NFR-08 | TC-UI-001–028 |
| ADR-103 | NFR-08 | TC-GATE-001–012 |
| ADR-104 | NFR-08 | TC-GATE-001–012 |
| ADR-105 | NFR-05 UI-02 | TC-GATE-001–012 |
| ADR-106 | SEC-03 UI-03 | TC-SEC-001–024, TC-UI-001–028 |
| ADR-107 | NFR-05 | TC-GATE-001–012 |
| ADR-108 | REQ-01 | TC-GATE-001–012 |
| ADR-109 | REQ-04 | TC-CAT-001–012 |
| ADR-110 | NFR-02 | TC-ID-001–024 |
| ADR-111 | NFR-03 | TC-CON-001–020, TC-DB-001–024 |
| ADR-112 | REQ-15 | TC-IMP-001–032, TC-CON-001–020 |
| ADR-113 | NFR-04 | TC-DB-001–024 |
| ADR-114 | NFR-05 | TC-GATE-001–012 |
| ADR-115 | NFR-05 | TC-GATE-001–012 |
| ADR-116 | NFR-02 | TC-DB-001–024 |
| ADR-117 | NFR-02 | TC-ID-001–024 |
| ADR-118 | NFR-02 | TC-API-001–016 |
| ADR-119 | NFR-02 | TC-API-001–016 |
| ADR-120 | NFR-03 | TC-CON-001–020 |
| ADR-121 | NFR-02 | TC-ARC-001–016 |
| ADR-122 | NFR-01 | TC-ARC-001–016, TC-UI-001–028 |
| ADR-123 | NFR-05 | TC-ARC-001–016, TC-GATE-001–012 |
| ADR-124 | NFR-01 | TC-ARC-001–016 |
| ADR-125 | SEC-01 SEC-02 | TC-SEC-001–024, TC-DB-001–024 |
| ADR-126 | NFR-04 | TC-DB-001–024 |
| ADR-127 | NFR-06 | TC-PERF-001–012 |
| ADR-128 | NFR-05 | TC-GATE-001–012 |
| ADR-129 | NFR-02 NFR-05 | TC-ID-001–024 |
| ADR-130 | NFR-05 | TC-DB-001–024 |
| ADR-131 | NFR-03 NFR-05 | TC-CON-001–020 |
| ADR-132 | REQ-16 | TC-EXP-001–016 |
| ADR-133 | REQ-17 SEC-06 | TC-BAK-001–016 |
| ADR-134 | NFR-05 UI-01 | TC-UI-001–028 |
| ADR-135 | NFR-07 | TC-L10N-001–022 |
| ADR-136 | SEC-01 SEC-02 SEC-03 SEC-04 | TC-SEC-001–024 |
| ADR-137 | SEC-05 | TC-ARC-001–016, TC-SEC-001–024 |
| ADR-138 | NFR-06 | TC-PERF-001–012 |
| ADR-139 | NFR-06 | TC-GATE-001–012 |
| ADR-140 | NFR-05 | TC-GATE-001–012 |
| ADR-141 | NFR-05 | TC-GATE-001–012 |
| ADR-142 | NFR-05 | TC-GATE-001–012 |
| ADR-143 | NFR-05 SEC-06 | TC-GATE-001–012 |

## Verification gates
Phase 2: actual MySQL migrations, core DTOs/identity/CRUD/status/search/transactions, per-slice tests, no unrelated changes. Phase 3: visual concept then approved final visuals, working frontend real browser and a11y/i18n. Phase 4: reproducible build/CI and protections. Phase 5: controlled fault, performance, roundtrip/restore/security. Phase 6: documentation, defects, all release criteria. Owner approves each gate separately.

## Twelve final release conditions (ADR-143)
1. Core function and API tests pass.
2. Real MySQL integrity/migrations pass.
3. Concurrency/failure/rollback tests pass.
4. Real browser + cross-browser core flows pass.
5. Three-language and WCAG 2.2 AA targeted automated/manual checks pass.
6. XLSX/CSV semantic round-trip and JSON export verified.
7. Backup/isolated restore drill completed with verified recovery.
8. Repository/runtime/data exchange security scans and tests pass.
9. Performance and coverage thresholds met with reproducible evidence.
10. No P0/P1 or release-blocking P2; documented lower defects accepted.
11. Docs/ADR/RTM/API/schema and release candidate consistent; Git clean/verified.
12. Frank explicitly accepts and authorizes release; real data import separately authorized only afterwards.

No final gate has been executed by this documentation task.

## Reverse requirement index
| Requirement | ADR references | Suites |
|---|---|---|
| NFR-01 | ADR-002, ADR-003, ADR-004, ADR-036, ADR-065, ADR-074, ADR-122, ADR-124 | ARC, DB, SEC, UI |
| NFR-02 | ADR-020, ADR-025, ADR-029, ADR-036, ADR-037, ADR-042, ADR-090, ADR-110, ADR-116, ADR-117, ADR-118, ADR-119, ADR-121, ADR-129 | API, ARC, CAT, DB, ID, L10N, PERF |
| NFR-03 | ADR-030, ADR-034, ADR-041, ADR-044, ADR-111, ADR-120, ADR-131 | API, CON, DB, PRE |
| NFR-04 | ADR-053, ADR-113, ADR-126 | DB |
| NFR-05 | ADR-010, ADR-034, ADR-043, ADR-105, ADR-107, ADR-114, ADR-115, ADR-123, ADR-128, ADR-129, ADR-130, ADR-131, ADR-134, ADR-140, ADR-141, ADR-142, ADR-143 | ARC, CON, DB, GATE, ID, UI |
| NFR-06 | ADR-127, ADR-138, ADR-139 | GATE, PERF |
| NFR-07 | ADR-072, ADR-092, ADR-093, ADR-094, ADR-096, ADR-097, ADR-135 | L10N, UI |
| NFR-08 | ADR-066, ADR-069, ADR-073, ADR-098, ADR-099, ADR-100, ADR-102, ADR-103, ADR-104 | GATE, UI |
| REQ-01 | ADR-001, ADR-026, ADR-108 | ARC, GATE, PRE |
| REQ-02 | ADR-024, ADR-033 | CRUD, UI |
| REQ-03 | ADR-011, ADR-012, ADR-013, ADR-014, ADR-015, ADR-016, ADR-017, ADR-021, ADR-022 | CAT, CRUD, DB, ID, MUT, QRY |
| REQ-04 | ADR-006, ADR-081, ADR-109 | CAT, DB, UI |
| REQ-05 | ADR-007, ADR-019, ADR-027, ADR-031, ADR-033 | CRUD, DB, PRE, UI |
| REQ-06 | ADR-008, ADR-028, ADR-029 | DB, ID |
| REQ-07 | ADR-001, ADR-030, ADR-079 | ARC, CON, PRE, UI |
| REQ-08 | ADR-031, ADR-035, ADR-080 | PRE, UI |
| REQ-09 | ADR-013, ADR-032, ADR-040 | CRUD, MUT |
| REQ-10 | ADR-039 | CON, MUT |
| REQ-11 | ADR-038 | QRY |
| REQ-12 | ADR-067, ADR-076, ADR-078 | UI |
| REQ-13 | ADR-018, ADR-023 | CAT, DB |
| REQ-14 | ADR-009, ADR-045, ADR-046, ADR-047, ADR-056, ADR-057, ADR-058, ADR-082 | ARC, CAT, EXP, IMP, UI |
| REQ-15 | ADR-048, ADR-049, ADR-057, ADR-059, ADR-060, ADR-112 | CON, IMP |
| REQ-16 | ADR-045, ADR-050, ADR-061, ADR-083, ADR-091, ADR-132 | EXP, IMP, L10N, UI |
| REQ-17 | ADR-051, ADR-052, ADR-054, ADR-055, ADR-062, ADR-133 | BAK, EXP, IMP, SEC |
| REQ-18 | ADR-075, ADR-087, ADR-088, ADR-089, ADR-090, ADR-091 | CAT, EXP, L10N, UI |
| REQ-19 | ADR-070, ADR-071, ADR-077, ADR-078 | SEC, UI |
| REQ-20 | ADR-005, ADR-084 | ARC, SEC, UI |
| SEC-01 | ADR-005, ADR-125, ADR-136 | ARC, DB, SEC |
| SEC-02 | ADR-125, ADR-136 | DB, SEC |
| SEC-03 | ADR-106, ADR-136 | SEC, UI |
| SEC-04 | ADR-054, ADR-059, ADR-064, ADR-136 | BAK, CON, EXP, IMP, SEC |
| SEC-05 | ADR-137 | ARC, SEC |
| SEC-06 | ADR-063, ADR-133, ADR-143 | BAK, GATE |
| UI-01 | ADR-024, ADR-067, ADR-068, ADR-070, ADR-082, ADR-101, ADR-134 | IMP, UI |
| UI-02 | ADR-079, ADR-085, ADR-086, ADR-101, ADR-105 | API, GATE, MUT, PRE, UI |
| UI-03 | ADR-095, ADR-097, ADR-106 | L10N, SEC, UI |

## Reconciliation test obligations
338 planning cases remain the starting inventory, not executed results or a quota. Existing suite-range RTM is not yet exact acceptance-criterion traceability; each slice must link specific cases, levels, gate and evidence before acceptance. Add or refine cases for nullable brand origin, explicit false/zero, incomplete identity, tag deletion revision, same-source/target rejection, concurrent session commit/cancel, restore write exclusion, missing/null Origin and cross-site multipart. Coverage thresholds apply to backend 85%, core 95%, identity 100%, import 90%, frontend 80%, frontend core 90%; enumerate critical branches and module boundaries. Preserve 10k benchmark targets and 50k exploratory scope. No tests executed here.

## Governance amendment AMD-04 (2026-12-22)
Approved by Frank in DCMS-B1-GOVERNANCE-CLOSEOUT-01. It changes how results are judged, not the planned cases, the golden vectors or the thresholds. General acceptance and evidence rules: [Workflow V3.0](AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V3.0.md) §§5 and 7.
- Gates are Class A (blocking), B (deliverable after a recorded risk assessment and owner approval) or C (advisory). A failed mandatory functional, integrity or security check is Class A.
- Keep E-01/E-02 thresholds and calculate coverage with coverage.py lines and branches combined. List critical behavior and unverified scope by risk. Where applicable, cover migration failure/recovery, transaction integrity, concurrency and locks, identity and duplicates, revision conflicts, database privileges, security boundaries and data exclusion, error handling and uncertain commit outcomes.
- Apply E-03 using the risk tiers in Workflow V3.0 §5.3. [Batch 1](archive/contracts/BATCH1_TRACEABILITY.md) and [Batch 2](archive/contracts/BATCH2_TRACEABILITY.md) retain their accepted evidence and limits. [Batch 3](contracts/BATCH3_TRACEABILITY.md) was accepted with ACC-04.
- A status never changes because a rule changed: PARTIAL and NOT RUN stay until evidence exists.

## CA-01 supplementary acceptance (2026-12-23)
Approved with CA-01 (DECISIONS P3-05, P3-06; [API_SPEC.md](API_SPEC.md) AMD-07, AMD-08). These cases are in addition to the 338 planning cases, which are unchanged. The status column stays as planned; what has run since Phase 3 Batch 01 (server side of AMD-07 and AMD-08) is in [TEST_EVIDENCE.md](TEST_EVIDENCE.md), everything else is **NOT RUN**. Levels: Backend is integration against real MySQL; Frontend needs the real frontend and a real browser; Integration needs both or the recovery program; Performance uses 10,000 synthetic items and the protocol above. Earlier benchmark results are no evidence for these. Synthetic data only.

### EXT-02 collection statistics
| ID | Level | Scenario / expected outcome | Status |
|---|---|---|---|
| AC-02-1 | Backend | Each of the four distributions adds up to owned_quantity_total | PLANNED / NOT RUN |
| AC-02-2 | Backend | An item with 3 owned units counts 3, also when preordered or wished for; preorder-only, wishlist-only and zero items add nothing | PLANNED / NOT RUN |
| AC-02-3 | Backend | Receiving n units raises the matching groups by n; cancelling a preorder changes no distribution | PLANNED / NOT RUN |
| AC-02-4 | Integration | Unknown scale and unknown origin are listed as null groups and shown correctly in three languages | PLANNED / NOT RUN |
| AC-02-5 | Backend | An item whose brand origin differs from its market country counts under the origin | PLANNED / NOT RUN |
| AC-02-6 | Integration | Empty database: zero counts and four empty arrays; the page shows the empty state | PLANNED / NOT RUN |
| AC-02-7 | Frontend | 503 or a lost connection shows an error with retry, never zero or an empty collection | PLANNED / NOT RUN |
| AC-02-8 | Frontend | The overview does not read all items or walk GET /models pages to compute statistics | PLANNED / NOT RUN |
| AC-02-9 | Performance | With 10,000 synthetic items, GET /overview with distributions has p95 of at most 500 ms | PLANNED / NOT RUN |
| AC-02-10 | Backend | Without the parameter, and with false, the response has exactly the six existing fields, no owned_distribution key, and runs no distribution query | PLANNED / NOT RUN |
| AC-02-11 | Backend | An item with several tags is counted once | PLANNED / NOT RUN |
| AC-02-12 | Backend | Different items with equal quantities are all added (two items of 3 give 6) | PLANNED / NOT RUN |
| AC-02-13 | Backend | With a write committed during the request, totals and distributions of one response agree | PLANNED / NOT RUN |
| AC-02-14 | Frontend | Loading, empty database, records with nothing owned and error are visibly different | PLANNED / NOT RUN |

### EXT-03 tuning brand filtering
| ID | Level | Scenario / expected outcome | Status |
|---|---|---|---|
| AC-03-1 | Backend | Car brand A with tuning brand B returns only items that match both | PLANNED / NOT RUN |
| AC-03-2 | Backend | Every candidate name sent back as the only filter gives total_items equal to its model_count | PLANNED / NOT RUN |
| AC-03-3 | Backend | Case, full/half width (also half-width kana with voiced marks) and hiragana/katakana group together; accents, dakuten and handakuten stay apart; candidates, list and export agree | PLANNED / NOT RUN |
| AC-03-4 | Backend | With more matches than one page, totals and page count are right and no item is repeated or missing across pages | PLANNED / NOT RUN |
| AC-03-5 | Integration | For the same data and filters, XLSX, CSV and JSON exports hold the same items in the same order as all list pages | PLANNED / NOT RUN |
| AC-03-6 | Backend | An item with a tuning brand and is_customized=false is found; the two fields stay independent | PLANNED / NOT RUN |
| AC-03-7 | Integration | Names with &, %, _, +, Chinese and Japanese characters filter and export correctly | PLANNED / NOT RUN |
| AC-03-8 | Backend | A blank value returns 422; without the parameter, behaviour is as before for existing clients | PLANNED / NOT RUN |
| AC-03-9 | Backend | On real MySQL, grouping and filtering agree for every accent and kana case; hiragana and katakana group together (D18, P3-07); other Unicode edges are recorded | PLANNED / NOT RUN |
| AC-03-10 | Backend | Several tuner values are alternatives, other filters combine by AND, repeated values repeat no item | PLANNED / NOT RUN |
| AC-03-11 | Backend | 100 values and 100 characters are accepted; 101 of either return 422 | PLANNED / NOT RUN |
| AC-03-12 | Backend | The representative name is the smallest in binary order; names and list order do not change while the data is unchanged | PLANNED / NOT RUN |
| AC-03-13 | Backend | scope=all with status or tuner, and an export with page or page_size, return 422 | PLANNED / NOT RUN |
| AC-03-14 | Backend | A valid unused name gives an empty list and an empty export | PLANNED / NOT RUN |
| AC-03-15 | Backend | Identity golden vectors, duplicate detection and stored tuner text are unchanged | PLANNED / NOT RUN |
| AC-03-16 | Integration | After backup and restore of synthetic data, distributions and candidates equal those of the source | PLANNED / NOT RUN |
| AC-03-17 | Backend | Candidates include items with no units, omit NULL and blank values, and ignore page and filters | PLANNED / NOT RUN |
| AC-03-18 | Performance | With 10,000 synthetic items, list, search, count and export with tuner meet the approved targets; GET /tuners is measured (no separate target, deferred by P3-07); query plans are checked, also with lost table statistics | PLANNED / NOT RUN |

### Frontend behaviour
| ID | Level | Scenario / expected outcome | Status |
|---|---|---|---|
| AC-UI-1 | Frontend | A change by quick button, dropdown, condition chip or all-brands panel updates the others at once | PLANNED / NOT RUN |
| AC-UI-2 | Frontend | Switching Table and Garage keeps filters, page, total and items | PLANNED / NOT RUN |
| AC-UI-3 | Frontend | Changing search, filter, sort or page size on page 3 returns to page 1 | PLANNED / NOT RUN |
| AC-UI-4 | Frontend | A slower earlier response does not replace the newer result | PLANNED / NOT RUN |
| AC-UI-5 | Frontend | No matches differs from an empty collection and offers to clear the filters | PLANNED / NOT RUN |
| AC-UI-6 | Frontend | A missing or broken logo leaves a readable name and an intact layout | PLANNED / NOT RUN |
| AC-UI-7 | Frontend | Filters work by keyboard, selection is not shown by colour alone, a language switch keeps the conditions | PLANNED / NOT RUN |
| AC-UI-8 | Frontend | All assets work offline; no external request | PLANNED / NOT RUN |
| AC-UI-9 | Frontend | Create and edit offer existing tuning brand names and accept free text; a failed candidate request blocks neither (D19) | PLANNED / NOT RUN |
| AC-UI-10 | Frontend | Tuning brand pins last for the session only; localStorage holds no tuning brand text or other collection field (D20) | PLANNED / NOT RUN |
| AC-UI-11 | Integration | After a database switch and reload, stale candidates and preferences are handled without errors | PLANNED / NOT RUN |
| AC-UI-12 | Frontend | The terms of D14 and D22 appear in all three languages | PLANNED / NOT RUN |
| AC-UI-13 | Frontend | Collection and Wishlist keep separate query state, send status owned and wishlist, and default to 50 per page | PLANNED / NOT RUN |
| AC-UI-14 | Frontend | A selected candidate that disappears stays clearable; a failed candidate list does not block the item list; Preorders has no tuner quick filter | PLANNED / NOT RUN |
| AC-UI-15 | Integration | Import follows the five steps of DATA_EXCHANGE; a changed strategy needs a new preview; session limit, expiry, apply_changes and errors behave as contracted | PLANNED / NOT RUN |
| AC-UI-16 | Frontend | A filtered export from Collection or Wishlist uses that page's filters and shows the reimport warning when the header says false | PLANNED / NOT RUN |

## CA-02 supplementary acceptance (2026-12-23)
Approved with CA-02 (REQ-21; DECISIONS P3-08, P3-09; [API_SPEC.md](API_SPEC.md) AMD-09; [BATCH3_CONTRACT.md](contracts/BATCH3_CONTRACT.md) §7). These 26 cases are in addition to the 338 planning cases and the 48 cases of CA-01, which are unchanged. The status column stays as planned; what has run since is in [TEST_EVIDENCE.md](TEST_EVIDENCE.md). Levels as for CA-01. Only synthetic data and pictures generated by a program. No new performance threshold is set before there are measurements. AC-01-1 to AC-01-18 come from the CA-02-A analysis, AC-01-19 to AC-01-26 from the supplementary requirements.

### EXT-01 cover image
| ID | Level | Scenario / expected outcome | Status |
|---|---|---|---|
| AC-01-1 | Backend | JPEG, PNG and WebP can each be uploaded, read, replaced and removed; the revision advances with each change | PLANNED / NOT RUN |
| AC-01-2 | Backend | The stored image is an sRGB JPEG with the right orientation, no EXIF or GPS, a long edge of at most 1280 px, unchanged proportions, no upscaling and at most 512 KiB | PLANNED / NOT RUN |
| AC-01-3 | Backend | SVG, HEIC, animated, forged, truncated and oversized input is refused with the contracted code and changes nothing; the size limit also holds with a missing or false Content-Length | PLANNED / NOT RUN |
| AC-01-4 | Backend | A small file with too many pixels is refused before full decoding; peak memory of the largest permitted image is measured and bounded | PLANNED / NOT RUN |
| AC-01-5 | Backend | After an interrupted upload or a failed transaction the former cover is byte-identical | PLANNED / NOT RUN |
| AC-01-6 | Backend | A stale revision returns 409 for upload and removal; of two parallel replacements with the same revision one succeeds | PLANNED / NOT RUN |
| AC-01-7 | Integration | An unknown commit outcome is reported as unknown; the frontend reads the item and does not send again | PLANNED / NOT RUN |
| AC-01-8 | Backend | Deleting an item leaves no cover row; quantity zero, wishlist and preorder changes keep the cover | PLANNED / NOT RUN |
| AC-01-9 | Backend | The four cover combinations of a merge follow D24, invalid cover_from values return 422, a choice changed after the preview returns CONFIRMATION_MISMATCH, a cover changed after it STALE_DATA_VERSION, and a failed merge loses no cover | PLANNED / NOT RUN |
| AC-01-10 | Backend | After a customization transfer the source and an existing target keep their covers and a new target has none, also when the source reaches zero | PLANNED / NOT RUN |
| AC-01-11 | Integration | An import update keeps the cover and an imported new item has none; exports have the 25 fields and no cover or reference; the export page shows the notice | PLANNED / NOT RUN |
| AC-01-12 | Integration | After backup and restore every cover is byte-identical and matches its digest; changed content or digest fails the restore and leaves the data in use untouched | PLANNED / NOT RUN |
| AC-01-13 | Integration | A schema 2 backup restores and migrates to schema 3 with no covers; a program for schema 2 refuses a schema 3 package | PLANNED / NOT RUN |
| AC-01-14 | Integration | A volume with schema 2 can be used again by following the documented migration and resume steps | PLANNED / NOT RUN |
| AC-01-15 | Integration | After replacement, removal, or a restore that reuses the item ID, no old or wrong picture is shown on a new request | PLANNED / NOT RUN |
| AC-01-16 | Integration | A dump above 2 GiB can be backed up and restored without being held in memory; one above 12 GiB is refused clearly before packaging | PLANNED / NOT RUN |
| AC-01-17 | Frontend | A Garage page with present, missing and broken covers keeps its layout, shows whole cars, offers replace and remove for a broken cover, and makes no external request | PLANNED / NOT RUN |
| AC-01-18 | Performance | Measured and recorded: Garage page loading, upload time, average JPEG size, dump growth, ZIP compression, binary log growth, backup and restore time, peak disk and memory; the existing list targets are still met with covers present | PLANNED / NOT RUN |
| AC-01-19 | Backend | If-None-Match gives 304 only while item, cover and digest match; after a removal it gives 404; error responses are not cacheable; a missing or malformed v returns 422 | PLANNED / NOT RUN |
| AC-01-20 | Backend | Uploading content whose stored bytes are equal keeps revision and updated_at; with a stale revision it returns 409 | PLANNED / NOT RUN |
| AC-01-21 | Backend | With many parallel uploads one image is decoded at a time, waiting uploads are bounded, further ones are refused without a change, and other requests still answer | PLANNED / NOT RUN |
| AC-01-22 | Integration | Too little disk space, or an interruption while a backup is made, gives a clear error, leaves nothing that looks valid, and removes no existing backup | PLANNED / NOT RUN |
| AC-01-23 | Integration | If the safety backup before a restore exceeds the limit or the disk, the restore stops, the data in use is unchanged and resume works | PLANNED / NOT RUN |
| AC-01-24 | Frontend | When the item is created but its cover upload fails, the page says that the item is saved and retries only the cover; no second item is created | PLANNED / NOT RUN |
| AC-01-25 | Backend | List, detail, overview, filter and exchange queries do not read the content column | PLANNED / NOT RUN |
| AC-01-26 | Integration | Pillow is pinned with hashes, passes the dependency scan, and the built image decodes the three formats and no others | PLANNED / NOT RUN |
