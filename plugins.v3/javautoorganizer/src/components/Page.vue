<template>
  <div ref="rootRef" class="jav-page-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="jav-theme-provider">
    <!-- 顶部标题栏：简洁标题 + 主题切换 + 关闭按钮 -->
    <div class="jav-page-header">
      <div class="jav-header-brand">
        <div class="jav-brand-badge" aria-hidden="true">
          <v-icon icon="mdi-movie-search-outline" size="18" />
        </div>
        <div>
          <div class="jav-eyebrow">JAV AUTO ORGANIZER · STATUS</div>
          <div class="jav-page-title">番号刮削与整理 · 运行数据</div>
        </div>
      </div>
      <div class="d-flex align-center ga-1">
        <v-btn
          icon="mdi-close"
          size="small"
          variant="text"
          aria-label="关闭"
          class="jav-icon-btn"
          @click="emit('close')"
        />
      </div>
    </div>

    <div v-if="loading" class="d-flex align-center justify-center py-12">
      <v-progress-circular indeterminate color="primary" size="28" class="me-3" />
      <span class="text-body-2 text-medium-emphasis">正在读取统计与整理记录…</span>
    </div>

    <v-alert v-else-if="loadError" type="error" variant="tonal" class="mb-4">
      {{ loadError }}
    </v-alert>

    <div v-else class="jav-page-body">
      <template v-for="(node, idx) in pageNodes" :key="idx">
        <SchemaNode :node="node" :form="dummyForm" :api="props.api" />
      </template>
    </div>

    <div class="jav-page-footer">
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
        <v-btn variant="text" @click="emit('close')">
          关闭
        </v-btn>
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

const themeOverride = ref(null)
const hostTheme = ref('dark')
const theme = computed(() => themeOverride.value ?? hostTheme.value)
let themeObserver = null

function detectTheme() {
  if (typeof document === 'undefined') return 'dark'
  const root = document.documentElement
  const shellTheme = root.dataset?.mpShellTheme
  if (shellTheme === 'light' || shellTheme === 'dark') return shellTheme
  if (document.body?.classList?.contains('v-theme--light') || root.classList?.contains('v-theme--light')) return 'light'
  if (document.body?.classList?.contains('v-theme--dark') || root.classList?.contains('v-theme--dark')) return 'dark'
  return window?.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

const props = defineProps({
  api: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['close', 'switch'])

const rootRef = ref(null)
const loading = ref(true)
const loadError = ref('')
const pageNodes = ref([])
const dummyForm = reactive({})

let dialogContentEl = null
let prevMaxWidth = ''
let prevWidth = ''

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content')
  if (!el) return
  dialogContentEl = el
  prevMaxWidth = el.style.maxWidth
  prevWidth = el.style.width
  el.style.maxWidth = 'min(1440px, 95vw)'
  el.style.width = 'min(1440px, 95vw)'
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
    const res = await props.api.get('plugin/JavAutoOrganizer/page_schema')
    if (!res?.success) {
      throw new Error(res?.message || '读取统计页面失败')
    }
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
.jav-page-shell {
  --jav-bg: #f8fafc;
  --jav-surface: #ffffff;
  --jav-surface-2: #f1f5f9;
  --jav-border: #e2e8f0;
  --jav-border-strong: #cbd5e1;
  --jav-text: #0f172a;
  --jav-muted: #475569;
  --jav-primary: #0284c7;
  --jav-accent: #16a34a;
  --jav-font-sans: 'IBM Plex Sans', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, -apple-system, sans-serif;
  --jav-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;

  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px;
  box-sizing: border-box;
  border-radius: 14px;
  font-family: var(--jav-font-sans);
  color: var(--jav-text);
  background: var(--jav-bg);
  border: 1px solid var(--jav-border);
}

.jav-page-shell[data-theme='dark'] {
  --jav-bg: #0f172a;
  --jav-surface: #1b2336;
  --jav-surface-2: #243047;
  --jav-border: #2e3b55;
  --jav-border-strong: #475569;
  --jav-text: #f8fafc;
  --jav-muted: #94a3b8;
  --jav-primary: #38bdf8;
  --jav-accent: #22c55e;
}

.jav-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.jav-page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-bottom: 12px;
  border-radius: 10px;
  border: 1px solid var(--jav-border);
  background: var(--jav-surface);
}

.jav-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.jav-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: var(--jav-surface-2);
  border: 1px solid var(--jav-border-strong);
  color: var(--jav-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.jav-eyebrow {
  font-family: var(--jav-font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--jav-muted);
  line-height: 1.2;
}

.jav-page-title {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--jav-text);
  line-height: 1.35;
}

.jav-icon-btn {
  color: var(--jav-muted);
  cursor: pointer;
  transition: color 150ms ease;
}
.jav-icon-btn:hover { color: var(--jav-text); }
.jav-icon-btn:focus-visible { outline: 2px solid var(--jav-primary); outline-offset: 2px; }

.jav-page-body {
  height: auto;
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--jav-border);
  background: var(--jav-surface);
  scrollbar-width: thin;
  scrollbar-color: var(--jav-border-strong) transparent;
}

.jav-page-body :deep(.v-card) {
  background: var(--jav-bg) !important;
  color: var(--jav-text) !important;
  border: 1px solid var(--jav-border) !important;
  border-radius: 8px !important;
  box-shadow: none !important;
  transition: border-color 180ms ease;
}

.jav-page-body :deep(.v-card:hover) {
  border-color: var(--jav-border-strong) !important;
}

.jav-page-body :deep(.v-table) {
  background: transparent !important;
  color: var(--jav-text) !important;
  font-variant-numeric: tabular-nums;
}

.jav-page-body :deep(.v-table > .v-table__wrapper > table) {
  width: 100%;
  table-layout: auto;
  border-collapse: separate;
  border-spacing: 0;
}

.jav-page-body :deep(.v-table thead th) {
  font-family: var(--jav-font-mono);
  font-size: 11px !important;
  font-weight: 600 !important;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--jav-muted) !important;
  background: var(--jav-surface-2) !important;
  border-bottom: 1px solid var(--jav-border-strong) !important;
  position: sticky;
  top: 0;
  z-index: 2;
}

.jav-page-body :deep(.v-table tbody tr) {
  transition: background-color 140ms ease;
}

.jav-page-body :deep(.v-table tbody tr:hover td) {
  background: var(--jav-surface-2) !important;
}

.jav-page-body :deep(.v-table th),
.jav-page-body :deep(.v-table td) {
  white-space: nowrap;
  padding-left: 10px;
  padding-right: 10px;
}

.jav-page-body :deep(.v-table tbody td) {
  font-size: 13px;
  color: var(--jav-text) !important;
  border-bottom: 1px solid var(--jav-border) !important;
}

.jav-page-body :deep(.jav-col-title) {
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.jav-page-body :deep(.jav-col-path) {
  width: 100%;
  min-width: 0;
  white-space: normal !important;
  word-break: break-all;
  overflow-wrap: anywhere;
}

@media (min-width: 1280px) {
  .jav-page-body :deep(.jav-col-title) {
    max-width: 200px;
  }
}

.jav-page-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-top: 12px;
  border-radius: 10px;
  border: 1px solid var(--jav-border);
  background: var(--jav-surface);
}

.jav-page-footer :deep(.v-btn) {
  cursor: pointer;
}

@media (max-width: 760px) {
  .jav-page-shell { padding: 10px; }
  .jav-page-body { height: auto; max-height: 64vh; padding: 10px; }
}

@media (prefers-reduced-motion: reduce) {
  .jav-icon-btn,
  .jav-page-body :deep(.v-card),
  .jav-page-body :deep(.v-table tbody tr) {
    transition: none !important;
  }
}
</style>
