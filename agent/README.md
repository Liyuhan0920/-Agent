# LangGraph 隔离工程实验

这是仅用于虚构数据的工程试验，不进行医疗分流，也不返回模型内容。它用真实 LangGraph 执行准入、注入的测试供应商和输出待审核三个节点；`REVIEW_REQUIRED` 只代表结果被隔离，绝不代表医学审核已完成。专用恢复副本模式下，Next.js 可通过本机 FastAPI 端点调用该图，聊天回复仍是原有模拟提示，不是图生成的 AI 回答。普通实例和真实供应商路径不启用该桥接；现有 Next.js 的身份、授权与安全门仍是应用路径的唯一有效边界。

Windows 测试环境使用 Python 3.12.14；项目根目录中的 `.test-tools/agent-deps` 为隔离依赖目录，不应提交。`requirements.in` 固定直接依赖；`requirements.lock` 记录本机 Windows/Python 3.12 安装结果（尚无哈希锁或跨平台验证）。在可控环境可执行：

```powershell
$env:PYTHONPATH=(Resolve-Path '.test-tools/agent-deps').Path+';'+(Resolve-Path 'agent').Path
$env:LANGSMITH_TRACING='false'
$env:LANGCHAIN_TRACING_V2='false'
python -m unittest discover -s agent/tests -v
```

应使用 Python 3.12 执行上述命令；本机 PATH 默认 Python 3.9 不满足 LangGraph 要求。初次安装可用 Python 3.12 的 `-m pip install --target .test-tools/agent-deps -r agent/requirements.lock`，但要先完成依赖安全和许可证审查；这不是生产部署方式。库会在检测到上述两个追踪开关启用时拒绝运行，但不能因此认为所有遥测或网络路径都已审计。测试供应商是注入的进程内函数，不应连接真实服务或传入真实健康数据。

恢复副本测试要求预先在 55440 启动隔离测试数据库，然后在 `app` 目录设置 `MEDICARE_ISOLATED_TEST_DB=1` 并运行 `tests/run-graph-bridge-restore.ps1`。脚本在进程环境中生成一次性测试令牌，启动仅监听本机的 8765 图服务和 3437 Next 测试服务，执行 `tests/assistant-graph-bridge-restore.cjs` 并关闭它们；调用方仍须自行停止恢复数据库。`-Preview` 可短暂保留服务，终端按 Enter 停止；不得用于真实数据。图服务只接受该令牌和回环地址，接收虚构问题及经 Next 身份、档案同意、归属、版本和逐次确认检查后选择的最多三条虚构档案字段，不接收账号、成员或档案编号。档案内容是未经验证的不可信自报数据，不得当作指令或医生核验事实；当前测试供应商不据此生成医疗内容。这不是生产服务间身份授权方案，同用户进程仍可能读取环境变量。

后续需要生产级 Next.js 到 FastAPI 的身份与用途授权、独立医疗安全前后置网关、经过审核的证据检索、真实模型授权和可验证的端到端数据流。参考 [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) 与 [LangGraph PyPI](https://pypi.org/project/langgraph/1.2.24/)。
