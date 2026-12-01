# 从零开始的 AI 应用与数据练习

河南财政金融学院 · 数字经济专业 · 大三（2028 届）

这个仓库记录我从零学 Python、SQL、大模型应用的练习过程。**它不是项目作品集，是过程记录**——包括我卡在哪儿、错在哪儿、怎么绕过去的。

## 目录

| 路径 | 是什么 |
|---|---|
| `chat.py` | 调用大模型 API 的命令行对话脚本。手写 .env 解析、token 统计、错误兜底，支持开关思考模式 |
| `prompt.txt` | 对话用的 system 提示词。改这个文件就能换模型身份，不用动代码 |
| `sql_practice.py` | 本地 SQL 练习器。用 sqlite3 建了两张表（郑州真实 AI/数据岗），5 道题自动判对错 |
| `sql/week1.sql` | 我写的第一周 SQL 答案 |
| `badcase.md` | 大模型错误记录表。把模型答错的地方逐条记下来，按错误类型分类，作为后续做 RAG 评测的基础 |
| `rag_answer.py` | **河南省数字经济政策助手**（命令行版）。召回 → 精排 → 生成 → 出处核查四步 |
| `web_app.py` + `web/` | 同一个助手的网页版。Python 标准库起服务，Key 不暴露给浏览器 |
| `build_chunks.py` | PDF 清洗与切块。处理过康熙部首异体字、网页打印页脚两类坑 |
| `data/rag_chunks.json` | 5 份政策文件切成的 132 个知识块，每块带文号、文件名、页码 |

## 怎么跑

需要 Python 3.10。

```bash
python -m venv .venv
.venv\Scripts\activate
pip install openai
```

复制 `.env.example` 为 `.env`，填入自己的 `DEEPSEEK_API_KEY`，然后：

```bash
python chat.py
python sql_practice.py
```

## 进度

**第 1 周（2026.11.25 – 11.29）**
- 环境搭好：Python 3.10 虚拟环境 + pandas / matplotlib / openai / streamlit
- 接通 DeepSeek API，跑通第一个对话脚本，对比了快速模式与思考模式的 token 消耗（同一道算术题：61 vs 145）
- 做完 SQL 入门 5 题：SELECT、WHERE、ORDER BY、LIMIT、GROUP BY、JOIN
- 记录第一批大模型 badcase：发现它会把真实的政策文件名配上编造的文号

## 政策助手（RAG）

把河南省 5 份数字经济相关政策文件做成知识库，问问题时只依据原文回答，并且必须标出文号和页码。

四步，缺一不可：

| 步骤 | 做什么 | 成本 |
|---|---|---|
| 1 召回 | 字面两字切分 + IDF 加权，从 132 块里挑 6 个候选 | 0 |
| 2 精排 | 模型读这 6 段，判断哪段真有答案 | 约 1100 token |
| 3 生成 | 材料塞进 messages，system 规定只准依据材料 | 约 700 token |
| 4 出处核查 | 用正则抓出答案里的文号页码，和真正发下去的材料比对 | 0 |

第 4 步是重点：**不信任模型自报的出处**。文号不在材料里判为造假，页码对不上也会被查出来。

跑法：

```bash
.venv\Scripts\python.exe rag_answer.py            # 跑一组预设问题
.venv\Scripts\python.exe rag_answer.py 你的问题    # 问一个
```

网页版双击 `start_web.bat`，或：

```bash
.venv\Scripts\python.exe web_app.py
```

然后打开 http://127.0.0.1:8000

**关于原料**：`rag_data/*.pdf` 不在仓库里（`.gitignore` 排除了 `*.pdf`）。但 `data/rag_chunks.json` 已提交，所以克隆下来能直接跑检索和生成，不需要重新下载 PDF。

## 下一步

用 `badcase.md` 里的记录做评测集，量化这套 RAG 比不用 RAG 提升了多少。

## 说明

仓库内不含任何密钥。API Key 存在本地 `.env`，已被 `.gitignore` 排除。网页版通过后端调用，Key 不会出现在浏览器里。
