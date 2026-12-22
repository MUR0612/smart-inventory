@AGENTS.md

# Claude Code 專屬:Codex 獨立審查

依據:TOOLCHAIN-02(Frank,2026-12-22)。

**時機:** 工程批次的必要自動化驗證通過後,主動呼叫一次,不等使用者轉貼。純文件整合、提問與狀態回報不觸發。

**呼叫:** Agent 工具,`subagent_type: "codex:codex-rescue"`。`/codex:review` 與 `/codex:adversarial-review`
只能由使用者輸入,不要改用腳本繞過。該 agent 預設可寫入,所以每次提示都要寫明:

```text
--wait --fresh
READ-ONLY review: do NOT add --write. Run the task with --cwd "D:/smart-inventory".
Do not modify files, run Git write commands, or use tools that write to external systems (including XERJ).
```

其後附上交接內容:批次 ID、目標、基準與工作樹指紋、授權與排除範圍、驗收條件、證據路徑、已知限制
([Workflow V3.0 §9](docs/AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V3.0.md#9-精簡交接及版本採用))。不要放入秘密或真實資料。審查前後比對工作樹,確認沒有被寫入。

**修正與複審:**

- 一般實質缺陷在授權範圍內自行修正,重跑受影響的回歸測試,更新指紋。
- 針對性複審用原 Codex thread:提示開頭改為 `--wait --resume`,並要求 `--resume-last`、維持唯讀,
  只審未關閉 findings、新 diff 與相關回歸。兩次之間不插入其他 Codex task。
- 原 thread 無法接續時,改用 `--fresh` 附上原 findings,並在報告中註明。
- 同一 finding 最多兩輪。無進展、超出授權或屬重大決策時停止並升級(Workflow V3.0 §6、§7)。
- 驗收條件符合即結束,不追加審查。

**不啟用:** Stop Review Gate 維持關閉;未經核准不新增 hook 或協調器。

# 模型路由(Model Routing Policy)

依據:Frank 核准的自主模型路由與允許清單(2026-12-22)。2026-12-22 以本機 Claude Code 2.1.355、Codex CLI 0.167.1、codex 插件 1.0.6 實測。

**Claude 側**
- 預設 Sonnet。Opus 只用於真正複雜的架構、併發、資料遷移、安全與難以定位的問題。一般切換與委派不需逐項核准。
- 主 Session 不能自己換模型(只有使用者的 `/model` 或啟動參數 `--model`)。需要不同模型時,用 Agent 工具的 `model` 參數
  (`sonnet`、`opus`)委派子任務,或 `claude -p --model <alias>`。Agent 工具不設 `effort`,除非使用者明確要求。
- 允許清單:`sonnet`、`opus`。不自動使用 `fable`、`haiku` 或其他新模型;需要時先提出方案。

**Codex 側**(`codex:codex-rescue` 轉發至 `codex-companion task`,支援 `--model`、`--effort`;`--effort` 只接受
none、minimal、low、medium、high、xhigh,`max` 與 `ultra` 會被拒絕)
- 每次呼叫都明列 `--model gpt-6.2-sol` 與 `--effort`,不依賴全域預設(`~/.codex/config.toml` 已固定為 `gpt-6.2-sol`、`medium`,仍以明列為準)。
- 允許清單:`gpt-6.2-sol`。其他模型(含 astra、terra、luna 系列、`gpt-reserve`、`spark`)未核准,不得使用;要用先提出方案。
- Effort:預設 `medium`;複雜或高風險審查用 `high`;`xhigh` 僅在確有必要時使用,並在報告註明原因。
- 指定模型被拒絕或不可用時,回報並停止,或改用允許清單內的模型;不得靜默升級或改用未核准模型。
- 不得為了省 Token 降低必要的安全與驗證品質。

審查提示開頭因此為:`--wait --fresh --model gpt-6.2-sol --effort medium`(續審則 `--wait --resume ...`)。
