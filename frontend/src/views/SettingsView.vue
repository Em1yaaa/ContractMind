<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Cpu, Database, ScanLine, ScanEye, RefreshCw, Play, LockKeyhole, ExternalLink } from 'lucide-vue-next'
import { api, backendDocsUrl, errorMessage } from '../api/client'
import { useSystemStore } from '../stores/system'
import { useAuthStore } from '../stores/auth'
import StatusBadge from '../components/StatusBadge.vue'
import StatePanel from '../components/StatePanel.vue'
import ModelSwitcher from '../components/ModelSwitcher.vue'
const system = useSystemStore(),
  auth = useAuthStore(),
  testing = ref(''),
  testOutput = ref(''),
  testError = ref(''),
  calls = ref<
    {
      id: number
      provider: string
      model: string
      prompt_name: string
      prompt_version: string
      duration: number
      status: string
      error_code: string | null
    }[]
  >([])
const ocrNames: Record<string, string> = {
  paddle: 'PaddleOCR',
  rapid: 'RapidOCR',
  tesseract: 'Tesseract OCR',
  none: '未启用',
}
async function test(name: string) {
  testing.value = name
  testError.value = ''
  testOutput.value = ''
  try {
    const { data } = await api.post(`/${name}/test`)
    testOutput.value = JSON.stringify(data, null, 2)
    await system.refresh()
    await logs()
  } catch (e) {
    testError.value = errorMessage(e)
  } finally {
    testing.value = ''
  }
}
async function logs() {
  if (auth.isAdmin) {
    try {
      calls.value = (await api.get('/system/llm-calls')).data
    } catch {
      /* Status panel remains useful without call history. */
    }
  }
}
onMounted(() => {
  void system.refresh()
  void logs()
})
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <span class="eyebrow">CONFIGURATION & HEALTH</span>
        <h1>系统设置</h1>
        <p>查看模型能力与运行状态，快速检查演示环境。</p>
      </div>
      <el-button :loading="system.loading" @click="system.refresh">
        <RefreshCw :size="16" />
        刷新状态
      </el-button>
    </div>
    <StatePanel :loading="system.loading && !system.status" :error="system.error" @retry="system.refresh">
      <template v-if="system.status">
        <div class="settings-grid">
          <section class="panel model-settings">
            <div class="section-heading">
              <h3>
                <Cpu :size="20" />
                文本审核模型
              </h3>
              <StatusBadge :status="system.status.llm.status" />
            </div>
            <ModelSwitcher />
            <dl class="settings-list">
              <div>
                <dt>当前 Provider</dt>
                <dd>
                  <span class="tag-outline">{{ system.status.settings.provider }}</span>
                </dd>
              </div>
              <div>
                <dt>模型</dt>
                <dd>{{ system.status.settings.model || '尚未配置型号' }}</dd>
              </div>
              <div>
                <dt>Base URL</dt>
                <dd class="text-wrap">{{ system.status.settings.base_url }}</dd>
              </div>
              <div>
                <dt>API Key</dt>
                <dd>
                  <LockKeyhole :size="13" />
                  {{ system.status.settings.api_key_configured ? '已配置，密钥不在页面显示' : '未配置' }}
                </dd>
              </div>
              <div>
                <dt>Mock 降级</dt>
                <dd>{{ system.status.settings.mock_fallback ? '允许（失败时明确提示）' : '关闭' }}</dd>
              </div>
              <div>
                <dt>上下文长度</dt>
                <dd>{{ system.status.llm.capabilities.context_length.toLocaleString() }} tokens</dd>
              </div>
            </dl>
            <div class="capability-tags">
              <span :class="{ enabled: system.status.llm.capabilities.supports_json }">结构化 JSON</span>
              <span :class="{ enabled: system.status.llm.capabilities.supports_vision }">视觉能力</span>
              <span :class="{ enabled: system.status.llm.capabilities.supports_streaming }">
                Streaming 能力
              </span>
            </div>
            <p class="settings-help">{{ system.status.llm.detail }}</p>
            <el-button
              v-if="auth.isAdmin"
              type="primary"
              plain
              :loading="testing === 'llm'"
              :disabled="!!testing && testing !== 'llm'"
              @click="test('llm')"
            >
              <Play :size="14" />
              测试文本模型
            </el-button>
          </section>
          <div class="settings-services">
            <section class="panel">
              <div class="section-heading">
                <h3>
                  <Database :size="18" />
                  数据库
                </h3>
                <StatusBadge :status="system.status.database.status" />
              </div>
              <p>
                {{
                  system.status.database.engine === 'sqlite' ? 'SQLite · 开发降级模式' : 'MySQL · 正式数据库'
                }}
              </p>
              <el-button
                v-if="auth.isAdmin"
                text
                type="primary"
                :loading="testing === 'database'"
                :disabled="!!testing && testing !== 'database'"
                @click="test('database')"
              >
                测试数据库连接
                <Play :size="13" />
              </el-button>
            </section>
            <section class="panel">
              <div class="section-heading">
                <h3>
                  <ScanLine :size="18" />
                  OCR 文字识别
                </h3>
                <StatusBadge
                  :status="system.status.ocr.status"
                  :label="system.status.ocr.status === 'READY' && !system.status.ocr.fallback ? '已就绪' : undefined"
                />
              </div>
              <p>
                当前引擎
                {{ ocrNames[system.status.ocr.active || system.status.ocr.configured] || system.status.ocr.active || '不可用'
                }}{{ system.status.ocr.fallback ? ' · 已降级' : '' }}
              </p>
              <el-button
                v-if="auth.isAdmin"
                text
                type="primary"
                :loading="testing === 'ocr'"
                :disabled="!!testing && testing !== 'ocr'"
                @click="test('ocr')"
              >
                使用合成扫描件测试
                <Play :size="13" />
              </el-button>
            </section>
            <section class="panel">
              <div class="section-heading">
                <h3>
                  <ScanEye :size="18" />
                  视觉辅助检查
                </h3>
                <StatusBadge
                  :status="system.status.vision.status"
                  :label="
                    system.status.vision.status === 'READY'
                      ? system.status.vision.vlm === 'READY'
                        ? '增强能力可用'
                        : '基础能力可用'
                      : undefined
                  "
                />
              </div>
              <p>{{ system.status.vision.detail }}</p>
              <el-button
                v-if="auth.isAdmin"
                text
                type="primary"
                :loading="testing === 'vision'"
                :disabled="!!testing && testing !== 'vision'"
                @click="test('vision')"
              >
                测试视觉模型
                <Play :size="13" />
              </el-button>
            </section>
          </div>
        </div>
        <section v-if="testOutput || testError" class="panel test-result">
          <div class="section-heading"><h3>实际测试结果</h3></div>
          <p v-if="testError" class="error-text" role="alert">{{ testError }}</p>
          <pre v-else>{{ testOutput }}</pre>
        </section>
        <section class="panel configuration-guide">
          <div class="section-heading">
            <h3>切换审核引擎</h3>
            <a :href="backendDocsUrl" target="_blank" rel="noopener" class="text-link">
              API 文档
              <ExternalLink :size="13" />
            </a>
          </div>
          <p>使用上方模型选择器即可切换，无需重启。连接参数由管理员在后端环境中配置；修改连接参数后需要重启后端。</p>
          <div class="configuration-options">
            <div>
              <h4>Mock 离线演示</h4>
              <pre>LLM_PROVIDER=mock</pre>
              <p>完全离线，可运行全部文本演示流程。</p>
            </div>
            <div>
              <h4>Qwen API</h4>
              <pre>
LLM_PROVIDER=qwen
QWEN_MODEL=你的模型名称
QWEN_API_KEY=你的密钥</pre>
              <p>测试按钮将实际调用所配置模型。</p>
            </div>
            <div>
              <h4>本地模型</h4>
              <pre>
LLM_PROVIDER=local
LOCAL_LLM_BASE_URL=你的模型服务地址/v1
LOCAL_LLM_MODEL=本地模型名称</pre>
              <p>支持 OpenAI Compatible 接口。公网模型服务需要配置后端 API Key；此选择不改变 OCR 或视觉检查设置。</p>
            </div>
          </div>
        </section>
        <section v-if="auth.isAdmin" class="panel call-history">
          <div class="section-heading">
            <h3>最近模型调用</h3>
            <span class="muted">仅记录调用元数据，不记录合同全文或密钥</span>
          </div>
          <el-table :data="calls.slice(0, 15)">
            <el-table-column label="Provider / 模型" min-width="200">
              <template #default="{ row }">{{ row.provider }} / {{ row.model }}</template>
            </el-table-column>
            <el-table-column label="Prompt" prop="prompt_name" min-width="180" />
            <el-table-column label="版本" prop="prompt_version" width="75" />
            <el-table-column label="耗时" width="95">
              <template #default="{ row }">{{ row.duration.toFixed(3) }}s</template>
            </el-table-column>
            <el-table-column label="状态" width="110">
              <template #default="{ row }"><StatusBadge :status="row.status" /></template>
            </el-table-column>
            <el-table-column label="错误码" prop="error_code" min-width="140" />
          </el-table>
        </section>
      </template>
    </StatePanel>
  </div>
</template>
