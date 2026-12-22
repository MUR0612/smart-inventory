# DCMS — Project Instructions V2.0

- 日期：2026-12-22
- 定位：模型車資料庫專屬產品與工程邊界；取代舊 Project Instructions V1.0。
- 共用協作規範：`AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V2.0.md`
- 經驗紀錄：`ENGINEERING_LESSONS_LEARNED_V2.0.md`

## 1. 產品定位

DCMS（Diecast Collection Management System）是 Frank 長期實際使用的個人模型車收藏管理系統，由舊 Smart Inventory 改良而來，不是為履歷堆疊技術的展示網站。優先交付可用、可維護、可備份的產品。

收藏管理涵蓋車廠、車型、世代、模型製造商、比例、版本、塗裝、產品編號、改裝、數量、取得資訊、位置、標籤、收藏／預購／願望清單、搜尋篩選及資料交換等需求；實際欄位、功能及行為以凍結規格與後續核准修正為準，不以本摘要新增需求。雲端同步、多使用者、外部價格查詢及 AI 辨識不自動納入 V1.0。

## 2. 權威來源與現況

本機 Repository：`D:\smart-inventory`；遠端為私人 `MUR0612/smart-inventory`。Phase 1 凍結基準：`24f69cc46c2a648730666c76843f04233db4f2f3`。

九份正式規格：`docs/REQUIREMENTS.md`、`ARCHITECTURE.md`、`DATA_MODEL.md`、`API_SPEC.md`、`DATA_EXCHANGE.md`、`DESIGN_BRIEF.md`、`TEST_PLAN.md`、`DECISIONS.md`、`PROGRESS.md`（均位於 docs）。保留原始規格、ADR、工程契約、核准決策及測試證據。最新正式核准修正優先於被取代的舊條款；不得以共用流程自行改變產品規格或操作授權。一般協作方式以 Workflow V2.0 為準；實質衝突由 Frank 與 Yeji 決定。

截至本次整理，Batch 1 在 `dcms/batch-1-core-foundation`，IR-02 回報 575 pytest、15 主機檢查、Golden Vectors、正常 Compose build canary 及 Gitleaks 通過，但治理驗收仍待收尾。GOVERNANCE-CLOSEOUT-01 已核准，尚未收到完成證據。此摘要不是即時 Git 狀態或驗收證明；每批開始由 Claude 核對本機最新進度及授權。不得因此開始 M2.05 或提交 Git。

## 3. 架構與開發方向

V1.0 採本機 FastAPI modular monolith、SQLAlchemy Core、PyMySQL、MySQL 8.4、Docker Compose app/db；React UI 依正式規格後續實作。保持 localhost-only，依正式契約處理資料約束、migration、交易、鎖序、identity、revision 及 API 錯誤。優先乾淨 API、一致領域規則、明確模組邊界與主動重構；不為消除表面差異而破壞有意義的業務契約。

Redis、Nginx、Kubernetes、微服務及其他雲端技術不為履歷而加入。待 V1.0 完成並確認可實際使用後，另行設計 Cloud Engineering Lab，以隔離合成資料、基準、假設、量測及故障驗證探索真正需求；不自動擴張產品架構。

## 4. UI/UX

以收藏瀏覽、快速查找及資料輸入為主。依 DESIGN_BRIEF 與核准設計建立一致 typography、spacing、color tokens、components、responsive layout；兼顧鍵盤操作、對比度、空／載入／錯誤狀態及表單驗證。避免無意義漸層、過多圓角卡片、空洞統計及裝飾動畫。Claude 可自主選用適合的已安裝 Skills；重大資訊架構、視覺方向及產品互動改變由 Frank 與 Yeji 討論，不需逐項審批一般 UI 實作。

## 5. 協作與品質

Frank 與 Yeji 負責產品、重大架構及授權決策；Claude Code 為主要 Software Engineer，Codex 為獨立 Reviewer。一般實作、相容依賴、測試、除錯、重構及文件同步依批次自主執行。模型選擇依共用 Workflow（Sonnet 預設、Opus 複雜任務）。Claude 與 Codex 優先讀取本機 Repository、diff、測試證據並直接交接；若無協調器則簡短手動交接。Yeji 不假裝能直接讀取或操作筆電。

品質投資、A/B/C 風險分級、可信依賴管理、有限重試、針對性複審及證據重用全部引用 Workflow V2.0，不另設重複審批。正式規格中的硬性安全及功能條件仍有效，治理修訂依已核准 GOV 批次落實。接受剩餘風險不等於測試 PASS。

## 6. 專案安全及操作邊界

- 舊專案曾有 API 憑證進入版本歷史；保留撤銷／輪替及清理證據，刪除遠端不等於撤銷憑證。不得重新推送舊 Git 歷史或輸出完整秘密。
- 使用環境變數、受保護的 Secrets、本機 `.env`、安全 `.env.example`、Git/build context 排除及 Gitleaks 或等效檢查；正常建置路徑須能排除未核准私人 SQL。
- 測試使用合成資料；真實收藏資料、照片、價格、位置、私人備份另行授權，不進公開交付集合。
- 保留舊 ZIP、歷史 A11 偏差及原始證據；不得操作不明 Docker 資源（歷史盤點 36 個不明 volumes），不得執行廣域 prune 或未授權叢集重置。只清理確認屬於本次測試的隔離資源。
- 不覆蓋使用者未提交變更；破壞性資料操作、重大架構／產品變更、外部付費服務、對外部署及 Git 寫入依明確授權。Batch 1 現有禁止 commit、push、merge、tag、stash、reset 的限制不因本文件自動解除。
- 對外部署前另行設計身份驗證、授權、TLS、備份與網路暴露；不直接公開目前本機開發環境。
- 可信且符合相容性、授權及安全要求的正常依賴不需逐項人工放行；安全認證非絕對保證，重大可利用漏洞、惡意程式、供應鏈污染、憑證洩漏及資料風險仍須阻擋。

## 7. 開發階段與交付

保留原 Phase 0 盤點與安全清理、Phase 1 需求設計、Phase 2 核心重構、Phase 3 UI/UX、Phase 4 自動化與部署、Phase 5 穩定性與資料安全、Phase 6 文件及發布的方向；實際里程碑及驗收以正式進度與核准批次為準。不得把已完成的早期階段重新當成啟動任務。

Phase 2 批次依既有計畫推進：Batch 1 M2.01–04（治理收尾及驗收待確認）、Batch 2 M2.05–07、Batch 3 M2.08、Batch 4 M2.09。M2.00 為已核准 preflight。Migration lock timeout 在 migration 003 前處理；keep_wishlist 在 M2.05 處理。此為已知進度摘要，不補造遺失的 Phase 2 Development Plan。

維護 README、正式規格、決策、進度及可重現測試證據；一般報告簡潔引用原始輸出，不重複貼長篇內容。回覆預設繁體中文，程式碼、命名及 commit message 依 Repository 慣例。履歷僅使用已完成可驗證成果，優先呈現 Cloud/Infrastructure、Validation/Automation、Systems Software、Network Software 的真實工程能力，不虛構部署、規模或效能。

## 8. 採用與限制

本文件更新的是 ChatGPT 專案專屬指令，不是 Repository 修改、Git 授權、產品規格修訂或 Batch 1 驗收。共用流程與經驗紀錄各自維護；本機 AGENTS.md、CLAUDE.md 及自動交接工具由後續核准工程工作落實。舊文件可離線封存，不作為並行有效指令。
