# 模型网关与切换

业务只调用 `LLMService`。`BaseLLMProvider` 定义 chat、structured_chat、health_check、get_model_info、vision_chat；`LLMFactory` 依据 `.env` 创建 Provider。Qwen/Local 共用 OpenAICompatibleProvider，无 Qwen SDK 混入业务。

## 配置组合

| 模式 | 必需配置 | 联网行为 |
|---|---|---|
| mock | LLM_PROVIDER=mock | 无模型网络调用；按输入关键词生成演示数据 |
| qwen | QWEN_BASE_URL、QWEN_MODEL、QWEN_API_KEY | 向指定兼容接口请求；真实调用会按服务计费 |
| local | LOCAL_LLM_BASE_URL、LOCAL_LLM_MODEL | 本地/局域网兼容服务；Key 可空 |

从 Qwen 改本地只需 `LLM_PROVIDER=local`，配置本地地址与实际模型 ID，然后重启；风险/聊天/解析代码无需修改。Base URL 已包含 `/v1`（或 Qwen `/compatible-mode/v1`），Provider 追加 `/chat/completions`，不要重复写完整端点。

请求包含 model、messages、temperature、max_tokens、stream=false；JSON mode 可选 `response_format={"type":"json_object"}`。返回需 `choices[0].message.content` 为字符串，可含 usage。GET `/models` 用于连接状态；某些本地服务未实现此接口时状态可能 ERROR，仍可用“测试模型”验证生成。

ModelCapabilities 描述 JSON、视觉、流式能力及上下文。它是配置声明，并非自动验证。应用当前聊天使用普通 HTTP，不消费流式 token；不把 streaming=true 当已实现 SSE。

## 结构化与故障

Prompt 要求 JSON；StructuredOutputParser 支持纯 JSON、Markdown code fence 及前后说明文字，通过 Pydantic 验证字段、枚举、范围。失败只允许一次修复请求，最终无效返回明确错误，不伪造成功。

429/指定5xx/网络错误/超时有限重试，退避 0.5×2^n 秒，上限4秒；默认最多2次重试、每请求60秒。其他 HTTP 拒绝、空内容、拒答、截断分别有错误码。LLM_MAX_TOKENS、CHUNK_SIZE、OVERLAP 控制输出和输入；采用字符分块，不等同精确 tokenizer 预算。

只有 LLM_ALLOW_MOCK_FALLBACK=true 才允许文本失败后 Mock 降级。warnings 保存并展示。风险记录 provider/model/Prompt/call_id，LLMCallLog 保存输入 hash 而非完整合同或密钥。视觉失败只保留 CV，不生成虚假视觉结论。

## 视觉

VISION_PROVIDER=none/qwen/local 单独选择。配置视觉模型 ID、Key 和 LLM_SUPPORTS_VISION=true。Provider 将裁图以 data URL 发送，返回结构化状态/置信度/原因。图像能力关闭不影响 OCR 与文本审核。模型返回的视觉意见仍是辅助检查，不验证印章法律效力。

## 验证

Mock、无 Key local 构造、HTTP 429、截断、JSON repair、日志等均有 pytest；真实 Qwen/local/VLM 未提供服务配置，未联调。配置后在“系统设置”依次检查连接、点击测试模型、上传脱敏合同，核对原文证据与调用日志。

参考接口说明：[阿里云 Model Studio 文本生成](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/text-generation)。具体可用型号、服务地域及价格以账号控制台为准，本项目不固定生产模型名。
