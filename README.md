# Your Team / 你的虚拟 QA 团队

[English](#english) | [中文](#chinese)

---

<h2 id="english">English</h2>

**A Claude Code Skill that simulates a full QA team to audit your project end-to-end, then auto-iterates until it’s production-ready.**

### What It Does

When your project MVP is built and you think it’s ready to ship, this skill assembles a **6-role virtual QA team** — Tester, PM, Project Manager, Frontend Dev, Backend Dev, Architect — and runs a 6-phase audit-fix-verify loop:

```
Phase 1: Full walkthrough + 5-scenario professional testing
Phase 2: PM triages issues → standardized fix tasks
Phase 3: Project Manager reviews, prioritizes, and assigns
Phase 4: 3 dev agents fix bugs in parallel (frontend / backend / architect)
Phase 5: Regression testing with incremental strategy
Phase 6: Go/no-go decision based on quantified metrics
       ↓ not done? loop back to Phase 3
```

### The 6-Role Team

| Role | Responsibility | Output |
|------|---------------|--------|
| **Tester** | User simulation + 5-scenario testing + regression | Issue list + test cases |
| **PM** | Issue triage (L0–L4) + standardized task decomposition | Task table |
| **Project Manager** | Priority arbitration + solution review + iteration gate | Decision record |
| **Frontend Dev** | UI bugs, interaction issues, field alignment | Code fixes |
| **Backend Dev** | Logic bugs, API fixes, validation gaps | Code fixes |
| **Architect** | Performance bottlenecks, index tuning, HA design | Code fixes + stress reports |

Strict role boundaries — an architect doesn’t fix UI bugs; a tester doesn’t touch code.

### Acceptance Criteria

The loop terminates only when **all** of these are met:

- 2 consecutive rounds with no new L0/L1 issues
- L2 fix rate ≥ 95%
- P99 latency < 200ms under peak load
- Error rate < 0.01%
- 30-min durability test — no crashes, no memory leaks

### Project Size Tiers

| Size | Roles | Max Concurrency | Round Limit |
|------|-------|-----------------|-------------|
| Small (<10 pages, <20 APIs) | 5 roles (no Architect) | 10 / 100 req | 30 min |
| Medium (10–30 pages, 20–50 APIs) | All 6 roles | 50 / 500 req | 2 h |
| Large (>30 pages, >50 APIs) | All + parallel modules | 200 / 2000 req | 6 h |

### File Structure

```
your-team/
├── SKILL.md                          # Entry point (triggered by Claude Code)
├── README.md                         # This file
├── references/                       # Loaded on demand by each role agent
│   ├── tester-guide.md
│   ├── pm-triage-guide.md
│   ├── project-manager-guide.md
│   ├── frontend-dev-guide.md
│   ├── backend-dev-guide.md
│   └── architect-guide.md
└── scripts/                          # Deterministic tools (zero token cost)
    ├── stress_test.py                # Gradient stress testing with ramp-up
    ├── api_coverage_check.py         # Frontend ↔ Backend API coverage comparison
    └── monitor_collector.py          # CPU / memory / system metrics during load
```

### How to Install

```bash
# Copy to your Claude Code skills directory
git clone https://github.com/myyyyyyz/your-team.git ~/.codebuddy/skills/your-team
```

### Trigger Phrases

Say any of these in Claude Code to activate:
- "全链路测试" / "验收项目" / "端到端验收"
- "full-chain audit" / "end-to-end acceptance test" / "QA team review"
- "压测+体验优化"

### Design Principles

- **Progressive disclosure**: SKILL.md is the entry (≤250 lines), `references/` are loaded on demand
- **File-based communication**: all agents pass data through `reports/`, never via chat context
- **Quantified gates**: every termination condition is a measurable number
- **Gotchas first**: a living table of known failure modes, updated whenever an agent makes a mistake

---

<h2 id="chinese">中文</h2>

**一个模拟完整 QA 团队的 Claude Code Skill，对项目进行端到端验收审计，并自动迭代至可交付状态。**

### 它能做什么

当你的项目 MVP 搭建完成、你认为可以交付时，这个 Skill 会组建一个 **6 角色虚拟 QA 团队** —— 测试、产品经理、项目负责人、前端开发、后端开发、架构师 —— 执行 6 阶段审计-修复-验证循环：

```
阶段 1: 全量走查 + 五场景专业测试
阶段 2: PM 分类定级 → 标准化修复任务
阶段 3: 项目负责人评审、裁决优先级、分发任务
阶段 4: 三路并行修复（前端 / 后端 / 架构师）
阶段 5: 回归验证（增量优先策略）
阶段 6: 量化指标判定终止还是继续迭代
       ↓ 不通过？回到阶段 3
```

### 6 角色团队

| 角色 | 职责 | 产出物 |
|------|------|--------|
| **测试** | 用户模拟 + 五场景测试 + 回归验证 | 问题清单 + 测试用例 |
| **产品经理** | 问题分级（L0–L4）+ 标准化需求拆解 | 需求任务表 |
| **项目负责人** | 优先级裁决 + 方案评审 + 迭代门禁 | 迭代决策记录 |
| **前端开发** | UI Bug、交互问题、字段对齐 | 代码修改 |
| **后端开发** | 逻辑 Bug、接口修复、参数校验 | 代码修改 |
| **架构师** | 性能瓶颈、索引调优、高可用设计 | 代码修改 + 压测报告 |

严格权责边界 —— 架构师不修 UI Bug，测试不替开发改代码。

### 终止条件

同时满足以下全部指标才判定验收通过：

- 连续 2 轮无新增 L0/L1 问题
- L2 修复率 ≥ 95%
- 峰值并发下 P99 延迟 < 200ms
- 错误率 < 0.01%
- 30 分钟耐久压测无宕机、无内存泄漏

### 成本分级

| 项目规模 | 角色启用 | 压测强度 | 单轮上限 |
|---------|---------|---------|---------|
| 小型（<10 页面, <20 API） | 5 角色（不含架构师） | 10 并发 / 100 请求 | 30 min |
| 中型（10–30 页面, 20–50 API） | 全 6 角色 | 50 并发 / 500 请求 | 2 h |
| 大型（>30 页面, >50 API） | 全角色 + 模块并行 | 200 并发 / 2000 请求 | 6 h |

### 文件结构

```
your-team/
├── SKILL.md                          # 入口（Claude Code 自动触发加载）
├── README.md                         # 本文件
├── references/                       # 按需加载的角色指南
│   ├── tester-guide.md               # 测试工程师操作指南
│   ├── pm-triage-guide.md            # 产品经理分类指南
│   ├── project-manager-guide.md      # 项目负责人决策指南
│   ├── frontend-dev-guide.md         # 前端开发修复指南
│   ├── backend-dev-guide.md          # 后端开发修复指南
│   └── architect-guide.md            # 架构师优化指南
└── scripts/                          # 确定性工具（零 token 成本）
    ├── stress_test.py                # 梯度压测（支持 ramp-up）
    ├── api_coverage_check.py         # 前后端 API 覆盖率对比
    └── monitor_collector.py          # 压测期间系统指标采集
```

### 安装方式

```bash
# 克隆到 Claude Code skills 目录
git clone https://github.com/myyyyyyz/your-team.git ~/.codebuddy/skills/your-team
```

### 触发短语

在 Claude Code 中使用以下短语即可激活：
- "全链路测试" / "验收项目" / "端到端验收"
- "全流程审查" / "多角色审查"
- "压测+体验优化"

### 设计原则

- **渐进式加载**：SKILL.md 是入口（≤250 行），`references/` 按需读入
- **文件通信**：所有 Agent 通过 `reports/` 目录传递信息，不依赖对话上下文
- **量化门禁**：每个终止条件都是可度量的数字
- **Gotchas 优先**：维护一份已知失败模式表，Agent 每次犯错后更新
