<template>
  <div ref="rootRef" class="dc-page-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="dc-theme-provider">
    <div class="dc-page-header">
      <div class="dc-header-brand">
        <div class="dc-brand-badge">DC</div>
        <div>
          <div class="dc-eyebrow">DOWNLOADER CLASSIFIER · STATUS</div>
          <div class="dc-page-title">下载器分类与标签 - 运行数据</div>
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
  --dc-primary: #4f6ef7;
  --dc-border: #dbe2f0;
  --dc-glass: rgba(248, 250, 255, 0.72);
  --dc-glass-strong: rgba(243, 246, 255, 0.9);
  --dc-text: #0f172a;
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px 20px 14px;
  box-sizing: border-box;
  border-radius: 14px;
  color: var(--dc-text);
  background:
    radial-gradient(820px 520px at 4% -6%, rgb(96 165 250 / 22%), transparent 60%),
    radial-gradient(720px 520px at 104% 0%, rgb(139 92 246 / 18%), transparent 62%),
    linear-gradient(165deg, #f8faff, #f1f5ff 46%, #f4f7ff);
}

.dc-page-shell[data-theme='dark'] {
  --dc-primary: #60a5fa;
  --dc-border: rgba(148, 163, 184, 0.16);
  --dc-glass: rgba(20, 26, 40, 0.7);
  --dc-glass-strong: rgba(14, 19, 30, 0.9);
  --dc-text: #f8fafc;
  background:
    radial-gradient(820px 520px at 4% -6%, rgb(56 189 248 / 14%), transparent 60%),
    radial-gradient(720px 520px at 104% 0%, rgb(139 92 246 / 14%), transparent 62%),
    radial-gradient(820px 580px at 46% 112%, rgb(96 165 250 / 10%), transparent 60%),
    linear-gradient(165deg, #0d121d, #0f1522 48%, #0b0f19);
}

.dc-page-header,
.dc-page-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-radius: 12px;
  border: 1px solid var(--dc-border);
  background: var(--dc-glass-strong);
  backdrop-filter: blur(20px) saturate(150%);
}

.dc-page-header { margin-bottom: 14px; }
.dc-page-footer { margin-top: 14px; }

.dc-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.dc-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: linear-gradient(135deg, #3b82f6, #6366f1);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 12px;
  flex-shrink: 0;
}

.dc-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--dc-primary);
}

.dc-page-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--dc-text);
}

.dc-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.dc-page-shell[data-theme='light'] .dc-page-body :deep(.v-card),
.dc-page-shell[data-theme='light'] .dc-page-body :deep(.v-table) {
  background: rgba(255, 255, 255, 0.78) !important;
  color: #0f172a !important;
  border-color: rgba(15, 23, 42, 0.1) !important;
}

.dc-page-shell[data-theme='light'] .dc-page-body :deep(.v-table th),
.dc-page-shell[data-theme='light'] .dc-page-body :deep(.v-table td) {
  color: #0f172a !important;
  border-bottom-color: rgba(15, 23, 42, 0.08) !important;
}

.dc-page-shell[data-theme='dark'] .dc-page-body :deep(.v-card),
.dc-page-shell[data-theme='dark'] .dc-page-body :deep(.v-table) {
  background: rgba(15, 23, 42, 0.56) !important;
}

.dc-page-body {
  height: auto;
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 14px;
  border-radius: 14px;
  border: 1px solid var(--dc-border);
  background: var(--dc-glass);
  backdrop-filter: blur(20px) saturate(150%);
}

.dc-page-body :deep(.v-table > .v-table__wrapper > table) {
  width: 100%;
  table-layout: auto;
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
</style>
