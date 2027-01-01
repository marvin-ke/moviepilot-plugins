<template>
  <div class="ndrp-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="ndrp-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ndrp-header-bar">
        <div class="ndrp-header-brand">
          <div class="ndrp-brand-badge">FM</div>
          <div>
            <div class="ndrp-eyebrow">NAVIDROME RADIO PRO · CONFIG</div>
            <div class="ndrp-header-title">Navidrome电台源Pro - 插件配置</div>
          </div>
        </div>
        <div class="d-flex align-center ga-2">
          <v-btn
            icon="mdi-close"
            size="small"
            variant="text"
            aria-label="关闭"
            @click="emit('close')"
          />
        </div>
      </div>

      <!-- 主内容区 -->
      <div class="ndrp-main-pane">
        <div class="ndrp-card mb-3">
          <div class="ndrp-section-title mb-3">基础设置与定时周期</div>
          <div class="ndrp-switch-box mb-3">
            <div>
              <strong>启用插件</strong>
              <span>开启后按 Cron 定时同步公开电台到 Navidrome</span>
            </div>
            <v-switch v-model="draft.enabled" color="primary" hide-details />
          </div>

          <div class="ndrp-grid-2">
            <v-select
              v-model="draft.navidrome_server"
              :items="serverOptions"
              item-title="title"
              item-value="value"
              label="Navidrome 服务器（必选）"
              placeholder="从 MP 媒体服务器中选择"
              variant="outlined"
              density="compact"
              hide-details
            />
            <v-text-field
              v-model="draft.cron"
              label="定时同步 Cron"
              placeholder="0 3 * * *"
              hint="默认每天凌晨 03:00 执行"
              persistent-hint
              variant="outlined"
              density="compact"
            />
          </div>
        </div>

        <div class="ndrp-card mb-3">
          <div class="ndrp-section-title mb-3">电台源与管理员凭据</div>
          <v-select
            v-model="draft.enable_sources"
            :items="sourceOptions"
            item-title="title"
            item-value="value"
            label="启用的电台源（必选，可多选）"
            multiple
            chips
            closable-chips
            variant="outlined"
            density="compact"
            class="mb-3"
          />

          <div class="ndrp-grid-2">
            <v-text-field
              v-model="draft.navidrome_username"
              label="Navidrome 管理员用户（可选）"
              placeholder="留空则沿用 MP 媒体服务器账号"
              variant="outlined"
              density="compact"
              hide-details
            />
            <v-text-field
              v-model="draft.navidrome_password"
              :type="showPwd ? 'text' : 'password'"
              label="Navidrome 密码（可选）"
              placeholder="填写上方用户名时必填"
              variant="outlined"
              density="compact"
              hide-details
              :append-inner-icon="showPwd ? 'mdi-eye-off-outline' : 'mdi-eye-outline'"
              @click:append-inner="showPwd = !showPwd"
            />
          </div>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="ndrp-footer-bar">
        <v-btn
          variant="tonal"
          color="secondary"
          prepend-icon="mdi-radio-tower"
          @click="emit('switch')"
        >
          电台看板
        </v-btn>
        <div class="d-flex align-center ga-2">
          <v-btn variant="text" @click="emit('close')">取消</v-btn>
          <v-btn color="primary" variant="elevated" prepend-icon="mdi-content-save-outline" @click="saveConfig">
            保存配置
          </v-btn>
        </div>
      </div>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'

const props = defineProps({
  api: { type: Object, required: true },
  initialConfig: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['close', 'save', 'switch'])

const showPwd = ref(false)
const serverOptions = ref([])
const sourceOptions = ref([
  { title: '央广网', value: 'cnr' },
  { title: '云听', value: 'radiocn' },
  { title: '喜马拉雅', value: 'xmly' },
])

const draft = reactive({
  enabled: false,
  navidrome_server: '',
  navidrome_username: '',
  navidrome_password: '',
  cron: '0 3 * * *',
  enable_sources: [],
})

function applyInitial(cfg) {
  if (!cfg || typeof cfg !== 'object') return
  draft.enabled = Boolean(cfg.enabled ?? false)
  draft.navidrome_server = String(cfg.navidrome_server || '')
  draft.navidrome_username = String(cfg.navidrome_username || '')
  draft.navidrome_password = String(cfg.navidrome_password || '')
  draft.cron = String(cfg.cron || '0 3 * * *')
  draft.enable_sources = Array.isArray(cfg.enable_sources) ? [...cfg.enable_sources] : []
}

watch(() => props.initialConfig, applyInitial, { immediate: true, deep: true })

async function loadOptions() {
  try {
    const res = await props.api.get('plugin/NavidromeRadioPro/status')
    if (res?.success && res.data) {
      if (Array.isArray(res.data.servers)) serverOptions.value = res.data.servers
      if (Array.isArray(res.data.sources) && res.data.sources.length) {
        sourceOptions.value = res.data.sources
      }
    }
  } catch (_) {
    // 忽略加载失败，保留默认选项
  }
}

function saveConfig() {
  emit('save', {
    enabled: Boolean(draft.enabled),
    navidrome_server: String(draft.navidrome_server || '').trim(),
    navidrome_username: String(draft.navidrome_username || '').trim(),
    navidrome_password: String(draft.navidrome_password || ''),
    cron: String(draft.cron || '0 3 * * *').trim() || '0 3 * * *',
    enable_sources: Array.isArray(draft.enable_sources) ? [...draft.enable_sources] : [],
  })
}

onMounted(loadOptions)
</script>

<style scoped>
.ndrp-shell {
  --ndrp-bg: #f8fafc;
  --ndrp-surface: #ffffff;
  --ndrp-surface-2: #f1f5f9;
  --ndrp-border: #e2e8f0;
  --ndrp-border-strong: #cbd5e1;
  --ndrp-text: #0f172a;
  --ndrp-muted: #475569;
  --ndrp-primary: #0284c7;
  --ndrp-accent: #16a34a;
  --ndrp-font-sans: 'IBM Plex Sans', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, -apple-system, sans-serif;
  --ndrp-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  background: var(--ndrp-bg);
  color: var(--ndrp-text);
  font-family: var(--ndrp-font-sans);
  border: 1px solid var(--ndrp-border);
  border-radius: 14px;
  padding: 16px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  width: 100%;
  box-sizing: border-box;
}

.ndrp-shell[data-theme='dark'] {
  --ndrp-bg: #0f172a;
  --ndrp-surface: #1b2336;
  --ndrp-surface-2: #243047;
  --ndrp-border: #2e3b55;
  --ndrp-border-strong: #475569;
  --ndrp-text: #f8fafc;
  --ndrp-muted: #94a3b8;
  --ndrp-primary: #38bdf8;
  --ndrp-accent: #22c55e;
}

.ndrp-theme-provider { background: transparent; width: 100%; }

.ndrp-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-bottom: 12px;
  border-radius: 10px;
  background: var(--ndrp-surface);
  border: 1px solid var(--ndrp-border);
}

.ndrp-header-brand { display: flex; align-items: center; gap: 12px; }

.ndrp-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--ndrp-font-mono);
  font-weight: 700;
  font-size: 12px;
  color: var(--ndrp-primary);
  background: var(--ndrp-surface-2);
  border: 1px solid var(--ndrp-border-strong);
}

.ndrp-eyebrow {
  font-family: var(--ndrp-font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--ndrp-muted);
}

.ndrp-header-title { font-size: 15px; font-weight: 600; color: var(--ndrp-text); }

.ndrp-main-pane {
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--ndrp-border);
  background: var(--ndrp-surface);
  overflow-y: auto;
  max-height: 74vh;
}

.ndrp-card {
  background: var(--ndrp-bg);
  border: 1px solid var(--ndrp-border);
  border-radius: 10px;
  padding: 14px 16px;
}

.ndrp-section-title { font-size: 14px; font-weight: 600; color: var(--ndrp-text); }

.ndrp-switch-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--ndrp-surface-2);
  border: 1px solid var(--ndrp-border);
}

.ndrp-switch-box strong { display: block; font-size: 13px; color: var(--ndrp-text); }
.ndrp-switch-box span { display: block; font-size: 11.5px; color: var(--ndrp-muted); margin-top: 2px; }
.ndrp-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }

.ndrp-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 12px;
  padding: 10px 16px;
  border-radius: 10px;
  background: var(--ndrp-surface);
  border: 1px solid var(--ndrp-border);
}

@media (prefers-reduced-motion: reduce) {
  .ndrp-shell * { transition: none !important; }
}
</style>
