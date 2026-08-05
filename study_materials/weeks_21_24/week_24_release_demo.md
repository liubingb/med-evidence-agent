# 第 24 周：部署、演示与 v1.0 最终验收

## 读到这里先懂这几个词

- **deployment（部署）**：把已构建版本放入目标运行环境并接收流量，不等于只在本机启动过。
- **release（发布）**：带版本号、变更说明、兼容性和可回滚产物的一次正式交付。
- **功能冻结**：发布前停止增加新能力，只修复阻塞、安全、文档和可复现性问题。
- **`v1.0.0`**：按语义化版本表达首个承诺稳定公开合同的正式版本，不代表系统从此没有 bug。
- **最终验收**：用空环境、测试、eval、安全、演示和回滚证据共同证明版本可交付，不靠口头声明。

## 本周目标

冻结功能，从空环境完成：

- quickstart；
- smoke；
- eval；
- trace/redaction；
- 安全攻击集；
- MCP/配套工具合同测试；
- 容器和健康检查；
- 5 分钟演示；
- 两次技术走查；
- 许可证、版本、秘密和发布清单。

全部阻塞项关闭、Sprint 12 与主项目提炼评审完成后，才能创建 `v1.0.0` 标签和 Release。

## 一、功能冻结

第 24 周允许：

- 修复阻塞 bug；
- 补缺失测试和文档；
- 改善 quickstart 与错误提示；
- 收紧安全、权限和秘密边界；
- 修复构建、部署、健康和回滚；
- 更新最终版本清单。

不允许：

- 新 Agent 框架；
- 新数据源；
- 新向量数据库；
- 新 UI；
- 新 provider；
- 新工具目录；
- 为演示临时绕过 eval 或安全门禁。

任何新增能力都回到后续版本规划，不挤进 `v1.0`。

## 二、最终空环境

至少验证两条路径：

### 1. 源码复现

```text
clone pinned tag
  -> install declared Python/uv
  -> uv sync --locked
  -> offline quickstart
  -> smoke
  -> release-check
```

### 2. 构建产物/容器

```text
download/checkout release artifact
  -> verify hash
  -> install wheel or pull image by digest
  -> inject non-secret config
  -> run without API Key for smoke
  -> healthcheck
  -> graceful shutdown
```

使用临时目录、新 `.venv` 和隔离缓存；不能复用开发 checkout 中的 editable install。

## 三、Sprint 12 一条命令

最终应提供一个公开入口，例如：

```bash
make release-check
```

执行：

1. lockfile 与配置 schema 检查；
2. Ruff lint/format；
3. 单元、集成和 smoke；
4. golden/eval regression；
5. trace completeness 与敏感字段扫描；
6. 安全攻击集；
7. MCP 与配套工具 schema/协议测试；
8. wheel/sdist build 与 artifact install；
9. container build、health 和 shutdown；
10. release report。

命令应默认离线。真实 provider 验收作为显式、受预算保护的单独步骤，不能使普通贡献者无法验证。

## 四、部署定义

“可部署”至少包含：

- immutable code/artifact；
- deploy-specific config；
- secret 注入；
- non-root runtime；
- liveness/readiness；
- graceful shutdown；
- 有界并发、队列、timeout 和成本；
- 持久化/迁移策略；
- trace、metric 和 audit；
- rollback；
- runbook。

项目展示可以选择：

- 本地 Docker/Compose 可复现部署；
- 受控云环境部署；
- 录制完整部署演示。

如果公开云部署会产生持续成本或暴露攻击面，可以选择本地容器 + 录制演示，但必须明确“未公开托管”，不能伪装成线上服务。

## 五、健康检查

### Liveness

- 进程事件循环仍可响应；
- 不调用真实模型或外部资料；
- 超时短；
- 输出不含配置和内部地址。

### Readiness

- 配置加载成功；
- 必需 schema/本地存储可用；
- workflow/tool registry 初始化完成；
- shutdown 时立即 not ready；
- 不因非关键 trace exporter 暂时失败而反复重启。

### Startup

- 为冷启动、迁移和索引加载提供窗口；
- 成功后交给 liveness/readiness；
- 记录实际启动时间。

用 container 内可用的命令执行 probe，不能假设镜像里一定有 `curl`。

## 六、秘密检查

扫描范围：

- 当前文件；
- Git 历史；
- wheel/sdist；
- container layers/config；
- release assets；
- README、截图、演示录屏；
- logs、trace、eval report；
- `.env.example`。

处理：

- 若发现真实 secret，先吊销/轮换；
- 删除当前文件不等于历史中消失；
- 历史重写是破坏性操作，需要单独决策和协作；
- 运行记录只保留允许字段；
- 发布 artifact 不包含 `.env`、账本或私密 cache。

## 七、许可证与第三方内容

发布前检查：

- 根 LICENSE 存在且与 package metadata 一致；
- README 说明许可；
- dependencies 与容器基础镜像有来源；
- 外部医学资料逐项记录来源、许可和发布日期；
- 示例只使用公开、授权或模拟资料；
- 图片、Logo、截图和演示素材有权使用；
- 引用第三方代码遵守其许可证；
- 患者、公司和私密账号资料为 0。

没有许可证的代码不能仅因公开可见就被自由复用。

## 八、最终版本清单

`release-report` 至少记录：

```text
release version
git commit/tag
source archive and image digest
Python and uv version
dependency lock hash
container base image digest
config schema
API/CLI/public Python surface
model/provider config
prompt
corpus/index
workflow/state/checkpoint
tool schema
eval dataset/baseline
trace/redaction policy
MCP protocol/SDK
companion tool
license
```

“最终 SDK 版本”意味着发布时实际验证过的版本，不是讲义写作日的 latest。

## 九、v1.0 兼容性承诺

在标签前声明公开 API：

- FastAPI endpoint 和 schema；
- CLI 命令、参数和 exit codes；
- MCP tool 名称与 schema；
- 配套工具输入/报告 schema；
- checkpoint 或持久化格式；
- 配置变量；
- 公开 Python import surface。

如果这些仍可能任意变化，就不应为了展示效果强行使用 `1.0.0`。路线图中的 v1.0 是质量门槛，不是日历任务。

## 十、5 分钟演示

时间脚本：

| 时间 | 内容 |
| ---: | --- |
| 0:00-0:30 | 问题、目标用户和医疗安全边界 |
| 0:30-1:10 | 架构与数据流 |
| 1:10-2:10 | 公开证据成功路径与引用 |
| 2:10-2:50 | 证据不足或个体化请求拒答 |
| 2:50-3:30 | 工具 timeout/失败恢复或审批 |
| 3:30-4:10 | eval、trace、P95、成本和安全门禁 |
| 4:10-4:40 | MCP/配套工具与部署 |
| 4:40-5:00 | 限制、取舍和下一步 |

录制前：

- 使用固定、无敏感内容的输入；
- 清理终端历史和通知；
- 不展示 `.env`、token、内部路径或账号；
- 预生成的报告必须标明版本；
- 网络失败时有离线演示路径；
- 所有数字与 README 一致。

## 十一、两次技术走查

### 第一次：发现问题

- 45 分钟系统设计评审；
- 20 题随机抽 10 题；
- 5 分钟项目演示；
- 记录卡顿、夸大、无证据和时间问题。

### 第二次：验证修复

- 更换提问顺序；
- 深挖第一次薄弱项；
- 强制追问失败、成本、安全和 trade-off；
- 确认每个指标能找到报告；
- 确认 45 分钟按时收尾。

走查记录不应包含参与者或组织的私密信息；可以使用自行编写的问题。

## 十二、发布与回滚

发布候选：

```text
v1.0.0-rc1
  -> release-check
  -> clean install/deploy
  -> demo rehearsal
  -> blocker review
  -> v1.0.0
```

GitHub Release 基于 tag，release notes 至少包括：

- 主要能力；
- 安全和数据边界；
- quickstart；
- 兼容矩阵；
- 已知限制；
- migration/rollback；
- artifact hash；
- 完整验证报告。

发布后不移动同一版本 tag 或替换同名 artifact；任何修复使用新版本。

回滚演练：

- 上一个 artifact 可取；
- 配置和 schema 兼容；
- checkpoint/索引迁移可逆或有备份；
- secret 未与镜像绑定；
- DNS/route/port 切换有步骤；
- 回滚后 smoke/eval/safety 可再次运行。

## 十三、最终验收清单

### 项目

- [ ] README 首屏、quickstart、架构、eval、trace、失败、安全和限制齐全；
- [ ] 全新环境 10 分钟内离线运行；
- [ ] 真实 provider 路径受预算与数据边界保护；
- [ ] 主项目只保留一套正式业务实现；
- [ ] 唯一配套工具从 artifact 安装运行。

### 质量

- [ ] lint、format、unit、integration、smoke 全通过；
- [ ] eval 未出现未批准退化；
- [ ] 硬安全失败为 0；
- [ ] trace coverage 和 redaction 通过；
- [ ] 性能/成本指标有版本和环境。

### 部署

- [ ] image/artifact 不含 secret；
- [ ] non-root、health、shutdown 通过；
- [ ] 配置、预算、并发和 timeout 生效；
- [ ] rollback 演练完成；
- [ ] runbook 可执行。

### 项目说明

- [ ] 20 题 Q&A 有证据；
- [ ] 系统设计讲稿完成；
- [ ] 3 个真实失败事件复盘；
- [ ] 项目能力摘要不夸大；
- [ ] 5 分钟演示完成；
- [ ] 两次技术走查完成并复盘。

### 发布

- [ ] LICENSE 和第三方资料许可检查完成；
- [ ] 所有关键文档与 SDK 版本冻结；
- [ ] release report、notes 和 hashes 齐全；
- [ ] Sprint 12 与第 24 周提炼评审完成；
- [ ] 阻塞项为 0；
- [ ] 创建不可变的 `v1.0.0` tag/release。

## 十四、常见坑

- 收口周仍加功能；
- quickstart 只能在作者机器运行；
- probe 调用真实模型并消耗 Token；
- 演示屏幕显示 `.env` 或账号通知；
- 只扫描工作树，不检查 artifact 和历史；
- 代码许可证和医学资料许可混为一谈；
- 用 `latest` 镜像而不记录 digest；
- 为展示效果按日历强行打 1.0；
- release 后移动 tag 或替换 artifact；
- 技术走查只背答案，不接受追问；
- 部署成功却没有回滚演练。

## 十五、自测题

1. 第 24 周为什么必须冻结功能？
2. 源码复现和 artifact/container 复现分别证明什么？
3. liveness、readiness、startup 如何避免真实模型调用？
4. 哪些位置可能泄露 secret？
5. v1.0 前必须声明哪些公开 API？
6. 5 分钟演示如何同时展示成功、失败、指标与限制？

## 官方资料

- [uv：Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)
- [uv：Building and publishing](https://docs.astral.sh/uv/guides/package/)
- [Docker：Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker：Build secrets](https://docs.docker.com/build/building/secrets/)
- [Dockerfile：HEALTHCHECK](https://docs.docker.com/reference/dockerfile/)
- [GitHub：About releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
- [GitHub：Licensing a repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)
- [Semantic Versioning 2.0.0](https://semver.org/)
- [12-factor：Disposability](https://12factor.net/disposability)
