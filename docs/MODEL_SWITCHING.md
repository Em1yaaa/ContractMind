# 云端千问与自托管模型切换

系统启动默认使用本地大模型 `Qwen3.8-27B-NVFP4`。工作台顶栏、系统设置的“文本审核模型”和算力大屏的“模型服务与调用监控”均有模型选择入口，可手动切换千问 3.8 云端模型。普通审核员和管理员都能切换。选择仅影响当前浏览器标签页接下来提交的文本审核、合同问答和文本模型测试；同一次服务运行期间刷新保留，服务重启或退出登录清除，各标签页互不影响。选择时检查模型列表接口连通性；生成能力可在系统设置点击“测试文本模型”进一步验证。

后端每次启动产生新的 `server_session_id`。网页读取模型目录后先清理其他运行期间保存的模型选择，再查询状态；提交审核、问答和模型测试前也重新校验运行标识，避免未刷新页面沿用上次的云端选择。本地服务不可用时显示错误，不自动改用云端。小组件不传模型覆盖头，其归档审核和合同问答使用后端默认模型；屏幕规则标注本身不调用大模型。

提交审核时将 Provider 与模型名称写入现有 ReviewTask 字段。后台执行器使用任务中固定的模型，不会因浏览器切换或默认模型变化而混用两套模型。历史结果、风险和问答继续保存实际调用的模型来源。数据库结构、OCR、视觉检查开关、风险合并与评分均未改变。

## 后端连接配置

本机 `.env` 已配置自托管接口，并设置 `LLM_PROVIDER=local`；原云端 Qwen 配置保留供手动切换。校园服务器需要在自己的 `.env.server` 中配置以下变量，然后重启该服务器的 ContractMind 后端。密钥仅放在后端环境文件，不写入前端、示例文件或版本库。

```dotenv
LLM_PROVIDER=local
LOCAL_LLM_BASE_URL=https://your-llm-gateway.example/v1
LOCAL_LLM_MODEL=Qwen3.8-27B-NVFP4
LOCAL_LLM_API_KEY=在服务器私有环境文件中填写密钥
LOCAL_LLM_TEMPERATURE=0.6
LOCAL_LLM_SUPPORTS_THINKING=true
LOCAL_LLM_CONTEXT_LENGTH=262144
LOCAL_LLM_SUPPORTS_VISION=true
```

云端继续使用 `QWEN_BASE_URL`、`QWEN_MODEL`、`QWEN_API_KEY`。本机已使用 `LLM_PROVIDER=local` 作为默认；校园服务器也需在其私有环境文件显式设置这一项。尚未配置模型的开发测试仍可显式使用 `LLM_PROVIDER=mock`。修改模型地址、密钥和能力声明需要重启后端；使用前端选择器不需要重启。

“本地大模型”指自托管推理服务。当前地址是公网 HTTPS 接口，审核所需文本会发送到该服务，不能据此宣称数据完全不出本机或校园网。上下文和视觉能力是部署配置声明，不代表完成了 256K 极限压力测试或图片能力评测。选择文本模型不会自动启用 VLM。

## 参数与错误处理

云端 Qwen 保持既有 Thinking 策略。开启本地推理能力时，通过 vLLM `chat_template_kwargs.enable_thinking` 控制推理，以 `max_tokens` 传递包含推理和最终答案的总输出预算。vLLM 不使用云端专有的 `thinking_budget` 参数，不能声称本地推理过程有相同的独立预算硬限制。分类、要素和条款比对等任务按原任务策略关闭推理；风险分析和问答保留推理。

自托管 vLLM 的 `generation_config.json` 默认 `temperature=1.0`，客户端不传温度时会沿用该高值。本地 Provider 使用独立的 `LOCAL_LLM_TEMPERATURE=0.6`，避免思考段发散；云端 Provider 继续使用全局 `LLM_TEMPERATURE`。服务端支持 `off/none`、`low/minimal`、`medium`、`high/xhigh/max` 四档思考行为，本系统只使用“开/关”两态，默认档位为 `medium`。

响应只读取 `message.content` 作为最终结果，继续经过 Pydantic 验证。`reasoning` / `reasoning_content` 不作为证据或答案，也不写入日志。只返回推理、最终答案为空或输出截断时显式报错，不伪造成功。模型检查失败时前端保留旧选择，可重试。Mock 降级继续遵守原来的显式配置和提示。

## API

- `GET /api/v1/llm/models`：认证后返回预定义模型标识、名称、配置是否齐全、能力声明、服务器默认 Provider 和本次运行标识，不返回密钥。
- `X-LLM-Provider: qwen | local | mock`：可选请求头，用于审核提交、问答、模型状态和文本测试。不提供时保持服务器默认。非法标识或未配置的所选模型拒绝请求，不能通过前端指定任意 URL。
- 浏览器通过原项目一键启动程序访问 `http://127.0.0.1:5174`，后端仍使用 `8001`。原有其他项目的端口不受影响。

自动化测试使用 MockTransport 和临时 SQLite；不调用真实模型，也不写入本机 MySQL。接入验收的真实接口探测仅使用合成文本。
