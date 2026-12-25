<template>
  <div ref="rootRef" class="dc-config-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="dc-theme-provider">
    <div class="dc-header-bar">
      <div class="dc-header-brand">
        <div class="dc-brand-badge">DC</div>
        <div>
          <div class="dc-eyebrow">DOWNLOADER CLASSIFIER · CONFIG</div>
          <div class="dc-header-title">下载器分类与标签 - 插件配置</div>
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

.dc-config-shell[data-theme='dark'] {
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

.dc-header-bar,
.dc-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-radius: 12px;
  border: 1px solid var(--dc-border);
  background: var(--dc-glass-strong);
  backdrop-filter: blur(20px) saturate(150%);
}

.dc-header-bar { margin-bottom: 14px; }
.dc-footer-bar { margin-top: 14px; }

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

.dc-header-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--dc-text);
}

.dc-main-pane {
  height: clamp(460px, 68vh, 740px);
  overflow-y: auto;
  padding: 16px;
  border-radius: 14px;
  border: 1px solid var(--dc-border);
  background: var(--dc-glass);
  backdrop-filter: blur(20px) saturate(150%);
}

.dc-save-notice {
  font-size: 13px;
  font-weight: 500;
  color: #4ade80;
}

.dc-save-notice.is-error {
  color: #f87171;
}
.dc-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.dc-config-shell[data-theme='light'] .dc-main-pane :deep(.v-card),
.dc-config-shell[data-theme='light'] .dc-main-pane :deep(.v-expansion-panel),
.dc-config-shell[data-theme='light'] .dc-main-pane :deep(.v-expansion-panel-text__wrapper),
.dc-config-shell[data-theme='light'] .dc-main-pane :deep(.v-table) {
  background: rgba(255, 255, 255, 0.78) !important;
  color: #0f172a !important;
  border-color: rgba(15, 23, 42, 0.1) !important;
}

.dc-config-shell[data-theme='light'] .dc-main-pane :deep(.v-expansion-panel-title),
.dc-config-shell[data-theme='light'] .dc-main-pane :deep(.v-label),
.dc-config-shell[data-theme='light'] .dc-main-pane :deep(.v-field__input) {
  color: #0f172a !important;
}

.dc-config-shell[data-theme='dark'] .dc-main-pane :deep(.v-card),
.dc-config-shell[data-theme='dark'] .dc-main-pane :deep(.v-expansion-panel),
.dc-config-shell[data-theme='dark'] .dc-main-pane :deep(.v-table) {
  background: rgba(15, 23, 42, 0.56) !important;
}
</style>
