**FAIL — DCMS-B2-IR-01**

AC2 未通過。Merge 與 customize 都會在鎖內檢查版本，但提交端無法確認操作者曾預覽並確認這組版本與選值。

### Findings

1. **B2-IR-01 · P1 / Class A · AC2、AC5｜提交未綁定預覽。** Merge 只要求 `confirm: true`、雙方目前版本與選值。既有目標的 customize 同樣只檢查版本與提交欄位。併發測試直接呼叫兩個提交端點，預期其中一次成功，過程未呼叫預覽。依 API 規格，提交應對應到已預覽的版本與已確認的數量、欄位。請讓提交端驗證這項對應，保留鎖內重驗，並補測略過預覽、變更已確認選值，以及更新版本後未重新預覽的情況。 [API_SPEC.md:22](/D:/smart-inventory/docs/API_SPEC.md:22) · [API_SPEC.md:56](/D:/smart-inventory/docs/API_SPEC.md:56) · [models.py:194](/D:/smart-inventory/backend/app/api/v1/models.py:194) · [models.py:237](/D:/smart-inventory/backend/app/api/v1/models.py:237) · [test_concurrency.py:332](/D:/smart-inventory/tests/backend/integration/test_concurrency.py:332)

2. **B2-IR-02 · P2 / Class B · AC2、AC5｜Merge 預覽可能提出無法提交的標籤聯集。** 由程式可推得，兩筆合法資料分別有 26 與 25 個互不重複的標籤時，預覽會提出 51 個，但提交的 `TagIds` 上限為 50，原樣確認會收到 422。預期預設聯集可提交，或預覽明確指出上限並要求使用者調整。請統一預覽與提交的規則，加入 50／51 個標籤的邊界測試，並更新目前標為 PASS 的 `TC-MUT-011` 證據。 [BATCH2_CONTRACT.md:37](/D:/smart-inventory/docs/contracts/BATCH2_CONTRACT.md:37) · [mutations.py:68](/D:/smart-inventory/backend/app/services/mutations.py:68) · [schemas.py:91](/D:/smart-inventory/backend/app/api/v1/schemas.py:91) · [schemas.py:263](/D:/smart-inventory/backend/app/api/v1/schemas.py:263) · [TEST_EVIDENCE.md:165](/D:/smart-inventory/docs/TEST_EVIDENCE.md:165)

3. **B2-IR-03 · P2 / Class B · AC2｜新客製目標的預覽漏驗市場國家與標籤。** 由程式可推得，若品牌和製造商有效，但 `market_country_id` 或 `tag_ids` 指向不存在的資料，預覽仍會回傳轉移後數量，提交則會回 `REFERENCE_NOT_FOUND`。預期預覽能指出當下已無效的參照。請在唯讀快照中檢查所有新目標參照，並保留提交時的鎖內檢查。 [mutations.py:107](/D:/smart-inventory/backend/app/services/mutations.py:107) · [mutations.py:159](/D:/smart-inventory/backend/app/services/mutations.py:159) · [test_mutations.py:252](/D:/smart-inventory/tests/backend/integration/test_mutations.py:252)

4. **B2-IR-04 · P3 / Class B · AC3、AC5｜搜尋文字的正規化與合約描述有落差。** 合約描述 `q` 去除首尾空白後做子字串搜尋，實際也會壓縮內部空白。我獨立執行 `clean_line`，確認 `Alfa  Romeo` 會變成 `Alfa Romeo`。請明訂內部空白正規化，或讓查詢保留內部空白，並補一個對應案例。 [BATCH2_CONTRACT.md:59](/D:/smart-inventory/docs/contracts/BATCH2_CONTRACT.md:59) · [schemas.py:82](/D:/smart-inventory/backend/app/api/v1/schemas.py:82) · [text.py:25](/D:/smart-inventory/backend/app/services/text.py:25)

5. **B2-IR-05 · P3 / Class B · AC5｜OpenAPI 缺少 customize 的 201 回應。** 新目標路徑實際回 `201`、`Location` 與 `CustomizeResult`，合約和整合測試都有記錄。我解析 OpenAPI 快照，確認其成功回應只列 `200`。請在路由補上 `201`、回應 schema 與 `Location`，再更新快照。 [models.py:228](/D:/smart-inventory/backend/app/api/v1/models.py:228) · [openapi.json:4392](/D:/smart-inventory/tests/backend/openapi.json:4392) · [test_mutations.py:208](/D:/smart-inventory/tests/backend/integration/test_mutations.py:208)

### 驗證範圍

- **獨立執行。** 確認分支與 `daf898b` 基線，納入未追蹤檔案，並將 `CLAUDE.md` 模型路由變更排除於批次判定。重算 232 個檔案的指紋，得到 `34c3623ea5a1c9e1d3e11f44d86eec193b8953bc62c24cc0adbbb0af81cf7ceb`。與已驗證清單的差異只有 `docs/PROGRESS.md` 和 `docs/contracts/BATCH2_TRACEABILITY.md`。另執行 1,600 個純狀態轉換邊界檢查、解析 25 個變更的 Python 檔案、執行依賴釘選檢查，並逐項核對案例計數。**171 PASS／17 PARTIAL／150 NOT RUN** 與原始映射一致。文件仍標示等待 Frank 驗收。
- **證據審查。** `verify-2c2967bd` 與 `352297c9` 記錄 661 個 pytest 全數通過。程式審查確認 CP-3 的鎖取得順序與鎖內版本重驗。原始結果涵蓋反向合併、反向轉移、交易回滾、查詢分頁，以及遷移在超過請求鎖等待上限後仍成功。依賴安裝及稽核證據支持 AC4。`1cf63ce0` 的 10,000 筆查詢 p95 為 26–136 ms，屬探索性量測。`422 VALIDATION_ERROR` 的選擇與 Batch 2 合約一致。
- **未獨立執行。** Docker／MySQL 整合測試、實際鎖競爭與遷移、完整 `verify_batch.py`、依賴安裝與外部稽核、10,000 筆量測及正式 TC-PERF。Traceability 已列出的覆蓋缺口仍維持原狀。全程唯讀。
