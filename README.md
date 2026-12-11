# Campus Policy Agent

基于知识库的高校政策查询与更新提醒桌面智能体。

Campus Policy Agent 面向需要查询高校政策的学生，计划将分散在学校及各部门官网的政策文件、通知等整理为可检索的知识库，通过自然语言问答帮助用户定位适用条件、办理材料和时间要求，并依据用户设置的订阅条件提醒政策更新。

## 当前状态

项目处于**本地文档读取与问答原型阶段**。已有 PDF、Excel、Markdown 和 DOCX 读取函数及统一命令行入口。Markdown 已用真实通知验证，DOCX 当前使用临时构造样本验证，仍需补真实政策附件。LangChain 问答原型已接入按编号读取政策正文的工具。

- **首版目标平台**：Windows。
- **目标运行方式**：桌面客户端在本地运行，当前问答原型使用 DeepSeek API。
- **已确定的核心框架**：Python + LangChain，按需使用 LangGraph。

## 本地读取实验

使用 Python 3.12.10。在项目根目录创建虚拟环境并安装依赖；已有 `.venv` 时可跳过创建：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.document_storage "data/samples/policy-002/body.md" --print
```

各读取函数返回记录列表。每条记录包含 `type`、`text` 和 `location`。用法见 [Markdown 说明](docs/markdown-reading.md)、[DOCX 说明](docs/docx-reading.md)、[PDF 说明](docs/pdf-reading.md)、[Excel 说明](docs/excel-reading.md)。

统一入口 `read_document()` 按来源清单查找已登记文件，返回 `metadata`、`records`、提取状态 `status` 和告警 `warnings`。命令行使用 `--print` 打印 JSON，或用 `-o` 将结果保存到新文件。

```powershell
.\.venv\Scripts\python.exe -m scripts.document_storage "data/samples/policy-002/body.md" -o "data/processed/policy-002/body.json"
```

`--print` 和 `-o/--output` 二选一。可读的告警写到标准错误流（stderr）。退出码和函数用法见 [统一读取与导出说明](docs/document-storage.md)。

样本来源（发布页面、日期、附件下载地址）统一登记在 `data/samples/sources.json`，字段与整理约定见 [来源清单说明](docs/sources.md)。

运行读取器、存储模块与来源清单校验的离线测试：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 政策问答原型

`scripts.policy_agent.create_policy_agent(model, retriever=...)` 接收一个支持工具调用的 LangChain 聊天模型和可选的检索器。通过 `agent.invoke({"messages": [{"role": "user", "content": question}]})` 提问，结果的 `messages` 包含工具请求、工具结果及最终回复。

向量索引建成后，Agent 可以根据自然语言自主调用 `search_policies` 获取相关片段并引用原文。已知登记编号时可调用 `read_policy` 读取正文。追问具体开幕时刻时，应说明该通知缺少相应证据。

以下离线测试用预设模型响应检验工具调用与证据回传。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_policy_agent.py -v
```

### 使用 DeepSeek API 运行

在项目根目录的本地 `.env` 中填写 `DEEPSEEK_API_KEY`，或者在运行进程的环境中设置同名变量。环境变量优先。API Key 可从 [DeepSeek 开放平台](https://platform.deepseek.com/api_keys)获取。`.env` 已由 Git 忽略。

命令默认用 `deepseek-flash` 和非思考模式，按 [DeepSeek 工具调用文档](https://api-docs.deepseek.com/guides/tool_calls/)接入。先按[向量知识库试点](#向量知识库试点)建立索引，即可直接输入自然语言问题。CLI 优先使用指定的 `--index-dir`，否则使用已建成的默认索引。缺少索引时，可提供政策编号使用正文读取。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m scripts.deepseek_qa --trace "2026年运动会在什么时间点举办？"
```

最终答案写到标准输出。`--trace` 将 Agent 运行编号、工具名、参数、工具调用编号和原文结果写到标准错误流。启用 LangSmith 后可用 Agent 运行编号定位对应追踪。每次运行处理一个问题。

## 向量知识库试点

试点索引包含 5 份已登记的 Markdown 正文和 1 份有文字的 PDF。LangChain `BaseLoader` 将已有解析记录转成 `Document`，分块后用本地中文模型 `BAAI/bge-small-zh-v1.5` 生成向量，保存在 Chroma 中。片段同时带有发布页链接、样本相对路径和原文位置。

在项目根目录安装本地嵌入依赖、建立索引，随后用第二条 Python 命令打开索引并查询。首次使用会从 Hugging Face 下载模型权重，后续使用本地缓存。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-embeddings.txt
.\.venv\Scripts\python.exe -X utf8 -m scripts.policy_index build
.\.venv\Scripts\python.exe -X utf8 -m scripts.policy_index search "2026年运动会在什么时间点举办？"
```

查询输出按相关性排列的 3 个原文片段及元数据。验收 Q002 时核对是否召回调整至 11 月 10–11 日的段落及原文链接。PDF 片段的 `page` 从 1 开始，`start_index` 是片段在原记录内的字符偏移。

默认索引路径为 `data/processed/policy-vector-pilot/`。建立另一份索引时，可在 `build` 或 `search` 前传入 `--index-dir` 指定路径。建库要求使用新目录。`scripts.policy_index search` 可单独检查召回，`scripts.deepseek_qa` 使用同一检索器执行智能体式问答。

## 项目背景

学生需要在学校官网中查找相应通知，如不同学院的科研竞赛、奖学金评比等，这些通常分布在学校及不同部门的通知栏目中。但学生并不确定其关键词，通过搜索关键词查找到的内容往往冗长且命中率低。学生需要逐个查找网页、下载附件，再提取相关内容、进行核对。这样不仅费时费力，也容易遗漏后续更新。

本项目暂以杭州电子科技大学的指定公开栏目为试点，将资料采集、检索问答、原文核验和更新提醒连接起来，逐步建立可持续维护的政策查询工具。

## 计划功能

| 功能 | 说明 |
| --- | --- |
| 政策采集与归档 | 采集指定官网栏目的正文及可提取文本的 PDF、Word 附件，保存来源链接、发布日期、采集时间和可确认的适用对象，清洗去重并保留文件版本。 |
| 自然语言问答 | 检索知识库中的相关政策，结合时间、院系、年级等条件，归纳内容概览、适用条件、时间节点及所需材料等。
| 原文核验 | 展示文件标题、发布日期、原文链接和支持回答的依据片段，方便用户核对结论。 |
| 更新检测 | 按设定周期检查指定栏目中的新增文件与内容变化，保留历史版本。 |
| 订阅提醒 | 根据用户主动设置的关注主题、院系、年级等条件匹配通知，说明提醒原因，并避免重复提醒同一文件版本。 |

典型使用场景包括：

- 查询某年度、某学院相关申请所需的材料，并查看原文依据。
- 查找某项通知的时间范围和具体内容。
- 订阅与本学院、年级相关的通知，在出现匹配更新时收到桌面提醒。

## 首版范围与边界

- 从**杭州电子科技大学的一个公开栏目**开始，先整理 **5–10 份政策**，验证采集、检索和附带来源的问答流程；具体栏目仍待确定。
- 优先处理网页正文和可提取文本的附件，扫描件识别（OCR）作为后续扩展。
- 资料不足、文件冲突或适用范围不明确时，说明无法确定及缺失的信息；不自动作出学生资格认定。
- 仅在原文有明确依据时判断文件替代关系，避免直接用发布日期推断旧政策已经失效。
- 更新任务在客户端运行且联网时执行，离线或休眠恢复后补采。

## 技术框架

| 层次 | 选型 | 用途 |
| --- | --- | --- |
| 开发语言 | **Python** | 实现数据采集、文档处理、检索和应用业务逻辑。 |
| Agent 框架 | **LangChain** | 组织模型调用、工具调用及检索增强生成（RAG）问答。 |
| 流程编排 | **按需使用 LangGraph** | 在需要显式执行状态、复杂分支、检查点或人工中断与恢复时引入相应能力。 |

模型、embedding、存储组件、桌面 UI 及依赖版本将在后续选型中逐步确定。详细选型理由和模块设计将整理到项目文档中。

规划采用单 Agent 连接政策检索、原文读取和订阅管理工具；定期采集、更新检测及提醒由独立任务流程执行。

## 首个里程碑

- [ ] 确定杭州电子科技大学官网的公开栏目和资料范围。
- [ ] 整理 5–10 份有效政策，记录标题、发布日期、采集时间和原文链接。
- [ ] 支持检索这些政策，并对少量问题给出附带原文依据的回答。
- [ ] 对资料中找不到答案或适用范围不明确的问题说明无法确定。
- [ ] 整理首批测试问题、对应依据和测试结果。

完成以上流程后，再逐步扩展栏目与文档规模，实现版本检测、订阅提醒、桌面交互和异常恢复，并按项目验收指标测试。

## 协作开发

1. 在 Issue 中描述任务目标、范围、负责人和验收条件。
2. 从更新后的 `main` 创建功能或文档分支，完成修改并验证结果。
3. 提交 Pull Request（PR），说明修改内容、验证方式和已知限制，由另一位成员评审后合并。

技术选型和范围调整先共同讨论并记录；具体任务通过 Issue 跟踪，详细设计和资料清单放入项目文档。
