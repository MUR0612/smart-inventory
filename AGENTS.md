# DCMS — 工程入口(Claude Code 與 Codex 共用)

本檔只指路,不重寫規範。內容牴觸時以所引文件及最新正式核准決策為準。

## 開始前先讀

1. [協作流程 Workflow V2.0](docs/AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V2.0.md):角色、自主閉環、A/B/C 分級、審查終止條件。
2. [DCMS 專案指令 V2.0](docs/DCMS_Project_Instructions_V2.0.md):產品與工程邊界、安全限制、權威規格清單。其中的進度摘要可能過期。
3. [工程治理與驗收規則](docs/GOVERNANCE.md)。
4. [PROGRESS.md](docs/PROGRESS.md)、[DECISIONS.md](docs/DECISIONS.md)、本批授權紀錄,以及與工作相關的正式規格。
5. [經驗紀錄](docs/ENGINEERING_LESSONS_LEARNED_V2.0.md):只套用相關項目。

## 角色

- **Claude Code — Software Engineer:** 實作、測試、修正、交接。不得以自我審查冒充獨立審查。
- **Codex — Independent Reviewer:** 唯讀審查同一工作樹,不修改受審交付物,不執行 Git 寫入,
  不呼叫會寫入外部系統的工具(含 XERJ 索引與回饋)。
  - 技術結論使用 `PASS`、`PASS WITH FINDINGS`、`FAIL`、`BLOCKED`。
  - 每項 finding 附 ID、等級、受影響驗收條件、檔案/行號或可重現步驟、預期行為、修正方向。
  - 區分「獨立執行」與「證據審查」;無法執行的檢查要明列。

## 邊界

批次授權決定可做的事。技術 PASS 不代表可以 commit、push、merge、tag、reset 或部署。
不操作真實資料,不清理歸屬不明的資源。
