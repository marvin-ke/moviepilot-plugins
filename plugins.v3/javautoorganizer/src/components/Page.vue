<template>
  <div ref="rootRef" class="jav-page-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="jav-theme-provider">
    <!-- 顶部标题栏：简洁标题 + 主题切换 + 关闭按钮 -->
    <div class="jav-page-header">
      <div class="jav-header-brand">
        <div class="jav-brand-badge">JAV</div>
        <div>
          <div class="jav-eyebrow">JAV AUTO ORGANIZER · STATUS</div>
          <div class="jav-page-title">番号刮削与整理 - 运行数据</div>
        </div>
      </div>
      <div class="d-flex align-center ga-2">
        <v-btn
          size="small"
          variant="tonal"
          color="primary"
          @click="themeOverride = theme === 'dark' ? 'light' : 'dark'"
        >
          {{ theme === 'dark' ? '浅色' : '深色' }}
        </v-btn>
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
  --jav-primary: #4f6ef7;
  --jav-border: #dbe2f0;
  --jav-glass: rgba(248, 250, 255, 0.72);
  --jav-glass-strong: rgba(243, 246, 255, 0.9);
  --jav-text: #0f172a;
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px 20px 14px;
  box-sizing: border-box;
  border-radius: 14px;
  color: var(--jav-text);
  background:
    radial-gradient(820px 520px at 4% -6%, rgb(96 165 250 / 22%), transparent 60%),
    radial-gradient(720px 520px at 104% 0%, rgb(139 92 246 / 18%), transparent 62%),
    linear-gradient(165deg, #f8faff, #f1f5ff 46%, #f4f7ff);
}

.jav-page-shell[data-theme='dark'] {
  --jav-primary: #60a5fa;
  --jav-border: rgba(148, 163, 184, 0.16);
  --jav-glass: rgba(20, 26, 40, 0.7);
  --jav-glass-strong: rgba(14, 19, 30, 0.9);
  --jav-text: #f8fafc;
  background:
    radial-gradient(820px 520px at 4% -6%, rgb(56 189 248 / 14%), transparent 60%),
    radial-gradient(720px 520px at 104% 0%, rgb(139 92 246 / 14%), transparent 62%),
    radial-gradient(820px 580px at 46% 112%, rgb(96 165 250 / 10%), transparent 60%),
    linear-gradient(165deg, #0d121d, #0f1522 48%, #0b0f19);
}

.jav-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.jav-page-shell[data-theme='light'] .jav-page-body :deep(.v-card),
.jav-page-shell[data-theme='light'] .jav-page-body :deep(.v-table) {
  background: rgba(255, 255, 255, 0.78) !important;
  color: #0f172a !important;
  border-color: rgba(15, 23, 42, 0.1) !important;
}

.jav-page-shell[data-theme='light'] .jav-page-body :deep(.v-table th),
.jav-page-shell[data-theme='light'] .jav-page-body :deep(.v-table td) {
  color: #0f172a !important;
  border-bottom-color: rgba(15, 23, 42, 0.08) !important;
}

.jav-page-shell[data-theme='dark'] .jav-page-body :deep(.v-card),
.jav-page-shell[data-theme='dark'] .jav-page-body :deep(.v-table) {
  background: rgba(15, 23, 42, 0.56) !important;
}

.jav-page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  margin-bottom: 14px;
  border-radius: 12px;
  border: 1px solid var(--jav-border);
  background: var(--jav-glass-strong);
  backdrop-filter: blur(20px) saturate(150%);
}

.jav-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.jav-brand-badge {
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

.jav-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--jav-primary);
}

.jav-page-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--jav-text);
}

.jav-page-body {
  height: auto;
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 14px;
  border-radius: 14px;
  border: 1px solid var(--jav-border);
  background: var(--jav-glass);
  backdrop-filter: blur(20px) saturate(150%);
}

.jav-page-body :deep(.v-table > .v-table__wrapper > table) {
  width: 100%;
  table-layout: auto;
}

.jav-page-body :deep(.v-table th),
.jav-page-body :deep(.v-table td) {
  white-space: nowrap;
  padding-left: 10px;
  padding-right: 10px;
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
  padding: 12px 16px;
  margin-top: 14px;
  border-radius: 12px;
  border: 1px solid var(--jav-border);
  background: var(--jav-glass-strong);
}

@media (max-width: 760px) {
  .jav-page-shell {
    padding: 10px 12px;
  }

  .jav-page-body {
    height: auto;
    max-height: 64vh;
  }
}
</style>
