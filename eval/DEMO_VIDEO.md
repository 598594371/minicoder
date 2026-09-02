# MiniCoder — 两分钟演示视频脚本（中文 · 双盲）

录制/剪辑时对照本文。**不要**出现姓名、学校、可识别路径、人脸、`.env` 或 API Key。

**视频语言：全程中文**（旁白 + 字幕；架构图节点也用中文导出）。

---

## Mermaid 框架图（导出 PNG 用于视频）

> 粘贴到 [mermaid.live](https://mermaid.live) → 导出 PNG。主题简洁，不要校徽/logo。

### 1）系统架构（开场 0:00–0:15）

```mermaid
flowchart TB
  Task["用户任务"]
  Agent["MiniCoder Agent 循环"]
  Model["大模型 API<br/>仅对话与工具调用"]
  Tools["本地工具集"]
  WS["代码仓库工作区"]

  Task --> Agent
  Agent <--> Model
  Agent --> Tools
  Tools --> WS
  WS --> Tools
  Tools --> Agent

  subgraph Local["本机执行"]
    Tools
    WS
  end

  subgraph Remote["远端仅模型接口"]
    Model
  end
```

### 2）Agent 单步循环（fix 片段可插入）

```mermaid
flowchart LR
  A["构建上下文"] --> B["调用模型"]
  B --> C{"有工具调用？"}
  C -->|是| D["本地执行工具"]
  D --> E["写回观察结果"]
  E --> A
  C -->|否| F{"终止 / 恢复 / 校验？"}
  F -->|继续| A
  F -->|完成| G["输出最终答案"]
```

### 3）评测协议（1:25–1:45）

```mermaid
flowchart TD
  Dev["开发集 Dev<br/>迭代改进 Agent"] --> Freeze["冻结 Agent<br/>记录 commit"]
  Freeze --> HO["Held-out Pass@1<br/>每题只跑 1 次"]
  HO --> Seal["封存成绩<br/>+ 成本表"]

  Dev -.->|"不作最终结论"| Note["仅供开发调试"]
```

### 4）自研模块（收尾 1:45–2:00）

```mermaid
mindmap
  root((MiniCoder<br/>自研核心))
    上下文
      对话历史
      截断策略
    工具
      定义与注册
      本地执行
    解析
      工具调用
      结束原因
    终止
      步数上限
      正常结束
    错误处理
      模型错误
      工具失败
      截断恢复
```

---

## 完整演示命令行（PowerShell，按顺序整段复制）

> 路径已写死为本机项目根目录。若你挪过仓库，只改 `$Root` 这一行。  
> 录视频前：确认项目根目录有 `.env`（含 `DEEPSEEK_API_KEY`），且不要把 `.env` 录进画面。

### 0）一次性准备（开录前可先跑；不必全程入镜）

```powershell
$Root = "d:\university\保研\预推免\南京大学\agent\minicoder"
$Demo = "D:\demo\cache_bug"

Set-Location $Root
$env:PYTHONPATH = "$Root\src"

# 中性演示目录（避免 Users\真实名 入镜）
New-Item -ItemType Directory -Force -Path "D:\demo" | Out-Null
if (Test-Path $Demo) { Remove-Item -Recurse -Force $Demo }
Copy-Item -Recurse "$Root\eval\cache_expiry_repo" $Demo

# 确认 API / 入口可用（屏幕可切走）
if (-not (Test-Path "$Root\.env")) { Write-Error "缺少 $Root\.env" }
py -3.9 -m minicoder.cli --help
```

### 1）片段 B — 现场 Agent（视频核心，成片加速 2–4×）

```powershell
$Root = "d:\university\保研\预推免\南京大学\agent\minicoder"
$Demo = "D:\demo\cache_bug"

Set-Location $Root
$env:PYTHONPATH = "$Root\src"

py -3.9 -m minicoder.cli fix $Demo "缓存条目在 TTL 到期后行为不正确，尤其在到期边界和从磁盘重载后。请修复：仅当 now < created_at + ttl 时条目有效，now >= created_at + ttl 时视为过期；get() 对过期条目返回 None；重载不得复活过期值；purge_expired() 使用相同规则。保持公开 API，补充回归测试并运行 pytest。" --model deepseek-v4-flash --max-steps 25
```

Agent 跑完后立刻验证（可入镜）：

```powershell
Set-Location "D:\demo\cache_bug"
py -3.9 -m pytest -q
```

### 2）片段 C — 展示封存成绩（不要重跑 held-out suite）

```powershell
$Root = "d:\university\保研\预推免\南京大学\agent\minicoder"
Set-Location $Root
$env:PYTHONPATH = "$Root\src"

py -3.9 -m minicoder.cli report "$Root\results\heldout\controlled-v1\v5"
```

打开报告文档（只滚到 Pass@1 5/5 + cost，不要停在 variance）：

```powershell
$Root = "d:\university\保研\预推免\南京大学\agent\minicoder"
notepad "$Root\eval\FINAL_REPORT.md"
# 或用 Cursor / VS Code：
# code "$Root\eval\FINAL_REPORT.md"
```

### 3）备用：更短的官方 demo（故事较弱，失败时可换）

```powershell
$Root = "d:\university\保研\预推免\南京大学\agent\minicoder"
Set-Location $Root
$env:PYTHONPATH = "$Root\src"

# 会改 eval\demo_repo；录前建议备份
Copy-Item -Recurse "$Root\eval\demo_repo" "D:\demo\demo_repo_backup" -Force

py -3.9 -m minicoder.cli fix --demo --model deepseek-v4-flash --max-steps 20
```

### 4）一键顺序执行（录前彩排用；正式剪辑仍建议分段录）

把下面整段贴进 PowerShell 可按顺序跑完 B+C（不含打开 notepad）：

```powershell
$Root = "d:\university\保研\预推免\南京大学\agent\minicoder"
$Demo = "D:\demo\cache_bug"
$Task = "缓存条目在 TTL 到期后行为不正确，尤其在到期边界和从磁盘重载后。请修复：仅当 now < created_at + ttl 时条目有效，now >= created_at + ttl 时视为过期；get() 对过期条目返回 None；重载不得复活过期值；purge_expired() 使用相同规则。保持公开 API，补充回归测试并运行 pytest。"

Set-Location $Root
$env:PYTHONPATH = "$Root\src"

New-Item -ItemType Directory -Force -Path "D:\demo" | Out-Null
if (Test-Path $Demo) { Remove-Item -Recurse -Force $Demo }
Copy-Item -Recurse "$Root\eval\cache_expiry_repo" $Demo

Write-Host "===== B: Agent fix =====" -ForegroundColor Cyan
py -3.9 -m minicoder.cli fix $Demo $Task --model deepseek-v4-flash --max-steps 25
if ($LASTEXITCODE -ne 0) { Write-Warning "Agent 未 completed；可重录或换 --demo" }

Write-Host "===== B: pytest =====" -ForegroundColor Cyan
Set-Location $Demo
py -3.9 -m pytest -q

Write-Host "===== C: report =====" -ForegroundColor Cyan
Set-Location $Root
$env:PYTHONPATH = "$Root\src"
py -3.9 -m minicoder.cli report "$Root\results\heldout\controlled-v1\v5"

Write-Host "完成。请打开 eval\FINAL_REPORT.md 展示 5/5 与 cost。" -ForegroundColor Green
```

### 不要在视频里跑的命令

```powershell
# 禁止：会很慢、很贵，且 held-out 已封存
# py -3.9 scripts\run_suite.py eval\suites\controlled_v1.json --split heldout --model deepseek-v4-flash --max-steps 40
```

---

## 镜头表 + 中文字幕（总长 ≤ 120 秒）

| 时间 | 画面 | 字幕 | 备注 |
|------|------|------|------|
| 0:00–0:03 | 片头：MiniCoder | （可无） | 不写姓名/学校 |
| 0:03–0:15 | 架构图 #1 | 见下方旁白 ① | 定格 12 秒 |
| 0:15–0:22 | 终端：输入 fix 命令 | 见旁白 ② | 字体放大 |
| 0:22–0:38 | 日志：读文件 / 打补丁（加速） | 见旁白 ③ | 保留工具名 |
| 0:38–0:48 | 日志：run_command + pytest 通过 | 见旁白 ④ | 保留绿色输出 |
| 0:48–0:55 | finished + 成本行 | 见旁白 ⑤ | |
| 0:55–1:05 | report 命令输出 | 见旁白 ⑥ | |
| 1:05–1:20 | FINAL_REPORT 5/5 + cost | 见旁白 ⑦ | 不展示 variance |
| 1:20–1:25 | cost 合计行高亮 | 见旁白 ⑧ | |
| 1:25–1:45 | 协议图 #3 | 见旁白 ⑨ | |
| 1:45–1:58 | 模块图 #4 | 见旁白 ⑩ | |
| 1:58–2:00 | 片尾：MiniCoder | 演示结束 | 卡 2:00 |

---

## 中文旁白稿（与画面对齐，建议配音 + 字幕一致）

**① 0:03–0:15（架构）**  
「这是 MiniCoder，一个从零实现的编程 Agent。大模型只负责推理和选择工具；读写文件、执行命令都在本机完成。项目没有使用 LangChain 等 Agent 框架，也没有依赖服务端的代码解释器。」

**② 0:15–0:22（下达任务）**  
「下面向一个本地仓库下达修复任务：缓存过期边界存在 bug，需要改代码并通过测试。」

**③ 0:22–0:38（读改）**  
「Agent 自主列出并阅读相关文件，再通过补丁修改实现。」

**④ 0:38–0:48（验证）**  
「修改完成后，它在本地运行 pytest，确认测试通过。」

**⑤ 0:48–0:55（结束）**  
「一次完整的工具循环结束：探索、修改、验证，全部在本地完成。」

**⑥ 0:55–1:05（评测入口）**  
「除了单次演示，我还设计了受控评测：开发集用来迭代 Agent，Held-out 在 Agent 冻结后只评一次。」

**⑦ 1:05–1:20（成绩）**  
「在 DeepSeek V4 Flash 上，Held-out 密封 Pass@1 为五题全过，覆盖 bug、功能、重构、构造和健壮性五类任务。」

**⑧ 1:20–1:25（成本）**  
「同时报告每题的步数、耗时和 token 消耗，便于复现与对比。」

**⑨ 1:25–1:45（协议）**  
「开发与终评严格分离：先冻结 Agent 再跑 Held-out，避免对着终评任务反复调参。」

**⑩ 1:45–1:58（自研）**  
「对话上下文、工具定义与本地执行、模型输出解析、循环终止和错误处理，都是项目内自研实现。」

**片尾 1:58–2:00**  
「以上为 MiniCoder 演示，谢谢观看。」

---

## 剪映 / CapCut 字幕轨（直接粘贴）

```
00:03-00:15  这是 MiniCoder，一个从零实现的编程 Agent。大模型只负责推理和选择工具；读写文件、执行命令都在本机完成。没有使用 Agent 框架，也没有依赖服务端代码解释器。
00:15-00:22  向本地仓库下达修复任务：缓存过期边界存在 bug，需要改代码并通过测试。
00:22-00:38  Agent 自主阅读相关文件，并通过补丁修改实现。
00:38-00:48  修改完成后在本地运行 pytest，确认测试通过。
00:48-00:55  一次完整的工具循环结束：探索、修改、验证，全部在本地完成。
00:55-01:05  设计了受控评测：开发集迭代 Agent，Held-out 在 Agent 冻结后只评一次。
01:05-01:20  Held-out 密封 Pass@1 为五题全过，覆盖 bug、功能、重构、构造和健壮性。
01:20-01:25  同时报告每题的步数、耗时和 token 消耗。
01:25-01:45  开发与终评严格分离：先冻结 Agent 再跑 Held-out，避免对着终评任务调参。
01:45-01:58  上下文、工具、解析、终止与错误处理，均为项目内自研实现。
01:58-02:00  以上为 MiniCoder 演示，谢谢观看。
```

---

## 录制方式建议

1. **旁白**：单独录中文配音，再叠到画面上（比边录边说更干净）。  
2. **字幕**：与旁白稿一致，全中文。  
3. **终端**：命令可以保留英文（工具名 `apply_patch` 等），旁白用中文解释即可。  
4. **任务文本**：上面 fix 命令已改为中文任务描述；若模型表现不稳，可换回英文任务，旁白仍用中文。  
5. **双盲**：路径用 `D:\demo\...`；片头片尾只写 MiniCoder。

---

## 提交前检查

- [ ] 总时长 ≤ 2:00  
- [ ] 旁白与字幕均为中文  
- [ ] 无姓名 / 学校 / 可识别路径 / 人脸  
- [ ] 无 `.env`、API Key  
- [ ] fix 段可加速，工具名仍可读  
- [ ] 视频内不重跑 held-out suite  
- [ ] 只展示 Pass@1 5/5 + cost（不提 variance，与面试口径一致）
