**PASS — DCMS-B2-IR-01 定向複審**

五項 findings 均已關閉。本次修補與相關回歸範圍內，未發現新缺陷。

- **B2-IR-01 已關閉。** Merge 與 customize 的確認碼綁定操作、項目 ID、適用版本與正規化後的選值。提交在鎖內重驗，舊確認碼搭配更新後的版本會收到 `409 CONFIRMATION_MISMATCH`。無密鑰設計提供內容一致性檢查，人工確認由 `confirm: true` 表達。`confirmed_duplicate_ids` 仍在鎖內另行驗證。 [mutations.py](/D:/smart-inventory/backend/app/services/mutations.py:43) · [test_mutations.py](/D:/smart-inventory/tests/backend/integration/test_mutations.py:377)
- **B2-IR-02 已關閉。** 51 個標籤的預設聯集會標示超限，並回傳空確認碼。選為 50 個後重新預覽即可提交。 [test_mutations.py](/D:/smart-inventory/tests/backend/integration/test_mutations.py:429)
- **B2-IR-03 已關閉。** Customize 預覽會拒絕不存在的市場國家及標籤。Merge 預覽也會拒絕不存在的指定標籤。 [test_mutations.py](/D:/smart-inventory/tests/backend/integration/test_mutations.py:443)
- **B2-IR-04 已關閉。** 合約已說明搜尋會壓縮內部空白，測試涵蓋空格與 tab。 [BATCH2_CONTRACT.md](/D:/smart-inventory/docs/contracts/BATCH2_CONTRACT.md:65) · [test_query.py](/D:/smart-inventory/tests/backend/integration/test_query.py:29)
- **B2-IR-05 已關閉。** OpenAPI 的 customize `201` 回應包含 `CustomizeResult` 與 `Location`，並保留既有目標的 `200`。 [openapi.json](/D:/smart-inventory/tests/backend/openapi.json:4494)

**獨立執行。** 重算目前工作樹指紋，確認與 `verify-28aaa0f2` 的驗證清單只差 `docs/PROGRESS.md` 與 `docs/contracts/BATCH2_TRACEABILITY.md`。另在記憶體中檢查確認碼的欄位綁定、搜尋空白正規化及 OpenAPI `201` 定義，並重算案例數為 **171 PASS／17 PARTIAL／150 NOT RUN**。

**證據審查。** 原始 JUnit 顯示 **443 + 222 個 pytest 全數通過**，包括四個新增 mutation 回歸案例、反向併發及混合負載。依唯讀限制，未重跑 Docker／MySQL 測試、實際鎖競爭或 `verify_batch.py`。本判定是技術複審結果，Frank 的驗收另行記錄。