<template>
  <div ref="rootRef" class="dc-page-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="dc-theme-provider">
    <div class="dc-page-header">
      <div class="dc-header-brand">
        <div class="dc-brand-badge" aria-hidden="true">
          <v-icon icon="mdi-tag-multiple-outline" size="18" />
        </div>
        <div>
          <div class="dc-eyebrow">DOWNLOADER CLASSIFIER · STATUS</div>
          <div class="dc-page-title">下载器分类与标签 · 运行数据</div>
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
      <span class="text-body-2 text-medium-emphasis">正在读取下载器分类与标签数据…</span>
    </div>

    <v-alert v-else-if="loadError" type="error" variant="tonal" class="mb-4">
      {{ loadError }}
    </v-alert>

    <div v-else class="dc-page-body">
      <template v-for="(node, idx) in pageNodes" :key="idx">
        <SchemaNode :node="node" :form="dummyForm" :api="props.api" />
      </template>
    </div>

    <div class="dc-page-footer">
      <v-btn
        color="info"
        variant="tonal"
        prepend-icon="mdi-refresh"
        :loading="loading"
        @click="fetchPage"
      >
        刷新
      </v-btn>
      <div class="d-flex align-center ga-3">
        <v-btn variant="text" @click="emit('close')">关闭</v-btn>
        <v-btn
          color="primary"
          variant="elevated"
          prepend-icon="mdi-cog-outline"
          @click="emit('switch')"
        >
          设置
        </v-btn>
      </div>
    </div>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import SchemaNode from './SchemaNode.vue'

const props = defineProps({
  api: { type: Object, required: true },
})
const emit = defineEmits(['close', 'switch'])

const rootRef = ref(null)
const loading = ref(true)
const loadError = ref('')
const pageNodes = ref([])
const dummyForm = reactive({})

const themeOverride = ref(null)
const hostTheme = ref('dark')
const theme = computed(() => themeOverride.value ?? hostTheme.value)
let themeObserver = null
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

async function fetchPage() {
  loading.value = true
  loadError.value = ''
  try {
    const res = await props.api.get('plugin/DownloaderClassifier/page_schema')
    if (!res?.success) throw new Error(res?.message || '读取统计页面失败')
    pageNodes.value = Array.isArray(res.content) ? res.content : []
  } catch (err) {
    loadError.value = err?.message || '加载数据页面失败，请检查日志。'
  } finally {
    loading.value = false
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
  void fetchPage()
})

onBeforeUnmount(() => {
  themeObserver?.disconnect()
  restoreHostDialog()
})
</script>

<style scoped>
.dc-page-shell {
  --dc-bg: #f8fafc;
  --dc-surface: #ffffff;
  --dc-surface-2: #f1f5f9;
  --dc-border: #e2e8f0;
  --dc-border-strong: #cbd5e1;
  --dc-text: #0f172a;
  --dc-text-muted: #475569;
  --dc-primary: #0284c7;
  --dc-accent: #16a34a;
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

.dc-page-shell[data-theme='dark'] {
  --dc-bg: #0f172a;
  --dc-surface: #1b2336;
  --dc-surface-2: #243047;
  --dc-border: #2e3b55;
  --dc-border-strong: #475569;
  --dc-text: #f8fafc;
  --dc-text-muted: #94a3b8;
  --dc-primary: #38bdf8;
  --dc-accent: #22c55e;
}

.dc-page-header,
.dc-page-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  border-radius: 10px;
  border: 1px solid var(--dc-border);
  background: var(--dc-surface);
  transition: border-color 180ms ease, background-color 180ms ease;
}

.dc-page-header { margin-bottom: 12px; }
.dc-page-footer { margin-top: 12px; }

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

.dc-page-title {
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

.dc-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.dc-page-body {
  height: auto;
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--dc-border);
  background: var(--dc-surface);
  scrollbar-width: thin;
  scrollbar-color: var(--dc-border-strong) transparent;
}

.dc-page-body :deep(.v-card) {
  background: var(--dc-bg) !important;
  color: var(--dc-text) !important;
  border: 1px solid var(--dc-border) !important;
  border-radius: 8px !important;
  box-shadow: none !important;
  transition: border-color 180ms ease;
}

.dc-page-body :deep(.v-card:hover) {
  border-color: var(--dc-border-strong) !important;
}

.dc-page-body :deep(.v-table) {
  background: transparent !important;
  color: var(--dc-text) !important;
  font-variant-numeric: tabular-nums;
}

.dc-page-body :deep(.v-table > .v-table__wrapper > table) {
  width: 100%;
  table-layout: auto;
  border-collapse: separate;
  border-spacing: 0;
}

.dc-page-body :deep(.v-table thead th) {
  font-family: var(--dc-font-mono);
  font-size: 11px !important;
  font-weight: 600 !important;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--dc-text-muted) !important;
  background: var(--dc-surface-2) !important;
  border-bottom: 1px solid var(--dc-border-strong) !important;
  position: sticky;
  top: 0;
  z-index: 2;
}

.dc-page-body :deep(.v-table tbody tr) {
  transition: background-color 140ms ease;
}

.dc-page-body :deep(.v-table tbody tr:hover td) {
  background: var(--dc-surface-2) !important;
}

.dc-page-body :deep(.v-table tbody td) {
  font-size: 13px;
  color: var(--dc-text) !important;
  border-bottom: 1px solid var(--dc-border) !important;
}

.dc-page-body :deep(.v-chip) {
  font-family: var(--dc-font-mono);
  font-weight: 500;
  letter-spacing: 0.01em;
}

.dc-page-body :deep(.dc-col-name) {
  white-space: normal;
  word-break: break-all;
  overflow-wrap: anywhere;
  min-width: 180px;
}

.dc-page-body :deep(.dc-col-detail) {
  white-space: normal;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.dc-page-footer :deep(.v-btn) {
  cursor: pointer;
  letter-spacing: 0.01em;
  transition: background-color 150ms ease, border-color 150ms ease;
}

@media (max-width: 768px) {
  .dc-page-shell { padding: 10px; }
  .dc-page-header,
  .dc-page-footer { padding: 10px 12px; flex-wrap: wrap; gap: 8px; }
  .dc-page-body { padding: 10px; }
}

@media (prefers-reduced-motion: reduce) {
  .dc-page-header,
  .dc-page-footer,
  .dc-icon-btn,
  .dc-page-body :deep(.v-card),
  .dc-page-body :deep(.v-table tbody tr),
  .dc-page-footer :deep(.v-btn) {
    transition: none !important;
  }
}
</style>
