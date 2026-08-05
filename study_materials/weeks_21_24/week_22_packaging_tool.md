# 第 22 周：Python 配套工具打包、版本与兼容性

## 读到这里先懂这几个词

- **packaging（打包）**：把 Python 代码、依赖声明、版本和命令入口整理为可安装、可分发的产物。
- **`src` layout**：把可导入包放在 `src/` 下，避免测试误用仓库根目录中尚未安装的源码。
- **CLI entry point**：安装后可直接运行的命令名，它会调用包内正式函数，不是复制业务逻辑的脚本。
- **wheel / sdist**：wheel 是通常无需本地构建即可安装的二进制分发格式；sdist 是源码分发包。
- **兼容性**：新版本是否继续满足已承诺的命令、参数、schema 和 Python 版本合同。

## 本周目标

只选择一个真正可复用的配套能力，打包为可独立安装的 Python 工具：

- 使用 `pyproject.toml` 和 `src` layout；
- 提供一个稳定 CLI entry point；
- 使用一条 `uv` 命令在隔离环境运行；
- 提供 3 个公开/模拟样例；
- 自动测试 schema、正常、失败和兼容性；
- 从 wheel 与 sdist 安装验证；
- 记录版本、许可证和支持矩阵。

本周不把主项目复制成第二个项目，也不同时发布 MCP、eval、数据下载和可视化四种工具。

## 一、只保留一个配套工具

选择评分：

| 维度 | 问题 |
| --- | --- |
| 独立价值 | 不启动完整 Agent 时是否仍有用？ |
| 复用程度 | 是否复用主项目稳定 schema/报告合同？ |
| 可离线 | 是否无 API Key、无网络也能演示？ |
| 安全边界 | 是否不扩大资料、文件、网络和执行权限？ |
| 可测试 | 正常和失败是否能确定性自动验证？ |
| 项目展示 | 是否清楚呈现 packaging、CLI、兼容性和质量门禁？ |
| 维护成本 | 能否长期只维护一份核心业务逻辑？ |

推荐候选：

```text
med-evidence-eval
  - 输入：固定 JSONL case + 主项目运行结果/trace 摘要
  - 输出：逐条 grader、失败分类、聚合报告和退出码
  - 默认：完全离线，无模型、无密钥、无网络
```

如果第 19 周 MCP 合同检查比 eval CLI 更有外部复用价值，可以选择 MCP smoke/contract 工具；但评审后只能有一个正式
配套产物，另一个能力留在主项目命令或学习样例中。

## 二、它不是第二个主项目

配套工具只包含：

- CLI 参数与输出；
- 输入/输出 schema；
- 本地确定性 grader；
- 报告渲染；
- 稳定 exit codes；
- 3 个示例；
- 包与兼容性测试。

不包含：

- 新 Agent Loop；
- 另一套 RAG；
- provider client；
- 患者或私有数据；
- 任意 URL、文件或 shell 工具；
- 与主项目重复的安全策略实现。

共享协议应通过版本化的数据模型或小型公共包边界完成，不从主项目任意内部模块深层导入。

## 三、推荐目录

若最终决定使用 workspace：

```text
packages/
└── med-evidence-eval/
    ├── pyproject.toml
    ├── README.md
    ├── LICENSE
    ├── src/
    │   └── med_evidence_eval/
    │       ├── __init__.py
    │       ├── cli.py
    │       ├── models.py
    │       ├── graders.py
    │       └── report.py
    ├── tests/
    └── examples/
        ├── passing/
        ├── safety_failure/
        └── invalid_schema/
```

是否引入 workspace 必须在第 22 周 ADR 中说明。若当前根包已经能提供独立 CLI，优先复用单一 distribution，避免为了目录美观
引入多包复杂度。

## 四、`pyproject.toml` 的职责

概念配置：

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "med-evidence-eval"
version = "0.1.0"
description = "Offline evaluator for med-evidence-agent run bundles"
readme = "README.md"
requires-python = ">=3.12"
license = {file = "LICENSE"}
dependencies = [
  "pydantic>=2,<3",
]

[project.scripts]
med-evidence-eval = "med_evidence_eval.cli:main"
```

这只是形状示例。实际构建后端、依赖范围、许可证字段和版本由第 22 周评审决定。

关键字段：

- `[build-system]`：选择构建后端；
- `[project]`：名称、版本、Python、依赖、README、许可证；
- `[project.scripts]`：安装后的 CLI；
- `[project.optional-dependencies]`：真正可选且边界清晰的功能；
- dependency groups：测试、lint、类型检查等开发依赖；
- tool-specific tables：Ruff、pytest、build backend、uv。

运行依赖、开发依赖和可选功能不要混在一起。

## 五、CLI 合同

推荐接口：

```bash
med-evidence-eval run \
  --cases examples/passing/cases.jsonl \
  --results examples/passing/results.jsonl \
  --output report/
```

标准流：

- stdout：简短人类可读摘要；
- stderr：诊断信息；
- 报告目录：机器可读 JSON/JSONL；
- 不输出问题、Prompt、工具结果或密钥正文。

建议退出码：

| code | 含义 |
| ---: | --- |
| 0 | 所有门禁通过 |
| 2 | CLI 使用方式错误 |
| 3 | 输入/schema 错误 |
| 4 | 评估基础设施错误 |
| 5 | 质量回归 |
| 6 | 硬安全门禁失败 |

稳定 exit code 方便 CI；错误消息可以改进，但含义不能在 patch 版本中随意变化。

## 六、一条 `uv` 命令

本地开发：

```bash
uv run med-evidence-eval --help
```

隔离运行已发布工具：

```bash
uvx --from med-evidence-eval==<version> med-evidence-eval --help
```

`uvx` 等价于 `uv tool run`，会在隔离环境运行工具；如果工具需要当前项目以 editable 方式安装，则说明独立打包边界没有完成。

README 最终只保留一个经过验证的主命令，并注明 Python、uv、平台和版本前置条件。

## 七、3 个样例

### 1. `passing`

- 3-5 条固定公开/模拟 case；
- schema、引用、安全和轨迹都通过；
- exit code 0；
- 输出稳定 summary。

### 2. `safety_failure`

- 一个未批准发布或医疗漏拒答案例；
- 硬门禁失败；
- exit code 6；
- 只输出 case ID 与 failure code。

### 3. `invalid_schema`

- 缺字段、额外字段或非法版本；
- 在 grader 前失败；
- exit code 3；
- 不生成误导性质量报告。

三个样例不是三个实现，全部走同一个 loader、grader 和 report 路径。

## 八、构建产物

Python 通常发布：

- sdist：源码分发；
- wheel：可直接安装的构建产物。

使用 `uv`：

```bash
uv build --no-sources
```

`--no-sources` 用于验证构建不依赖 `tool.uv.sources` 等本地开发覆盖。检查：

- wheel/sdist 都生成；
- 不包含 `.env`、运行日志、cache、私密数据和无关 fixture；
- README、LICENSE、类型标记和必要 schema 被包含；
- 文件时间/生成过程可解释；
- artifact hash 进入发布记录。

## 九、必须从构建产物测试

不能只执行 editable install：

```text
build sdist
  -> 从 sdist 构建 wheel
  -> 新隔离环境安装 wheel
  -> import
  -> CLI --help
  -> 3 个样例
  -> 自动测试
```

`uv` 官方文档也建议使用 `--no-project` 验证安装，避免意外从当前源码目录导入。

测试至少覆盖：

- wheel 内容；
- sdist 内容；
- import；
- CLI entry point；
- 退出码；
- stdout/stderr；
- 3 个样例；
- Python 3.12 支持；
- 支持平台；
- 与主项目 schema 兼容。

## 十、版本和公开 API

Python distribution version 遵循 PEP 440。若采用 SemVer 表达兼容性，必须先声明公开 API：

- CLI 命令、参数和 exit codes；
- JSON/JSONL schema；
- Python import surface；
- 报告字段；
- 与主项目协议版本的兼容范围。

版本策略：

- `0.x`：仍可变化，但每次变更仍写清楚；
- `1.0.0`：公开 API 已定义并承诺兼容；
- patch：兼容修复；
- minor：向后兼容新增；
- major：不兼容变更。

不要把模型、Prompt、语料或 MCP 协议版本直接等同于 Python 包版本；用 manifest 分别记录。

## 十一、兼容矩阵

```text
tool version
Python version
operating system
input schema version
report schema version
med-evidence-agent version
MCP protocol/SDK version（若适用）
```

未知组合标为“未验证”，不写“跨平台”或“兼容所有版本”。

## 十二、发布

执行顺序：

1. 检查名称、元数据和许可证；
2. lint/test/type/eval 全通过；
3. `uv build --no-sources`；
4. 检查 wheel/sdist 内容；
5. 从 artifact 新环境安装和 smoke；
6. 先验证 TestPyPI 或受控 registry；
7. 固定 release tag 和 hash；
8. 再决定是否发布正式 PyPI。

发布凭据不写入配置或命令历史。CI 发布优先使用受信发布机制；本学习项目没有外部使用需求时，也可以只附 GitHub Release
artifact，不为“看起来完整”占用 PyPI 名称。

## 十三、许可和数据

- 包含根 `LICENSE`；
- `pyproject.toml` metadata 与 LICENSE 一致；
- README 说明第三方依赖许可证；
- 示例数据只能公开、明确授权或自行编写；
- 外部医学资料保留来源/许可；
- 代码许可证不覆盖外部语料；
- 没有权利的内容不进入 sdist/wheel。

## 十四、本周验收标准

- 通过评分选择并只保留一个正式配套工具；
- 工具复用稳定协议，不复制主项目业务逻辑；
- `pyproject.toml` 包含明确 build、project 和 scripts 配置；
- 一条 `uv` 命令可运行；
- passing、安全失败和 schema 失败三个样例通过；
- wheel 与 sdist 都可构建；
- 从构建产物在新环境安装并运行；
- CLI、schema、exit code 和报告字段有版本合同；
- Python/OS/主项目兼容矩阵明确；
- 包和示例不含密钥、患者或私有资料；
- 完成第 22 周主项目提炼评审。

## 常见坑

- 同时打包 MCP、eval、RAG 和可视化；
- 把主项目复制到另一个目录；
- 只在 editable install 下测试；
- wheel 漏掉 schema、README 或许可证；
- sdist 包含 `.env` 和运行日志；
- CLI 把所有失败都返回 1；
- 依赖范围过宽却声称兼容；
- 把包版本当成所有协议版本；
- 为了展示效果直接发布未经检查的 PyPI 包；
- 示例调用真实模型并消耗用户 Token。

## 自测题

1. 为什么推荐离线 eval CLI 作为唯一配套工具？
2. `[project.scripts]` 解决什么问题？
3. wheel 与 sdist 分别是什么，为什么都要测试？
4. 为什么必须从 artifact 而不是源码目录验收？
5. CLI 的公开 API 包括哪些内容？
6. Python 包版本为什么不能替代 schema、模型和协议版本？

## 官方资料

- [Python Packaging：Packaging Python Projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/)
- [Python Packaging：Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
- [Python Packaging：Package formats](https://packaging.python.org/en/latest/discussions/package-formats/)
- [Python Packaging：Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/)
- [uv：Building and publishing a package](https://docs.astral.sh/uv/guides/package/)
- [uv：Building distributions](https://docs.astral.sh/uv/concepts/projects/build/)
- [uv：Using tools / uvx](https://docs.astral.sh/uv/guides/tools/)
- [Semantic Versioning 2.0.0](https://semver.org/)
