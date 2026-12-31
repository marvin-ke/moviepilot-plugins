<template>
  <div ref="rootRef" class="dc-config-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="dc-theme-provider">
    <div class="dc-header-bar">
      <div class="dc-header-brand">
        <div class="dc-brand-badge" aria-hidden="true">
          <v-icon icon="mdi-tag-multiple-outline" size="18" />
        </div>
        <div>
          <div class="dc-eyebrow">DOWNLOADER CLASSIFIER · CONFIG</div>
          <div class="dc-header-title">下载器分类与标签</div>
        </div>
      </div>
      <div class="d-flex align-center ga-1">
        <v-btn
          icon="mdi-close"
          size="small"
          variant="text"
          aria-label="关闭"
          class="dc-icon-btn"
          @click="emit('close')"
        />
      </div>
    </div>

    <div v-if="loading" class="d-flex align-center justify-center py-12">
      <v-progress-circular indeterminate color="primary" size="28" class="me-3" />
      <span class="text-body-2 text-medium-emphasis">正在加载配置界面…</span>
    </div>

    <v-alert v-else-if="loadError" type="error" variant="tonal" class="mb-4">
      {{ loadError }}
    </v-alert>

    <div v-else class="dc-main-pane">
      <template v-for="(node, idx) in formNodes" :key="idx">
        <SchemaNode :node="node" :form="form" :api="props.api" />
      </template>
    </div>

    <div class="dc-footer-bar">
      <div class="d-flex align-center ga-3">
        <v-btn
          color="info"
          variant="tonal"
          prepend-icon="mdi-database-eye-outline"
          @click="emit('switch')"
        >
          查看数据
        </v-btn>
        <span v-if="saveNotice" class="dc-save-notice" :class="{ 'is-error': saveNoticeError }">
          {{ saveNotice }}
        </span>
      </div>

      <div class="d-flex align-center ga-3">
        <v-btn variant="text" @click="emit('close')">关闭</v-btn>
        <v-btn
          color="primary"
          variant="elevated"
          prepend-icon="mdi-content-save"
          :loading="saving"
          :disabled="loading || Boolean(loadError)"
          @click="saveConfig"
        >
          保存
        </v-btn>
      </div>
    </div>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import SchemaNode from './SchemaNode.vue'

const props = defineProps({
  api: { type: Object, required: true },
  initialConfig: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['close', 'save', 'switch'])

const rootRef = ref(null)
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const saveNotice = ref('')
const saveNoticeError = ref(false)
const formNodes = ref([])
const form = reactive({})

const themeOverride = ref(null)
const hostTheme = ref('dark')
const theme = computed(() => themeOverride.value ?? hostTheme.value)
let themeObserver = null
let noticeTimer = null
let dialogContentEl = null
let prevMaxWidth = ''
let prevWidth = ''

function detectTheme() {
  if (typeof document === 'undefined') return 'dark'
  const root = document.documentElement
  const shellTheme = root.dataset?.mpShellTheme
  if (shellTheme === 'light' || shellTheme === 'dark') return shellTheme
  if (document.body?.classList?.contains('v-theme--light') || root.classList?.contains('v-theme--light')) return 'light'
  if (document.body?.classList?.contains('v-theme--dark') || root.classList?.contains('v-theme--dark')) return 'dark'
  return window?.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content')
  if (!el) return
  dialogContentEl = el
  prevMaxWidth = el.style.maxWidth
  prevWidth = el.style.width
  el.style.maxWidth = '1120px'
  el.style.width = 'min(1120px, 96vw)'
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth
  dialogContentEl.style.width = prevWidth
  dialogContentEl = null
}

async function fetchSchema() {
  loading.value = true
  loadError.value = ''
  try {
    const res = await props.api.get('plugin/DownloaderClassifier/form_schema')
    if (!res?.success) throw new Error(res?.message || '读取插件配置失败')
    formNodes.value = Array.isArray(res.content) ? res.content : []
    Object.assign(form, res.defaults || {}, res.config || {}, props.initialConfig || {})
  } catch (err) {
    loadError.value = err?.message || '加载插件配置失败，请检查日志。'
  } finally {
    loading.value = false
  }
}

watch(() => props.initialConfig, (val) => {
  if (val && typeof val === 'object') Object.assign(form, val)
}, { deep: true })

function showSaveNotice(msg, isError = false) {
  saveNotice.value = msg
  saveNoticeError.value = isError
  if (noticeTimer) window.clearTimeout(noticeTimer)
  noticeTimer = window.setTimeout(() => { saveNotice.value = '' }, 3500)
}

async function saveConfig() {
  saving.value = true
  try {
    const payload = { ...form }
    if (typeof props.api?.put === 'function') {
      const res = await props.api.put('plugin/DownloaderClassifier', payload)
      if (res && res.success === false) throw new Error(res.message || '保存失败')
      if ('only_once' in form) form.only_once = false
      showSaveNotice('✓ 已保存设置')
      return
    }
    emit('save', payload)
  } catch (err) {
    showSaveNotice(err?.message || '保存失败', true)
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  hostTheme.value = detectTheme()
  if (typeof MutationObserver !== 'undefined' && typeof document !== 'undefined') {
    themeObserver = new MutationObserver(() => { hostTheme.value = detectTheme() })
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-mp-shell-theme'] })
    if (document.body) themeObserver.observe(document.body, { attributes: true, attributeFilter: ['class'] })
  }
  expandHostDialog()
  void fetchSchema()
})

onBeforeUnmount(() => {
  themeObserver?.disconnect()
  if (noticeTimer) window.clearTimeout(noticeTimer)
  restoreHostDialog()
})
</script>

<style scoped>
.dc-config-shell {
  --dc-bg: #f8fafc;
  --dc-surface: #ffffff;
  --dc-surface-2: #f1f5f9;
  --dc-border: #e2e8f0;
  --dc-border-strong: #cbd5e1;
  --dc-text: #0f172a;
  --dc-text-muted: #475569;
  --dc-primary: #0284c7;
  --dc-accent: #16a34a;
  --dc-danger: #dc2626;
  --dc-font-sans: 'IBM Plex Sans', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, -apple-system, sans-serif;
  --dc-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;

  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px;
  box-sizing: border-box;
  border-radius: 14px;
  font-family: var(--dc-font-sans);
  color: var(--dc-text);
  background: var(--dc-bg);
  border: 1px solid var(--dc-border);
}

.dc-config-shell[data-theme='dark'] {
  --dc-bg: #0f172a;
  --dc-surface: #1b2336;
  --dc-surface-2: #243047;
  --dc-border: #2e3b55;
  --dc-border-strong: #475569;
  --dc-text: #f8fafc;
  --dc-text-muted: #94a3b8;
  --dc-primary: #38bdf8;
  --dc-accent: #22c55e;
  --dc-danger: #ef4444;
}

.dc-header-bar,
.dc-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  border-radius: 10px;
  border: 1px solid var(--dc-border);
  background: var(--dc-surface);
  transition: border-color 180ms ease, background-color 180ms ease;
}

.dc-header-bar { margin-bottom: 12px; }
.dc-footer-bar { margin-top: 12px; }

.dc-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.dc-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: var(--dc-surface-2);
  border: 1px solid var(--dc-border-strong);
  color: var(--dc-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.dc-eyebrow {
  font-family: var(--dc-font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--dc-text-muted);
  line-height: 1.2;
}

.dc-header-title {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--dc-text);
  line-height: 1.35;
}

.dc-icon-btn {
  color: var(--dc-text-muted);
  cursor: pointer;
  transition: color 150ms ease, background-color 150ms ease;
}
.dc-icon-btn:hover { color: var(--dc-text); }
.dc-icon-btn:focus-visible { outline: 2px solid var(--dc-primary); outline-offset: 2px; }

.dc-main-pane {
  height: clamp(460px, 68vh, 740px);
  overflow-y: auto;
  padding: 16px;
  border-radius: 10px;
  border: 1px solid var(--dc-border);
  background: var(--dc-surface);
  scrollbar-width: thin;
  scrollbar-color: var(--dc-border-strong) transparent;
}

.dc-save-notice {
  font-family: var(--dc-font-mono);
  font-size: 12px;
  font-weight: 500;
  color: var(--dc-accent);
}
.dc-save-notice.is-error { color: var(--dc-danger); }

.dc-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.dc-main-pane :deep(.v-expansion-panels) {
  gap: 8px;
}

.dc-main-pane :deep(.v-expansion-panel) {
  border: 1px solid var(--dc-border);
  border-radius: 8px !important;
  overflow: hidden;
  background: var(--dc-bg) !important;
  box-shadow: none !important;
  transition: border-color 180ms ease;
}

.dc-main-pane :deep(.v-expansion-panel:hover) {
  border-color: var(--dc-border-strong);
}

.dc-main-pane :deep(.v-expansion-panel-title) {
  font-size: 13.5px;
  font-weight: 600;
  min-height: 46px !important;
  color: var(--dc-text) !important;
}

.dc-main-pane :deep(.v-card) {
  background: var(--dc-bg) !important;
  border: 1px solid var(--dc-border) !important;
  border-radius: 8px !important;
  box-shadow: none !important;
  color: var(--dc-text) !important;
}

.dc-main-pane :deep(.v-table) {
  background: transparent !important;
  color: var(--dc-text) !important;
  font-variant-numeric: tabular-nums;
}

.dc-main-pane :deep(.v-table th) {
  font-family: var(--dc-font-mono);
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--dc-text-muted) !important;
  border-bottom: 1px solid var(--dc-border-strong) !important;
}

.dc-main-pane :deep(.v-table td) {
  font-size: 13px;
  border-bottom: 1px solid var(--dc-border) !important;
}

.dc-main-pane :deep(.v-field) {
  border-radius: 8px;
}

.dc-main-pane :deep(.v-label),
.dc-main-pane :deep(.v-field__input) {
  color: var(--dc-text) !important;
}

.dc-main-pane :deep(.v-messages__message) {
  color: var(--dc-text-muted) !important;
}

.dc-main-pane :deep(.v-switch .v-label) {
  font-size: 13px;
  opacity: 0.95;
}

.dc-main-pane :deep(.v-btn),
.dc-footer-bar :deep(.v-btn) {
  cursor: pointer;
  letter-spacing: 0.01em;
  transition: transform 150ms ease, background-color 150ms ease, border-color 150ms ease;
}

@media (max-width: 768px) {
  .dc-config-shell { padding: 10px; }
  .dc-header-bar,
  .dc-footer-bar { padding: 10px 12px; flex-wrap: wrap; gap: 8px; }
  .dc-main-pane { padding: 12px; height: clamp(380px, 66vh, 640px); }
}

@media (prefers-reduced-motion: reduce) {
  .dc-header-bar,
  .dc-footer-bar,
  .dc-icon-btn,
  .dc-main-pane :deep(.v-expansion-panel),
  .dc-main-pane :deep(.v-btn),
  .dc-footer-bar :deep(.v-btn) {
    transition: none !important;
  }
}
</style>
