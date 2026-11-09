# 模型网关与切换

业务只调用 `LLMService`。`BaseLLMProvider` 定义 chat、structured_chat、health_check、get_model_info、vision_chat；`LLMFactory` 依据 `.env` 创建 Provider。Qwen/Local 共用 OpenAICompatibleProvider，无 Qwen SDK 混入业务。

## 配置组合

| 模式 | 必需配置 | 联网行为 |
|---|---|---|
| mock | LLM_PROVIDER=mock | 无模型网络调用；按输入关键词生成演示数据 |
| qwen | QWEN_BASE_URL、QWEN_MODEL、QWEN_API_KEY | 向指定兼容接口请求；真实调用会按服务计费 |
| local | LOCAL_LLM_BASE_URL、LOCAL_LLM_MODEL | 本地/局域网兼容服务；Key 可空 |

从 Qwen 改本地只需 `LLM_PROVIDER=local`，配置本地地址与实际模型 ID，然后重启；风险/聊天/解析代码无需修改。Base URL 已包含 `/v1`（或 Qwen `/compatible-mode/v1`），Provider 追加 `/chat/completions`，不要重复写完整端点。

请求包含 model、messages、temperature、输出预算和 stream=false；JSON mode 可选 `response_format={"type":"json_object"}`。Qwen 使用 `max_completion_tokens` 限制思考与最终 JSON 的总输出，Local 保持 `max_tokens` 兼容。返回需 `choices[0].message.content` 为字符串，可含 usage。GET `/models` 用于连接状态；某些本地服务未实现此接口时状态可能 ERROR，仍可用“测试模型”验证生成。

ModelCapabilities 描述 JSON、视觉、流式能力及上下文。它是配置声明，并非自动验证。应用当前聊天使用普通 HTTP，不消费流式 token；不把 streaming=true 当已实现 SSE。

## 结构化与故障

Prompt 要求 JSON；StructuredOutputParser 支持纯 JSON、Markdown code fence 及前后说明文字，通过 Pydantic 验证字段、枚举、范围。失败只允许一次修复请求，最终无效返回明确错误，不伪造成功。

429/指定5xx/网络错误/超时有限重试，退避 0.5×2^n 秒，上限4秒；默认最多2次重试、每请求60秒。其他 HTTP 拒绝、空内容、拒答、截断分别有错误码。`LLM_MAX_TOKENS` 是全局上限和未知任务的回退值；分类、要素、风险批次、条款比对、总结、聊天和视觉的答案预算依次为 1000、2000、2200、900、1400、1800、800。

Qwen 的思考策略按任务设置：分类、要素、条款比对、总结和视觉关闭思考；风险分析开启思考，thinking budget 为 1000，总输出上限为 3200；合同助手默认开启思考，thinking budget 为 1200，总输出上限为 3000。关闭思考的任务使用各自答案预算作为 `max_completion_tokens`。这些参数仅由 Qwen Provider 发送，Local 和 Mock 不接收 Qwen 私有参数。

风险模型输入按最多 4 个条款且不超过 4500 字符分批，最长条款会先切分；字符预算是 tokenizer 无关的保守输入限制。风险批次最多并发 2 路，单批失败保留其他批次和规则引擎结果。标准条款比对最多并发 3 路。并发工作线程只产生 Pydantic 结果，`LLMCallLog` 和审核实体统一在主流程使用原 SQLAlchemy Session 顺序写入。

只有 LLM_ALLOW_MOCK_FALLBACK=true 才允许文本失败后 Mock 降级。warnings 和逐阶段 `SUCCESS / DEGRADED / FAILED` 结果保存并展示。风险记录 provider/model/Prompt/call_id；LLMCallLog 还记录 input_chars、max_tokens、max_completion_tokens、enable_thinking、thinking_budget、reasoning_tokens、final_output_tokens、batch_index、batch_count、retry_count、prompt_name、prompt_version，只保存输入 hash，不保存完整合同、Prompt 或密钥。若接口没有返回 reasoning_tokens，则 reasoning_tokens 和 final_output_tokens 保持 null，不进行估算。视觉失败只保留 CV，不生成虚假视觉结论。

## 视觉

VISION_PROVIDER=none/qwen/local 单独选择。配置视觉模型 ID、Key 和 LLM_SUPPORTS_VISION=true。Provider 将裁图以 data URL 发送，返回结构化状态/置信度/原因。图像能力关闭不影响 OCR 与文本审核。模型返回的视觉意见仍是辅助检查，不验证印章法律效力。

## 验证

Mock、无 Key local 构造、HTTP 429、截断、JSON repair、分批、并发、降级阶段和性能日志均有 pytest，自动测试禁止访问真实模型。当前 Qwen 配置已由人工审核流程连通；每次更换模型后仍应在“系统设置”检查连接，并用脱敏合同人工核对原文证据、耗时和调用日志。本地模型与 VLM 需在对应部署环境联调。

参考接口说明：[阿里云 OpenAI Chat Completions 兼容接口](https://help.aliyun.com/en/model-studio/qwen-api-via-openai-chat-completions)、[深度思考模式](https://help.aliyun.com/zh/model-studio/deep-thinking)。具体可用型号、服务地域及价格以账号控制台为准，本项目不固定生产模型名。
