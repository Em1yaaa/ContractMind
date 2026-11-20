# Qwen3.8-27B 公网 API 使用说明（已脱敏）

> **脱敏说明**：本文档已移除真实公网域名、服务器 IP、API Key、SSH 密码及本机用户名等敏感信息，所有示例中的连接地址与凭证均已替换为占位符。部署与使用时请填写你自己的私有服务参数，切勿将真实密钥写入仓库。

> 状态：✅ 已上线并通过端到端验收（2026-10-09）
>
> 2026-11-18 复核：公网推荐入口已调整为 `https://<LLM_GATEWAY_DOMAIN>/api/qwen3.8-27B/v4`（旧 `/v1` 仍兼容）；当前上游引擎返回 502，需等待 vLLM 引擎恢复后再做生成验收。

## 一、接入信息

| 项目 | 值 |
|---|---|
| **Base URL** | `https://<LLM_GATEWAY_DOMAIN>/api/qwen3.8-27B/v4`（推荐；旧路径 `/v1` 仍兼容） |
| **API Key** | `<YOUR_VLLM_API_KEY>`（请在 `.env` 中配置） |
| **模型名** | `Qwen3.8-27B-NVFP4` |
| 协议 | OpenAI 兼容（`/v1/chat/completions`、`/v1/completions`、`/v1/models`） |
| 最大上下文 | 262,144 tokens（256K） |
| 多模态 | ✅ 支持图片输入（单次请求上限 4 张图） |
| 推理模式 | Qwen3 reasoning parser，响应含 `reasoning` 字段 |
| TLS | Let's Encrypt 自动签发，有效期至 2027-01-07（到期前自动续期） |

**安全提示**：API Key 等同于该服务的完整访问权限，请勿提交到公开仓库或分享给他人。

## 二、链路架构

```
客户端（任意网络）
    │  HTTPS / TLS 1.3
    ▼
<LLM_GATEWAY_DOMAIN>  →  <ECS_PUBLIC_IP>（阿里云 ECS）
    │
    ├─ Caddy 2.11.7   ── 自动 HTTPS、证书管理
    │    只放行 /v1/* /health /ping /docs，其余一律 403
    │    （拦截公网扫描器对 /.env、/wp-login.php 等路径的探测）
    │
    ▼  127.0.0.1:8100
SSH 反向隧道（autossh，GPU 服务器主动拨出）
    ▲  无需在 ECS 开额外端口，GPU 服务器可在 NAT 后
    │
    ▼  0.0.0.0:8100（GPU 服务器）
Bearer 鉴权网关（Starlette + httpx）
    │  校验 Authorization: Bearer <key>；SSE 流式原样透传
    ▼  127.0.0.1:8000
vLLM 0.2.2.post3  ·  TP2（2×RTX 2080 Ti）
    Qwen3.8-27B-NVFP4 + DFlash2 投机解码（num_spec_tokens=7）
```

关键点：**GPU 服务器只主动向外发起一条 SSH 连接**，不需要公网 IP、不需要在路由器开端口。

## 三、调用示例

### 1. curl（非流式）

```bash
curl https://<LLM_GATEWAY_DOMAIN>/api/qwen3.8-27B/v4/chat/completions \
  -H "Authorization: Bearer <YOUR_VLLM_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen3.8-27B-NVFP4",
    "messages": [{"role": "user", "content": "用一句话解释什么是反向 SSH 隧道。"}],
    "max_tokens": 1024,
    "temperature": 0.6
  }'
```

### 2. curl（流式 SSE）

```bash
curl -N https://<LLM_GATEWAY_DOMAIN>/api/qwen3.8-27B/v4/chat/completions \
  -H "Authorization: Bearer <YOUR_VLLM_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen3.8-27B-NVFP4",
    "messages": [{"role": "user", "content": "写一首关于秋天的短诗"}],
    "max_tokens": 512,
    "stream": true
  }'
```

### 3. Python（OpenAI SDK）

```python
from openai import OpenAI

client = OpenAI(
    base_url="https://<LLM_GATEWAY_DOMAIN>/api/qwen3.8-27B/v4",
    api_key="<YOUR_VLLM_API_KEY>",
)

resp = client.chat.completions.create(
    model="Qwen3.8-27B-NVFP4",
    messages=[{"role": "user", "content": "17 * 23 等于多少？"}],
    max_tokens=1024,          # 注意：模型会先 reasoning，预算给太小会拿不到 content
    temperature=0.6,
)
print(resp.choices[0].message.content)
```

### 4. 图片理解（多模态）

```python
import base64
from openai import OpenAI

client = OpenAI(base_url="https://<LLM_GATEWAY_DOMAIN>/api/qwen3.8-27B/v4",
                api_key="<YOUR_VLLM_API_KEY>")

with open("photo.jpg", "rb") as f:
    b64 = base64.b64encode(f.read()).decode()

resp = client.chat.completions.create(
    model="Qwen3.8-27B-NVFP4",
    messages=[{"role": "user", "content": [
        {"type": "image_url",
         "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
        {"type": "text", "text": "这张图里有什么？"},
    ]}],
    max_tokens=1024,
)
print(resp.choices[0].message.content)
```

### 5. 接入第三方客户端（Cherry Studio / NextChat / LobeChat 等）

- API 地址填 `https://<LLM_GATEWAY_DOMAIN>/api/qwen3.8-27B/v4`
- API Key 填私有环境中的 `<YOUR_VLLM_API_KEY>`
- 模型 ID 填 `Qwen3.8-27B-NVFP4`
- 上下文长度可填 `262144`

> 该 vLLM 节点的 `generation_config.json` 默认 `temperature=1.0`；客户端应显式传 `temperature=0.6~0.7`。
> 思考档位：`off/none` 关闭，`low/minimal` 简短思考，`medium` 默认，`high/xhigh/max` 深度思考；
> 关闭思考可传 `chat_template_kwargs: {"enable_thinking": false}`，否则正文可能为空、推理内容在 `message.reasoning`。

## 四、验收结果（实测）

| 检查项 | 结果 |
|---|---|
| 无 Key 访问 `/v1/models` | `401` ✅ |
| 错误 Key 访问 | `401` ✅ |
| 正确 Key `/v1/models` | `200`，返回 `Qwen3.8-27B-NVFP4`，max_model_len=262144 ✅ |
| 非流式 chat | `200`，17×23 答对（391），83.4 tok/s ✅ |
| 流式 SSE | `200`，chunk 正常、文本完整 ✅ |
| `/v1/completions`（legacy） | `200` ✅ |
| 图片理解 | `200`，正确识别蓝色正方形 + 橙色圆形 ✅ |
| 扫描器噪音路径 `/`、`/.env`、`/wp-login.php` | `403`，不打后端 ✅ |
| DFlash2 投机解码 | accept_len=6.27，acceptance_rate=0.753 ✅ |
| TLS 证书 | Let's Encrypt，`CN=<LLM_GATEWAY_DOMAIN>` ✅ |

## 五、运维

### GPU 服务器（`<GPU_LAN_IP>`）

```bash
systemctl status vllm-engine      # vLLM 引擎 supervisor（崩溃自动重拉）
systemctl status vllm-gateway     # Bearer 鉴权网关 :8100
systemctl status vllm-tunnel      # 到 ECS 的反向隧道
journalctl -u vllm-engine -f      # 引擎日志
journalctl -u vllm-tunnel -f      # 隧道日志
```

三个服务均已 `enabled`，开机自动拉起。`vllm-engine` 是 supervisor 模式：
启动时若引擎已健康则**直接接管、不重启**（避免 ~10 分钟冷启动），之后每 30 秒探活，
连续 2 次失败才杀进程重拉。

### ECS（`<ECS_PUBLIC_IP>`）

```bash
systemctl status caddy
tail -f /var/log/caddy/gateway.access.log
ss -ltn | grep 8100      # 隧道远端监听
```

### 更换 API Key

```bash
# 在 GPU 服务器上
echo "VLLM_GATEWAY_KEY=<新key>" | sudo tee /home/gpu/.vllm_gateway_env
sudo systemctl restart vllm-gateway
```

## 六、已知限制与注意事项

| 项目 | 说明 |
|---|---|
| **并发** | 当前 profile 为 `dflash2-fp8kv-1x262K`，`--max-num-seqs 1`，**并发数为 1**。并发请求会排队，不是阻断但会变慢。要提升并发需换用 MTP profile（2×229K，并发 2）。 |
| **冷启动** | 引擎重启后需 ~10 分钟（torch.compile + 权重加载），期间 API 返回 502。 |
| **`/v1/embeddings`** | 返回 `404`，当前未启用 embedding 任务。 |
| **单条长请求** | 262K 上下文下单请求解码约 159 tok/s（4K 上下文时约 218 tok/s）。 |
| **公网暴露面** | `/health`、`/ping` 无需鉴权；`/v1/*` 必须带 Key。其余路径被 Caddy 403 拦截。 |
| **隧道单点** | 若 ECS 的 sshd 重启，隧道会在 autossh 探测到后自动重连（约 1–2 分钟）。 |

## 七、故障速查

| 现象 | 排查 |
|---|---|
| `502 Bad Gateway` | ECS 上 `ss -ltn \| grep 8100` 若无监听 → GPU 服务器隧道断了：`systemctl restart vllm-tunnel` |
| `401 Unauthorized` | Key 不对或未带 `Authorization` 头 |
| `403 Forbidden` | 路径不在白名单（`/v1/*`、`/health`、`/ping`、`/docs`） |
| 响应很慢 / 超时 | 检查是否有其他长请求占用（并发为 1，会排队） |
| 引擎反复重启 | `journalctl -u vllm-engine -n 200`；常见原因是显存不足或 KV cache 配置冲突 |

---

## 八、Web 界面（已上线）

浏览器直接打开：**https://<LLM_GATEWAY_DOMAIN>/vllm/**

- 无需填 API Key（Caddy 在 `/vllm/v1/*` 这一层自动注入）
- 支持流式输出、Markdown/代码高亮、折叠显示思考过程
- 支持上传图片（多模态）
- 可调温度 / 最大长度 / 系统提示词，可开关思考
- 多会话保存在浏览器 localStorage，不上传服务器

## 九、两套引擎与端口（8100 / 8101）

### 端口清单

| 位置 | 端口 | 作用 |
|---|---|---|
| 公网（需安全组放行） | **8100** | DFlash2 服务 · 262K 图文 · 并发 1 |
| 公网（需安全组放行） | **8101** | MTP 服务 · 2×229K 文本 · 并发 2 |
| 公网（已放行） | 80 / 443 | 网站 + API + Web UI |
| ECS 内部 | 18100 | DFlash2 隧道远端（sshd） |
| ECS 内部 | 18101 | MTP 隧道远端（sshd） |
| GPU 服务器 | 8000 / 8100 | DFlash2 引擎 / 网关 |
| GPU 服务器 | 8001 / 8101 | MTP 引擎 / 网关 |

### 硬限制：两套引擎不能并存

双 2080 Ti 显存不足以同时容纳两份 27B 权重（当前 DFlash2 已占 20.4GB + 20.5GB，各卡仅剩约 1GB）。
**同一时刻只能跑一个**，切换：

```bash
sudo /home/gpu/switch-profile.sh mtp       # 切到 MTP（2×229K，并发 2）— 8101 可用
sudo /home/gpu/switch-profile.sh dflash2   # 切回 DFlash2（262K 图文）— 8100 可用
sudo /home/gpu/switch-profile.sh status    # 只看状态
```

切换含约 10 分钟冷启动（torch.compile），期间对应端口返回 502。

### 访问方式对照

| 入口 | DFlash2 | MTP |
|---|---|---|
| Web UI | https://<LLM_GATEWAY_DOMAIN>/vllm/ | https://<LLM_GATEWAY_DOMAIN>/mtp/ |
| API（免 Key） | `https://<LLM_GATEWAY_DOMAIN>/vllm/v1` | `https://<LLM_GATEWAY_DOMAIN>/mtp/v1` |
| API（带 Key，443） | `https://<LLM_GATEWAY_DOMAIN>/api/qwen3.8-27B/v4` | — |
| API（带 Key，独立端口） | `https://<LLM_GATEWAY_DOMAIN>:8100/v1` | `https://<LLM_GATEWAY_DOMAIN>:8101/v1` |

前两行（443 路径）**不需要放行任何端口**，现在就能用；后两行需要先在阿里云安全组放行 8100 / 8101。

---

## 十、SSH 远程登录（已开通）

| 项目 | 值 |
|---|---|
| 主机 | `<ECS_PUBLIC_IP>` 或 `<LLM_GATEWAY_DOMAIN>` |
| 端口 | **2222** |
| 用户 | `gpu` |
| 密码 | `<STRONG_SSH_PASSWORD>`（已在正式环境禁用密码登录，仅保留密钥登录） |
| 私钥 | `<YOUR_SSH_PRIVATE_KEY>`（ed25519，仅本地妥善保存，严禁入库） |
| 认证方式 | **推荐仅密钥认证** |

### 用法（示例配置）

| 场景 | 命令 |
|---|---|
| **内网** | `ssh gpu@<GPU_LAN_IP>` |
| **公网 · 密码** | `ssh gpu@<LLM_GATEWAY_DOMAIN>` |
| **公网 · 免密** | `ssh vllm-node` → 走私钥，不输密码 |

`<USER_HOME>\.ssh\config` 示例：

```
Host <LLM_GATEWAY_DOMAIN>
    Port 2222
    User gpu

Host vllm-node
    HostName <LLM_GATEWAY_DOMAIN>
    Port 2222
    User gpu
    IdentityFile <USER_HOME>\.ssh\vllm-node
```

所以在其他机器上用完整命令：

```bash
ssh -p 2222 gpu@<LLM_GATEWAY_DOMAIN>          # 密码
ssh -i <私钥> -p 2222 gpu@<LLM_GATEWAY_DOMAIN> # 密钥
```

Windows 上**没有 `chmod`**，如果用私钥时提示权限太开放：

```powershell
icacls "$env:USERPROFILE\.ssh\vllm-node" /inheritance:r
icacls "$env:USERPROFILE\.ssh\vllm-node" /grant:r "$env:USERNAME:(R)"
```

### 服务拆分（公网与内网是两套 sshd）

| 实例 | 端口 | 认证 | 配置文件 |
|---|---|---|---|
| 主 sshd | `0.0.0.0:22` | 密码 + 密钥（内网直连，和以前一样） | `/etc/ssh/sshd_config` |
| 公网 sshd | `127.0.0.1:2222` | 密码 + 密钥（经 ECS 转发） | `/etc/ssh/sshd_public_config` |

隧道指向的是 2222 那个实例，所以公网走哪套认证可以单独调，不影响内网。

### 公网开密码的安全防护

密码认证暴露在公网会被扫描器撞库，已加：

- ECS 侧 iptables 限速：单 IP 60 秒内新建连接 > 8 次丢弃，并发连接 > 5 丢弃
  （`/usr/local/bin/ssh2222-limit.sh`，开机自动恢复）
- `PermitRootLogin prohibit-password`：root 不能密码登录
- `AllowUsers gpu`：只此一个账号
- `MaxAuthTries 4`

**强烈建议禁用密码或使用高强度随机密码**：

```bash
passwd
# 建议 16 位以上，字母数字符号混合，别用生日/姓名/常见词
```

改完后内网登录也用新密码，两边是同一个账号。

### VSCode / Cursor Remote SSH

`<USER_HOME>\.ssh\config` 示例：

```
Host vllm-node
    HostName <LLM_GATEWAY_DOMAIN>
    Port 2222
    User gpu
    IdentityFile <USER_HOME>\.ssh\vllm-node
    ServerAliveInterval 60
```

Remote SSH 里直接选 `vllm-node` 这个 Host 即可。

### 从别的地方连

核心三要素，任何客户端都只需要这三个：

| 项 | 值 |
|---|---|
| 主机 | `<LLM_GATEWAY_DOMAIN>`（或 `<ECS_PUBLIC_IP>`） |
| 端口 | `2222` |
| 用户 | `gpu` |
| 凭证 | 私钥 `<YOUR_SSH_PRIVATE_KEY>`（仅本地保存） |

**这台 Windows 电脑**：配好 `.ssh/config` 后直接 `ssh vllm-node`。

**另一台 Windows（PowerShell 自带 OpenSSH）**：

```powershell
# 1. 把私钥放到 .ssh 目录
Copy-Item <私钥路径> "$env:USERPROFILE\.ssh\vllm-node"
# 2. 收紧权限（Windows 没有 chmod）
icacls "$env:USERPROFILE\.ssh\vllm-node" /inheritance:r
icacls "$env:USERPROFILE\.ssh\vllm-node" /grant:r "$env:USERNAME:(R)"
# 3. 连
ssh -i "$env:USERPROFILE\.ssh\vllm-node" -p 2222 gpu@<LLM_GATEWAY_DOMAIN>
```

**Mac / Linux**：

```bash
chmod 600 ~/.ssh/vllm-node
ssh -i ~/.ssh/vllm-node -p 2222 gpu@<LLM_GATEWAY_DOMAIN>
```

**手机（Termius / JuiceSSH / ServerCat）**：
新建主机填 `<LLM_GATEWAY_DOMAIN>`、端口 `2222`、用户名 `gpu`，认证方式选 **Key / 私钥**，把私钥文件的**文本内容**整段粘贴进去（包含 `-----BEGIN OPENSSH PRIVATE KEY-----` 和结尾那行）。

**传文件**：

```bash
# 上传
scp -P 2222 -i ~/.ssh/vllm-node myfile gpu@<LLM_GATEWAY_DOMAIN>:/home/gpu/
# 下载
scp -P 2222 -i ~/.ssh/vllm-node gpu@<LLM_GATEWAY_DOMAIN>:/home/gpu/result.txt .
# 整个目录（rsync）
rsync -avz -e "ssh -p 2222 -i ~/.ssh/vllm-node" ./data/ gpu@<LLM_GATEWAY_DOMAIN>:/home/gpu/data/
```

注意 `scp` 是大写 `-P`，`ssh` 是小写 `-p`，容易搞混。

### 换设备时怎么带私钥

私钥是**唯一凭证**，换设备必须把它带过去。建议：

- 用 U 盘或你的私人网盘，别通过微信/QQ/邮件明文发
- 到新设备上后立刻按上面收紧权限
- 手机上建议直接从电脑复制私钥的**文本内容**，而不是截图

### 常用运维命令

```bash
sudo systemctl status vllm-engine      # 引擎（DFlash2）
sudo journalctl -u vllm-engine -f      # 实时看引擎日志
nvidia-smi                              # 看显卡
sudo /home/gpu/switch-profile.sh status # 看当前跑的是哪套引擎
sudo /home/gpu/switch-profile.sh mtp    # 切到 MTP（约 10-15 分钟）
```

### 链路

```
你的电脑 --(SSH/2222)--> ECS 0.0.0.0:2222
                             ↑ 反向隧道（GPU 服务器主动拨出）
                        GPU 服务器 127.0.0.1:22
```

GPU 服务器不需要公网 IP，也不用在家里的路由器开端口。

### 已做的安全加固

| 项 | 值 |
|---|---|
| `PasswordAuthentication` | **no**（密码登录已禁） |
| `PubkeyAuthentication` | yes |
| `PermitRootLogin` | prohibit-password |
| `AllowUsers` | gpu（仅此一个账号） |
| `MaxAuthTries` | 3 |
| `LoginGraceTime` | 30s |

实测确认：密码登录和 root 登录都返回 `Permission denied (publickey)`。

配置文件：`/etc/ssh/sshd_config.d/00-public-access.conf`
（注意必须叫 `00-` 开头——sshd 取**第一个**生效值，同目录的 `50-cloud-init.conf` 里写了 `PasswordAuthentication yes`，编号比它小才能盖住。）

### 需要放行的端口

**TCP 2222** 一个即可。

### 私钥丢了怎么办

私钥是唯一凭证。万一丢失，用服务器本地的显示器和键盘直接登录，然后：

```bash
ssh-keygen -t ed25519 -f ~/.ssh/recovery
cat ~/.ssh/recovery.pub >> ~/.ssh/authorized_keys
```

就能重新拿到访问权。
