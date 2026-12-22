# Engineering Lessons Learned Log
## 跨專案工程經驗與流程缺陷紀錄 V3.0

- 日期：2026-12-22
- 來源：DCMS Phase 2 / Batch 1–3、TOOLCHAIN-01/02、ENGINEERING-RETRO-01
- 適用：DCMS、Programming Odyssey 與未來軟體專案
- 搭配：AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V3.0.md
- 定位：持續更新的工程經驗紀錄，不自行取代正式規格或擴張操作授權。

> Problem First. Technology Second. Evidence Always.
> 管理工程成果，而不是工程師的每個動作。

## 1. 紀錄格式

每筆事件使用唯一 ID，記錄現象、根因、影響、修正、預防與狀態。狀態分為 OPEN、ACTION APPROVED、VERIFIED、DEFERRED、OBSERVED（已觀察經驗，非量化驗證）。核准改善不等於已完成實作或驗證。

嚴重程度：ERROR（實質工程或安全缺陷）、WARN（流程摩擦或非阻擋風險）、INFO（經驗與改善建議）。嚴重程度與驗收阻擋等級分開判斷。

## 2. 事件索引

| ID | 等級 | 事件 | 狀態 |
|---|---|---|---|
| ELL-001 | WARN | 過度治理與形式性阻擋 | ACTION APPROVED |
| ELL-002 | WARN | 依賴與工具授權過度細碎 | ACTION APPROVED |
| ELL-003 | WARN | 重複審查與 Token 浪費 | ACTION APPROVED |
| ELL-004 | ERROR | 測試全綠但未驗證真正風險 | VERIFIED（本批修正） |
| ELL-005 | WARN | 測試證據與驗收狀態不相稱 | ACTION APPROVED |
| ELL-006 | WARN | 歷史授權與追溯缺口 | ACTION APPROVED |
| ELL-007 | INFO | 為技術而技術 | ACTION APPROVED（DCMS 基礎架構方向） |
| ELL-008 | ERROR | 操作超出授權範圍 | OPEN（跨專案預防機制待驗證） |
| ELL-009 | WARN | 治理回饋循環 | ACTION APPROVED（待驗證） |
| ELL-010 | INFO | Slug-Dungeon 里程碑導向成功經驗 | OBSERVED |
| ELL-011 | WARN | 品質約束投資順序失衡 | ACTION APPROVED（待驗證） |
| ELL-012 | WARN | AI 交接與例行人工中轉 | ACTION APPROVED（待驗證） |

| ELL-013 | INFO | Claude ↔ Codex 自主審查閉環實驗 | VERIFIED(隔離小型實驗) |
| ELL-014 | INFO | Codex 審查指令僅限使用者叫用 | VERIFIED |
| ELL-015 | WARN | 審查代理預設可寫入、唯讀範圍有限 | ACTION APPROVED(待正式批次驗證) |
| ELL-016 | WARN | Codex 背景程序殘留 | OBSERVED |
| ELL-017 | WARN | Codex 信任目錄範圍過大 | VERIFIED(設定已收斂) |
| ELL-018 | ERROR | Recovery 跨系統狀態分散、設計不變量後置 | OPEN |
| ELL-019 | ERROR | 多檔修改部分套用及修改腳本引入回歸 | OPEN |
| ELL-020 | WARN | 使用完整驗證作為除錯迴圈 | OPEN |
| ELL-021 | WARN | 閘門全綠但文件同步未落實 | OPEN |
| ELL-022 | WARN | 工程規範改名未同步入口及檢查 | OPEN |
| ELL-023 | WARN | 小型產品過早預留與資源控制不足 | OPEN |

## 3. 詳細紀錄

### ELL-001 — Overgovernance
- 現象：DCMS-B1-IR-02 獨立回歸 575 項 pytest、15 項主機檢查通過，但整體仍 BLOCKED，主要剩餘問題為驗收來源、歷史審查、關鍵分支定義及 ADR 追溯。
- 根因：形式性程序與實質工程風險未分級。
- 影響：交付延遲、重複審查、人工決策與 Token 成本增加。
- 修正：採 Class A Hard Gate、Class B Conditional Gate、Class C Advisory；正式規格須經授權修訂，不能私自忽略。
- 預防：制定關卡時先說明它防止的失敗及必要證據；低風險文件缺口不自動阻擋交付。
- 狀態：ACTION APPROVED；GOVERNANCE-CLOSEOUT-01 尚待回報。

### ELL-002 — Dependency Approval Friction
- 現象：逐項核准依賴及工具的制度可能使符合要求、具有可信來源或安全認證的元件仍需等待人工放行。尚無具名套件遭拒及其認證的獨立證據，不將此概括為已證實的個別事件。
- 根因：將一般依賴選擇與重大安全／架構決策混為一談。
- 修正：批次內允許符合架構、相容性、授權條款及安全要求的正常依賴自主使用；優先可信來源、版本固定、適用簽章與完整性驗證。
- 預防：安全認證是證據而非絕對保證；缺少認證也不自動等於危險。明確惡意程式、供應鏈污染、重大可利用漏洞或資料安全風險仍須阻擋。掃描失敗不能視為通過。
- 狀態：ACTION APPROVED。

### ELL-003 — Review Loop / Token Waste
- 現象：實作、自我審查、獨立審查、修正及複審後，仍可能因治理缺口重啟完整審查。
- 根因：缺少審查終止條件、變更影響分析及證據重用規則。
- 修正：首次獨立審查聚焦實質風險；修正後針對 findings 與受影響範圍複審。僅文件變更且受測內容與環境條件一致時，重用有效證據，不預設重跑完整回歸。
- 預防：報告只提供結論、缺陷、證據路徑與待決事項；不重複貼整份規格。Sonnet 處理常規工作，Opus 用於高複雜度任務；獨立審查依風險選擇。
- 狀態：ACTION APPROVED。未量測實際 Token 或時間節省，不宣稱節省比例。

### ELL-004 — False Confidence from Green Tests
- 現象：原 Docker canary 只檢查 Git 過濾副本；正常 build context 仍可能包含未核准 SQL。Migration 測試及併發測試亦有不足，tag conflict 缺時間戳。
- 根因：測試未精確重現實際執行路徑或失敗條件。
- 修正：逐檔 migration allowlist、正常 Compose build canary、真實 MySQL 併發同步測試、衝突回應修正與變異測試。
- 證據：IR-02 獨立回歸通過；五項變異原始證據經審查，但 Codex 未獨立重跑全部變異。未發現真實資料外洩。
- 預防：測試驗證失敗原因，不只驗證 exit code；安全測試走正式部署路徑；覆蓋率不能取代行為驗證。
- 狀態：VERIFIED（本批修正，依 IR-02 回報）。

### ELL-005 — Evidence Scope Mismatch
- 現象：TC-SEC-005 的 PASS 超過實際 Git 交付集合篩檢的證據範圍；依賴稽核未涵蓋所有容器及 OS 套件。
- 根因：測試名稱、正式案例及證據範圍未對齊。
- 修正：TC-SEC-005 改列 PARTIAL，保留未驗證範圍；依賴稽核清楚標明範圍與查詢限制。
- 預防：PASS、PARTIAL、NOT RUN、BLOCKED 分開記錄；接受剩餘風險不等於測試通過。
- 狀態：ACTION APPROVED，待收尾驗證。

### ELL-006 — Authorization and Traceability Gaps
- 現象：Phase 2 Development Plan 未找到，歷史事前審查紀錄缺失；原始批次授權與核准已找回。
- 根因：授權來源分散於聊天與文件，追溯粒度未依風險區分。
- 修正：以正式凍結規格、批次授權、工程契約及後續核准決策作為本批驗收依據；接受事後獨立補審並保留程序偏差；採分層追溯。
- 預防：每批只維護一份簡潔授權紀錄，重要決策對應具體案例，一般決策允許套件層級對應。不得補造歷史核准。
- 狀態：ACTION APPROVED。

### ELL-007 — Technology-Driven Overengineering
- 現象：舊 Smart Inventory 引入 Redis、Nginx、Kubernetes 與微服務，但未建立足以證明其必要性的工程需求。
- 根因：從工具清單出發，而非從問題與量測出發。
- 修正：DCMS V1.0 採 modular monolith、MySQL、Docker Compose；Cloud Engineering Lab 在產品穩定後另行設計實驗。
- 預防：先定義需求、基準、假設及驗收，再選擇技術；負面實驗結果亦有價值。
- 狀態：ACTION APPROVED；不代表 Lab 已實作。

### ELL-008 — Authorization Scope Violation
- 現象：歷史 A11 偏差中，原授權只允許刪除指定 namespace，實際重置整個舊 Kubernetes 叢集。
- 根因：操作範圍未被充分約束及驗證。
- 修正：保留歷史偏差；未知資源不得操作；破壞性命令須核對目標與明確授權。
- 預防：隔離測試資源、確認資源歸屬、限制清理範圍；不得將自主工程授權解讀為全面管理權限。
- 狀態：OPEN（預防措施須在未來操作持續驗證）。

### ELL-009 — Governance Feedback Loop
- 現象：技術修正通過獨立驗證後，程序性缺口仍阻擋交付。
- 根因假設：治理規則與審查互相增加，缺乏終止條件及風險分級。
- 改善：依 Workflow V2.0 的 A/B/C 分級、影響分析、證據重用及有限重試預算執行；同一問題反覆出現時改做根因分析。
- 狀態：ACTION APPROVED；實際治理收尾及節省效果待驗證。

### ELL-010 — Milestone-driven Delivery
- 觀察：Slug-Dungeon Reborn 以可操作里程碑、編譯與遊玩回饋、自主除錯推進，依 Frank 回顧較少出現反覆審查循環。
- 可重用做法：小批次交付、快速回饋、普通缺陷自主修正；依產品資料與安全風險補足自動化驗證。
- 限制：不同專案風險不同，未量測兩者 Token 或開發時間差異。
- 狀態：OBSERVED。

### ELL-011 — Enforcement Priority and API Complexity
- 現象：過度依賴書面規則及人工審查，不能自動防止錯誤；API 特例與補丁可能增加偶然複雜度。
- 改善：依序投資程式碼與架構、靜態分析與 CI、自動化驗證、書面規範、人工審查。優先統一契約、明確邊界、型別與資料約束；保留有業務必要的例外。
- 預防：新規則先評估能否轉為架構約束、lint 或回歸測試；Property Testing 與形式化驗證依風險選用，不為工具而工具。
- 狀態：ACTION APPROVED；跨專案成效待驗證。

### ELL-012 — Manual AI Handoff Friction
- 現象：Frank 與 Yeji 反覆轉貼本機工程報告及審查指令，增加時間與 Token 成本。
- 改善：Claude Code 主導實作與修正，Codex 獨立讀取 Repository、diff 與原始證據並回傳 findings；Frank 與 Yeji 集中處理重大需求、架構及授權決策。
- 預防：以精簡交接紀錄、明確終止條件及隔離驗證建立閉環；無本機協調器時使用簡短手動交接，不宣稱已自動化。
- 狀態：ACTION APPROVED；本機協調器尚未實作或驗證。

### 歷史狀態補充（不回寫原始事件）

- Batch 1 已允收 ACC-01，checkpoint daf898b；Batch 2 已允收 ACC-02，checkpoint b470c7c。原始 ELL-001～012 內的狀態及「尚待回報」是事件當時記錄，不能當成最新專案進度；以本機 PROGRESS.md、DECISIONS.md 為準。
- Batch 2 自主閉環在正式專案成功運作：665 pytest 通過、5 項 Codex findings 全關閉；Codex 審查 Claude 的 Docker/MySQL 測試證據而非獨立重跑。
- Batch 3 尚未正式驗收；不能因 795 項 pytest、19 項 host checks 通過，就將未獨立複審的 9 項修正標作 VERIFIED。

以下五項取自 Batch 1 checkpoint daf898b 的 [V2.0 紀錄](archive/ENGINEERING_LESSONS_LEARNED_V2.0.md)，保留原文、證據與當時狀態。

### ELL-013 — Autonomous Review Loop Experiment
- 現象:TOOLCHAIN-01 在隔離暫存專案中,Claude 實作並通過 3 項初步測試後呼叫 Codex;Codex 找出刻意埋設、未在提示中透露的巢狀區間缺陷(COV-001)。
- 結果:一輪修正、4 項測試通過,同一 Codex thread 針對性複審回覆 CLOSED 後終止;使用者無需轉貼。
- 限制:單一埋設缺陷、極小程式,不代表正式批次的缺陷偵出率;未量測 Token 節省。
- 可重用做法:審查提示不透露預期答案;要求固定的首行結論;複審限定 finding 與新 diff。
- 狀態:VERIFIED(僅限流程可行性)。

### ELL-014 — Model-invocable Entry Points
- 現象:`/codex:review` 與 `/codex:adversarial-review` 標記 `disable-model-invocation: true`;可由 Claude 直接使用的是 `codex:codex-rescue` agent。
- 根因:外掛(1.0.6)將審查指令設計為使用者操作。
- 修正:自動審查一律走 `codex:codex-rescue`,不以直接執行腳本繞過指令限制。
- 預防:導入外掛前先確認各入口可由誰叫用;外掛升版後重新核對。
- 狀態:VERIFIED。

### ELL-015 — Write-capable Default of the Review Agent
- 現象:`codex:codex-rescue` 未被告知唯讀時會加 `--write`。TOOLCHAIN-01 兩次呼叫明確要求唯讀,工作紀錄均為 `write=false`、未回報改動檔案。
- 風險:唯讀靠每次提示,不是強制機制。`--write` 控制 Codex 沙箱;其 MCP 等外部工具是否同受限制尚未驗證。
- 修正:工程入口固定唯讀文字,禁止寫入型外部工具,審查前後比對工作樹。
- 狀態:ACTION APPROVED;待正式批次驗證。

### ELL-016 — Lingering Codex Broker Processes
- 現象:呼叫結束後 broker 與其子程序仍存活並占住工作目錄,暫存目錄無法刪除;停止該程序樹後清理成功。
- 修正:清理隔離資源前,以命令列中的工作目錄確認歸屬,只停止本次啟動的程序樹。
- 預防:不依程序名稱大量終止;未確認歸屬的程序不處理。
- 狀態:OBSERVED;SessionEnd hook 是否回收未驗證。

### ELL-017 — Over-broad Codex Trust Scope
- 現象:全域 `config.toml` 將 `c:\` 與使用者家目錄設為 trusted。受信任專案的 `.codex/` 設定與 hooks 會被載入。
- 風險:範圍內任何下載或解壓的專案,其專案層設定可能在未經個別確認下生效。實際繼承行為未驗證。
- 建議:僅保留實際開發目錄(目前為 `D:\smart-inventory`),其他專案需要時逐一加入。
- 狀態:VERIFIED(僅設定內容)。2026-12-22 經 Frank 核准,移除 `c:\` 與使用者家目錄兩項,僅保留 `D:\smart-inventory`;修改後可解析。

### ELL-018 — Recovery State Dispersion / Crash Model

- 現象（RETRO-01 確認）：journal phase、.env、兩份設定副本、Docker volume、容器掛載、MySQL 帳號鎖分散於不同操作；dcms_backup.py 多處寫入 phase，各 CLI 指令推斷進度。不變量在實作後才寫入契約。IR-11、IR-13 出現在修正新增內容。
- 根因假設（雙方共同診斷一致，尚未由重構驗證）：跨檔案、Docker、MySQL 的操作缺少統一當機復原模型。
- 影響：局部修正可能破壞其他狀態、增加例外、使寫入隔離、切換與回退難以完整驗證。
- 改善：先定義安全不變量、狀態／失敗表與故障注入；評估統一 journal intent + observed state 的純決策邏輯、冪等動作與結果驗證。個人產品可接受停機、人工確認、安全停止，避免假裝跨系統 ACID；不得犧牲資料保護。
- 驗證：先 L0 狀態轉移，再 L1/L2 實際 Docker/MySQL 中斷、失敗啟動、回退與寫入隔離；如實區分替身與真實演練。
- 狀態：OPEN。Recovery 共同根因有證據支持但未證實；不能推論所有資料表設計必然錯誤。

### ELL-019 — Partial Multi-file Edits

- 現象（RETRO-01 確認）：文件修改腳本中斷未套用；應用修改腳本只套用部分；腳本文字誤插 run_tests.py；reader 的 SAMPLE_ROWS 誤刪且初期單元測試未發現。
- 根因：跨檔修改無可靠全部成功／安全停止機制，未正確傳遞錯誤；未先核對實際差異。
- 改善：優先精準 Edit 或 patch；必要腳本先驗證全部錨點及目標、確保失敗可辨識、妥善保存原狀態。fail-fast 不等於原子回滾。修改後立即確認 diff、lint 及最小相關測試。
- 狀態：OPEN，待實際採用驗證。

### ELL-020 — Slow Feedback Loop

- 現象（RETRO-01 回報）：Batch 3 執行 verify_batch 5 次（3 過、2 失敗），共約 46 分鐘；兩次 Codex 審查約 9 分鐘。單元測試 514 項約 23 秒；全套閘門測試階段 500–600 秒。兩次失敗與腳本損壞、效能回歸有關。
- 根因：以最慢的完整驗證代替最小重現與快速回饋；只限制外層複審，未控制內層測試循環。
- 改善：L0 快速檢查及最小重現 → L1 受影響整合 → L2 真實環境演練 → L3 交付閘門；按 Workflow V3.0 計數。不要因局部失敗反覆跑全套。
- 限制：上述時間不是完整工時分布，也不等於 Token 計量。新預算能否節省資源仍待實測。
- 狀態：OPEN。

### ELL-021 — Green Gates, Stale Documents

- 現象：文件修改腳本中途失敗，閘門仍通過，Codex 發現 IR-15。僅通過測試不能證明實際規格修改已生效。
- 根因：變更核對與測試範圍未對齊。
- 改善：交付前核對預期文件 diff、有效版本引用與實際行為；對證據腳本本身執行針對性測試；不新增大型文件審批程序。
- 狀態：OPEN。

### ELL-022 — Non-atomic Workflow Adoption

- 現象：Batch 3 最後驗證後，工作樹的 Workflow V2.0 被 V2.1 替換，AGENTS.md 仍指向舊檔。check-repo-protection.sh 因將已追蹤但不存在路徑送入 tar 而失敗；不是腳本硬編碼 Workflow 檔名。
- 影響：最後測試與當前工作樹不同；新停止策略未在當前 session 生效。
- 改善：採用版本時一次完成入口、現行規則引用與相關檢查同步；統一來源，不改歷史紀錄。對 repo protection 正確處理實際交付集合的刪除、新增與改名，保留完整安全掃描與 canary。不得在審查快照或耗時驗證中突然改名。
- 狀態：OPEN，待同步及針對性驗證。

### ELL-023 — Right-sized Architecture and Bounded Autonomy

- 現象：個人本機收藏產品不需要大型雲端架構，但 Batch 3 因冗長跨系統復原流程與重複驗證累積逾兩小時，Owner 主動停止審查。共同唯讀診斷約七分鐘（15 分鐘授權、Codex High 一次、未執行測試），快速找出架構假設及執行差異。
- 反思：移除 Redis/Kubernetes 等基礎設施只是第一步；領域內部也可能過度分散、預留及抽象。規範或更多 Token 無法取代好的架構。整體 DB schema 是否過度分散尚需實證。
- 改善：KISS、YAGNI、高內聚及唯一權威來源；共同診斷後進行局部有界重構，允許合理停機與人工介入，保留現行必要功能及資料安全。無實際需求不提前擴充，Cloud Lab 隔離於日後。
- 控制：把失敗／完整驗證／審查／合作診斷／時間預算分開持久化；以受控入口及原生 hook 優先落實。不可把未安裝 hook、未取得 Token 統計或唯讀提示稱作強制保障。
- 證據限制：Batch 3 最後 Codex FAIL，九項後續修正待驗證，部分中斷情境僅替身單元測試；驗收仍暫停。合作診斷不等於獨立審查。
- 狀態：OPEN；本版記錄改善方向，等待實際實作與驗證。

## 4. 跨專案使用方式

本 Log 是事件與經驗來源，不是獨立治理規範。執行方式、資源預算、合作診斷、架構取捨、分層測試及安全授權以 Workflow V3.0 和專案正式規格為準。開始工作時只查閱相關事件，不重新產生整份摘要；新事件僅在有可重用教訓時追加，保留原始證據及狀態，不為每個普通 Bug 建立大型流程文件。

## 5. 建議機器可讀 Log 格式

```text
2026-12-22 WARN ELL-001 project=DCMS batch=B1 event=overgovernance status=ACTION_APPROVED
2026-12-22 ERROR ELL-004 project=DCMS batch=B1 event=build_context_test_gap status=VERIFIED
2026-12-22 WARN ELL-005 project=DCMS batch=B1 event=evidence_scope_mismatch status=ACTION_APPROVED
```

Shell 實務：`command >stdout.log 2>stderr.log` 分開保存輸出；`command >run.log 2>&1` 合併保存；`1>&2` 將標準輸出導向標準錯誤。此為紀錄設計的類比，不代表所有 WARN 都應造成非零退出碼。

## 6. 來源與限制

來源為 ChatGPT 專案已提供的 V2.0 ELL-001～012、V2.1 工程規範、TOOLCHAIN-01/02、Model Routing、Batch 1/2 結案、Batch 3 開發與停止報告、ENGINEERING-RETRO-01 診斷及 Frank 的架構簡化方向。保留原事件，新增 ELL-018～023；ELL-013～017 已從本機 Git 歷史逐條合併，ELL-018～023 維持原文及狀態。本版沒有操作筆電、重跑本機測試、獨立查證原始碼、安裝 hook 或核准 Batch 3 續行。歷史版本與事件當時的規範引用有意保留。
