> 本文件整理自原项目；为保护隐私，部分历史日志、截图及模板未收录。历史断言未在本仓库重新全部验证。

# 产品架构与真实实现边界

> 2026-11-29更新：报告上限已改为5MB，报告OCR已移除固定5页上限（助手文档提取的PDF页数规则不同）；档案新增健康史与身高体重；计划支持自定义非诊疗打卡并显示周期结束日期；本机守护已有，Windows登录自启未完成。真实模型有历史验证，当前测试额度耗尽。本文件中的11/28走查保留原日期，不作为新版复测。

2026-11-28。实线为当前组件关系；虚线为待完整落地或验收的目标。不是四个独立Agent，也不是所有模块都由LangGraph编排。

## 产品架构

```mermaid
flowchart TB
  A[中文个人及家庭健康管理] --> B[AI健康助手\n文字与图片咨询、会话历史]
  A --> C[智能报告\n本地OCR、历史、多报告分析]
  A --> D[健康档案\n成员、来源、候选确认、CRUD]
  A --> E[健康管理\n问题、计划、打卡、回访、站内提醒]
  B --> D
  D --> C
  D --> E
  B -. 建议直接预填计划待补齐 .-> E
  E --> F[用户反馈与版本迭代]
  F -. 自适应AI回访待完善 .-> B
  G[贯穿各模块：身份、成员授权、同意、安全、来源、审计] --- A
```

## 系统及数据流

```mermaid
flowchart TB
  UI[Next.js / React / Tailwind 四工作区] --> API[Next业务API\nsession、member/grant/consent、校验]
  API --> PG[(Prisma / PostgreSQL\n档案、报告、会话、Care状态与审计)]
  API --> OCR[本机RapidOCR / PP-OCRv5\n图片/PDF、数值与单位]
  API --> ADAPTER[模型Provider适配\n受控上下文、失败/未知状态]
  ADAPTER --> MODEL[DeepSeek 文本/视觉\n仅授权测试数据有实测]
  OCR --> API
  PG --> W[独立Node care-worker\n到期扫描、权限重核、去重与退避]
  W --> PG
  PG --> INBOX[站内收件箱 / 下次打开可查看]
  API -. 当前仅mock桥接 .-> GRAPH[FastAPI / LangGraph隔离实验]
  GRAPH -. 目标 .-> SKILLS[Consultation / Report / Memory / Health-loop]
  SKILLS -. 待完整落地 .-> RAG[审核知识检索与引用验证]
  W -. 未接入 .-> PUSH[系统 / Web Push]
```

健康事实存于业务数据库；checkpoint/模型记忆不是事实源。计划启用采用事务与幂等；worker负责调度，LangGraph不长期等待。外部模型不是全本地运行；本地OCR不代表报告解读绝不外发。

## 关键对象与状态

| 对象 | 作用 / 边界 |
|---|---|
| Member / MemberGrant / Consent | 人与账号分离；每次操作核查范围与用途；真实家庭授权需进一步验收 |
| HealthRecord / Candidate / 来源消息 | 用户自报/提取候选；确认不等于医生核验 |
| HealthData及报告分析元数据 | 原件、解析版本、哈希、成员与缓存；上传日期不等于检查日期 |
| CareIssue / Plan / Task / Occurrence | 问题、版本草稿、行动模板、实际任务实例 |
| CareReminder / FollowUp / Event / WorkerHeartbeat | 到期、回访、变更审计、worker状态 |

当前计划主要状态：DRAFT → ACTIVE ↔ PAUSED；ACTIVE → COMPLETED / CANCELLED / SUPERSEDED。新版本确认前不替换旧版。任务完成、跳过和未打卡分开；周期结束不代表治愈。以上概览不替代数据库精确枚举及转换规则。

## 面试可解释的技术取舍

- 沿用OpenHealth认证、Next/React、Prisma/数据库基础，减少框架重建；原始许可证保留。
- 模型负责解释和语言处理；权限、数值可比性、计划确认及副作用交给确定性后端。
- 本机OCR减少原件外发需求；模型解释仅使用授权最小上下文，仍需明确外发告知。
- 独立worker保留页面关闭后的站内通知；本机守护已有；登录自启、系统推送和生产监控待验证。
- LangGraph与审核RAG是后续编排方向，当前不能作为已完成生产主链宣传。

实现核验入口：`app/src/app/api/assistant-model/route.ts`、`app/src/lib/ai/synthetic-graph.ts`、`agent/README.md`、`app/src/lib/reports/`、`app/src/lib/care/service.ts`、`app/worker/care-worker.cjs`、`app/prisma/schema.prisma`。
