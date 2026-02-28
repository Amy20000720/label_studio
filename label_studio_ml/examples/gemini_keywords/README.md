# Gemini 关键词提取 ML 后端

使用 **Google Gemini** 对 Label Studio 任务中的文本自动提取关键词，并作为多选标签（Choices）进行预标注。

## 功能

- **Pre-annotation**：打开标注任务或批量运行预测时，自动调用 Gemini 从文本中提取关键词并填充到「关键词」多选标签。
- 支持在标注配置中预定义候选标签列表，Gemini 会从文本中选出最相关的标签（多选）；若未配置候选标签，则仅做关键词抽取（需在配置中提供候选以展示预测）。

## 环境要求

- Python 3.9+
- [Gemini API Key](https://aistudio.google.com/apikey)（必填）

## 安装与运行

### 1. 安装依赖

```bash
cd label_studio_ml/examples/gemini_keywords
pip install -r requirements-base.txt
pip install -r requirements.txt
```

### 2. 设置 GEMINI_API_KEY（必填，否则会跳过预测）

API Key 必须在**启动后端之前**，在**同一终端**里设为环境变量，后端进程才能读到。

**Windows（PowerShell）：**

```powershell
# 先设置再启动（把 your_actual_key 换成你在 https://aistudio.google.com/apikey 创建的密钥）
$env:GEMINI_API_KEY="your_actual_key"
cd c:\Users\user3\label-studio-ml-backend\label_studio_ml\examples\gemini_keywords
label-studio-ml start . -p 9090
```

或直接跑 Python 时也要先设再启动：

```powershell
$env:GEMINI_API_KEY="your_actual_key"
python _wsgi.py -p 9090
```

**Windows（CMD）：**

```cmd
set GEMINI_API_KEY=your_actual_key
label-studio-ml start . -p 9090
```

**Linux / macOS：**

```bash
export GEMINI_API_KEY=your_actual_key
label-studio-ml start . -p 9090
```

**可选**：模型名称（默认 `gemini-2.0-flash`）：

```powershell
$env:GEMINI_MODEL="gemini-2.0-flash"
```

### 3. 启动后端

**本地运行（二选一）：**

- **方式 A**：在**上一级**目录 `examples` 下执行（推荐）：
  ```bash
  cd path/to/label_studio_ml/examples
  label-studio-ml start gemini_keywords -p 9090
  ```

- **方式 B**：已在 `gemini_keywords` 目录内时，用当前目录作为项目路径：
  ```bash
  cd path/to/label_studio_ml/examples/gemini_keywords
  label-studio-ml start . -p 9090
  ```

或直接运行（在 `gemini_keywords` 目录下）：

```bash
python _wsgi.py -p 9090
```

**Docker：**

```bash
docker-compose up --build
```

## Label Studio 前端配置（重要）

### 标注界面结构

在 Label Studio 项目中，需要：

1. **一个文本对象**：用于展示待标注的文本（如 `Text` 或 `HyperText`）。
2. **一个多选标签**：用于展示/选择「关键词」标签（`Choices` 且 `choice="multiple"`）。

### 推荐 Labeling Config（设置 → Labeling Interface）

在 **Labeling Interface** 的 **Code** 模式下，使用类似下面的配置（按需修改标签列表）：

```xml
<View>
  <Header value="请为以下文本选择或补充关键词"/>
  <Text name="text" value="$text"/>
  <Choices name="keywords" toName="text" choice="multiple" maxUsages="20">
    <Choice value="科技"/>
    <Choice value="教育"/>
    <Choice value="健康"/>
    <Choice value="财经"/>
    <Choice value="娱乐"/>
    <Choice value="体育"/>
    <Choice value="政治"/>
    <Choice value="社会"/>
    <Choice value="文化"/>
    <Choice value="其他"/>
  </Choices>
</View>
```

说明：

- `$text`：对应导入任务时的字段名，例如你导入的 JSON 里文本字段叫 `text`，这里就写 `$text`；若叫 `content`，则写 `$content`，并在下方 `<Text name="text" value="$content"/>` 保持一致。
- `name="keywords"`：多选标签的名称，后端会自动识别 **第一个** `Choices` + `Text` 组合并写入预测。
- `choice="multiple"`：允许多选，适合关键词场景。
- `<Choice value="..."/>`：候选关键词列表，Gemini 会从文本中选出匹配的标签；你可根据业务增加/修改。

### 数据导入格式示例

导入任务时，确保每条任务至少包含与上面 `value` 对应的文本字段，例如：

```json
[
  {"id": 1, "data": {"text": "今日苹果公司发布新款芯片，科技股应声上涨。"}},
  {"id": 2, "data": {"text": "教育部推出新政策，加强中小学体育与健康教育。"}}
]
```

### 使用本目录自带的 50 条样本（sample_tasks.json）

本目录下已提供 **`sample_tasks.json`**，内含 50 条可直接导入的样本（每条都有 `data.text` 字段）。

**在前端 Label Studio 中按以下步骤使用：**

1. **启动 Label Studio**（若未启动）  
   ```bash
   label-studio
   ```  
   浏览器访问提示的地址（如 `http://localhost:8080`）。

2. **创建或打开项目**  
   - 新建项目：输入项目名称，下一步。  
   - 在 **Labeling Setup** 选择 **Code**，粘贴上面的 Labeling Config（含 `<Text name="text" value="$text"/>` 和 `<Choices name="keywords" ...>`），保存。

3. **导入 50 条样本**  
   - 进入项目后，点击 **Import**（导入）。  
   - 选择 **Upload Files**，选择本地的 `sample_tasks.json`（路径：`label_studio_ml/examples/gemini_keywords/sample_tasks.json`）。  
   - 或 **Copy & Paste**：打开 `sample_tasks.json`，全选复制，在 Import 里选 “Paste JSON” 粘贴，点击 Import。  
   - 导入成功后，任务列表会显示 50 条任务。

4. **连接 Gemini 关键词 ML 后端**  
   - **Settings** → **Machine Learning** → **Add Model**。  
   - URL 填：`http://localhost:9090`（确保本机已用 `label-studio-ml start . -p 9090` 或 `python _wsgi.py -p 9090` 启动后端）。  
   - 保存。

5. **获取自动关键词预测**  
   - 在任务列表中**勾选**要预测的任务（可多选或全选）。  
   - 点击上方 **Retrieve predictions**（或 “Get Predictions”），选择刚添加的 **GeminiKeywords** 模型。  
   - 等待请求完成，预测会写入每条任务。

6. **开始标注**  
   - 点击任意任务进入标注页。  
   - 会看到正文和已预填的**关键词**多选（Gemini 建议的标签已勾选），可在此基础上增删改后提交。

**提示：** 若导入时选择的是“上传文件”，请确保选中的是 `sample_tasks.json` 的完整路径（例如从文件管理器拖入或浏览到 `gemini_keywords` 目录选择该文件）。

### 在 Label Studio 中连接 ML 后端

1. 打开项目 → **Settings** → **Machine Learning**。
2. 点击 **Add Model**。
3. **URL** 填：`http://<ML 后端地址>:9090`（本地即 `http://localhost:9090`）。
4. 若后端启用了鉴权，填写 **Username/Password**。
5. 保存后，在 **Model** 下拉中选择该后端，可：
   - 在任务列表勾选任务 → **Retrieve predictions** 做批量预测；
   - 或开启「打开任务时自动预测」（见下一小节），进入任务即可自动带出关键词建议。

### 如何让 Gemini 自动预测（打开任务就出结果）

希望**每次打开一条任务就自动调用 Gemini 出关键词**，而不用先点「Retrieve predictions」：

1. 进入项目 **Settings** → **Machine Learning**。
2. 在已添加的 **GeminiKeywords** 模型那一行，找到 **Use for interactive pre-annotations**（或「用于交互式预标注」）**勾选**。
3. 保存。

之后当你**打开任意一条任务**进入标注页时，Label Studio 会自动向后端发起预测请求，页面加载完成后就会看到 Gemini 给出的关键词已勾选；你只需核对、修改后点 Submit 即可。

### 如何看到「自动关键词」在前端展示

- **预标注（Pre-annotation）**：  
  在 **Settings → Machine Learning** 中连接本后端并启用该模型后，对任务执行 **Retrieve predictions**，或打开任务时若配置了自动请求预测，界面上的 **Choices（关键词）** 会显示 Gemini 返回的已选标签（多选已勾选）。
- 无需修改 Label Studio 前端代码，只要：
  - 标注配置中有 `<Text>` + `<Choices name="..." toName="..." choice="multiple">`，
  - 任务数据中有对应文本字段，
  - 且 ML 后端已连接并成功返回预测，

即可在现有 Label Studio 界面中直接看到并编辑这些关键词标签。

## 可选：修改前端展示（Label Studio 界面）

Label Studio 前端通常不需要改源码，通过 **Labeling Interface** 即可调整展示：

- **修改候选标签**：在 **Settings → Labeling Interface** 中增删 `<Choice value="..."/>`。
- **修改说明文字**：在 `<Header value="..."/>` 中写提示语。
- **调整布局**：可增加更多 `<View>`、分组或说明文本。

若你自部署了 Label Studio 前端并希望改 UI 代码，需要在其前端仓库（如 [label-studio-frontend](https://github.com/HumanSignal/label-studio-frontend)）中修改；本仓库仅提供 ML 后端，返回的是标准 Label Studio 预测格式，任何兼容的 Label Studio 前端都会自动渲染 Choices 预测。

## 故障排查

- **没有预测结果**：检查 `GEMINI_API_KEY` 是否设置、Label Studio 的 ML 地址是否可达（如 `http://host:9090`）、任务数据是否包含对应文本字段。
- **预测为空**：确认标注配置中至少有一个 `<Choices>` 且 `toName` 指向一个 `<Text>`，且候选 `<Choice value="..."/>` 与 Gemini 可能返回的表述一致（或适当增加同义词候选）。
- **429 RESOURCE_EXHAUSTED / 调用失败**：表示 **Gemini 免费额度已用尽或请求过于频繁**。
  - **原因**：免费 tier 对 `gemini-2.0-flash` 有每分钟/每日请求与 token 上限，超限会返回 429。
  - **可做**：  
    1）**换用其他模型**（可能配额不同）：在启动后端前设置  
    `$env:GEMINI_MODEL="gemini-1.5-flash"` 或 `gemini-1.5-pro` 再试。  
    2）**稍后重试**：代码已对 429 自动等待约 60 秒后重试一次；若仍失败，隔几分钟或第二天再试。  
    3）**开通计费**：在 [Google AI Studio](https://aistudio.google.com/) 或 Google Cloud 为项目开启计费，可提高配额。  
    4）查看 [Gemini 配额说明](https://ai.google.dev/gemini-api/docs/rate-limits)。
- **后端报错**：查看后端日志（`LOG_LEVEL=DEBUG` 可输出更多信息）。

## 参数汇总

| 环境变量 | 说明 | 默认 |
|----------|------|------|
| `GEMINI_API_KEY` | Gemini API 密钥 | 必填 |
| `GEMINI_MODEL` | 模型名称 | `gemini-2.0-flash` |
| `LABEL_STUDIO_URL` | Label Studio 地址（需访问数据时） | - |
| `LABEL_STUDIO_API_KEY` | Label Studio API Key（需访问数据时） | - |
