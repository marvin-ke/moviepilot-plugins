<template>
  <div ref="rootRef" class="jav-config-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="jav-theme-provider">
    <!-- 顶部标题栏 -->
    <div class="jav-header-bar">
      <div class="jav-header-brand">
        <div class="jav-brand-badge" aria-hidden="true">
          <v-icon icon="mdi-movie-search-outline" size="18" />
        </div>
        <div>
          <div class="jav-eyebrow">JAV AUTO ORGANIZER · CONFIG</div>
          <div class="jav-header-title">番号刮削与整理</div>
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
      <span class="text-body-2 text-medium-emphasis">正在加载配置界面…</span>
    </div>

    <v-alert v-else-if="loadError" type="error" variant="tonal" class="mb-4">
      {{ loadError }}
    </v-alert>

    <div v-else class="jav-split-layout">
      <!-- 左侧窄竖向菜单 -->
      <aside class="jav-side-nav">
        <button
          v-for="tab in navTabs"
          :key="tab.value"
          type="button"
          class="jav-nav-item"
          :class="{ 'is-active': activeTab === tab.value }"
          @click="activeTab = tab.value"
        >
          <v-icon :icon="tab.icon" size="19" class="jav-nav-icon" />
          <span class="jav-nav-text">{{ tab.title }}</span>
        </button>
      </aside>

      <!-- 右侧内容区（保持原有宽敞宽度） -->
      <div class="jav-main-pane">
        <div class="jav-main-scroll">
          <template v-for="(node, idx) in activeNodes" :key="`${activeTab}-${idx}`">
            <SchemaNode :node="node" :form="form" :api="props.api" />
          </template>
        </div>
      </div>
    </div>

    <!-- 底部操作栏 -->
    <div class="jav-footer-bar">
      <div class="d-flex align-center ga-3">
        <v-btn
          color="info"
          variant="tonal"
          prepend-icon="mdi-database-eye-outline"
          @click="emit('switch')"
        >
          查看数据
        </v-btn>
        <span v-if="saveNotice" class="jav-save-notice" :class="{ 'is-error': saveNoticeError }">
          {{ saveNotice }}
        </span>
      </div>

      <div class="d-flex align-center ga-3">
        <v-btn variant="text" @click="emit('close')">
          关闭
        </v-btn>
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
  initialConfig: {
    type: Object,
    default: () => ({}),
  },
})

const emit = defineEmits(['save', 'close', 'switch'])

const TAB_STORAGE_KEY = 'jav_organizer_active_tab'
const ONE_SHOT_KEYS = [
  'local_watch_run_once',
  'cloud115_run_once',
  'cloud115_stop_now',
  'manual_rescrape_run_once',
  'manual_rescrape_stop_now',
  'manual_rescrape_resume_now',
  'manual_rescrape_retry_uploads',
  'dedup_run_once',
  'dedup_old_year_run_once',
  'batch_retranslate_run_once',
  'batch_retranslate_reset_checkpoint',
  'mteam_run_once',
  'tg_bot_test_run_once',
  'dict_pack_sync_now',
]

function readSavedTab() {
  try {
    return localStorage.getItem(TAB_STORAGE_KEY) || 'base_tab'
  } catch {
    return 'base_tab'
  }
}

const rootRef = ref(null)
const loading = ref(true)
const saving = ref(false)
const loadError = ref('')
const saveNotice = ref('')
const saveNoticeError = ref(false)
const navTabs = ref([])
const tabsMap = ref({})
const activeTab = ref(readSavedTab())
const form = reactive({})
let noticeTimer = null

let dialogContentEl = null
let prevMaxWidth = ''
let prevWidth = ''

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

function applyMergedConfig(defaults = {}, serverConfig = {}, initial = {}) {
  const merged = {
    ...(defaults || {}),
    ...(serverConfig || {}),
    ...(initial || {}),
  }
  for (const key of Object.keys(form)) {
    delete form[key]
  }
  Object.assign(form, merged)
}

async function fetchSchema() {
  loading.value = true
  loadError.value = ''
  try {
    const res = await props.api.get('plugin/JavAutoOrganizer/form_schema')
    if (!res?.success) {
      throw new Error(res?.message || '读取表单结构失败')
    }
    navTabs.value = Array.isArray(res.nav_tabs) ? res.nav_tabs : []
    tabsMap.value = res.tabs || {}
    const savedTab = readSavedTab()
    if (savedTab && tabsMap.value[savedTab]) {
      activeTab.value = savedTab
    } else if (navTabs.value.length && !tabsMap.value[activeTab.value]) {
      activeTab.value = navTabs.value[0].value
    }
    applyMergedConfig(res.defaults, res.config, props.initialConfig)
  } catch (err) {
    loadError.value = err?.message || '加载插件配置失败，请检查日志。'
  } finally {
    loading.value = false
  }
}

const activeNodes = computed(() => tabsMap.value[activeTab.value] || [])

watch(
  () => props.initialConfig,
  (val) => {
    if (val && typeof val === 'object') {
      Object.assign(form, val)
    }
  },
  { deep: true },
)

watch(activeTab, (val) => {
  try {
    if (val) localStorage.setItem(TAB_STORAGE_KEY, val)
  } catch {
    // ignore
  }
})

function showSaveNotice(msg, isError = false) {
  saveNotice.value = msg
  saveNoticeError.value = isError
  if (noticeTimer) window.clearTimeout(noticeTimer)
  noticeTimer = window.setTimeout(() => {
    saveNotice.value = ''
  }, 3500)
}

async function saveConfig() {
  saving.value = true
  try {
    const payload = { ...form }
    if (typeof props.api?.put === 'function') {
      const hadUpload = Boolean(payload.batch_offline_upload_b64)
      const prevAction = payload.batch_offline_action
      const res = await props.api.put('plugin/JavAutoOrganizer', payload)
      if (res && res.success === false) {
        throw new Error(res.message || '保存失败')
      }
      for (const k of ONE_SHOT_KEYS) {
        if (k in form) form[k] = false
      }
      if ((prevAction === 'start' || prevAction === 'import') && 'batch_offline_links' in form) {
        form.batch_offline_links = ''
      }
      if ('batch_offline_action' in form) form.batch_offline_action = 'none'
      if ('clean_junk_action' in form) form.clean_junk_action = 'none'
      if ('batch_offline_upload_b64' in form) form.batch_offline_upload_b64 = ''
      if ('batch_offline_upload_name' in form) form.batch_offline_upload_name = ''
      if ('_bo_upload_tip' in form) form._bo_upload_tip = ''
      if (hadUpload) await fetchSchema()
      showSaveNotice('✓ 已保存设置（留在当前页面）')
      return
    }
    emit('save', payload)
  } catch (err) {
    showSaveNotice(err?.message || '保存失败，请检查日志', true)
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
.jav-config-shell {
  --jav-bg: #f8fafc;
  --jav-surface: #ffffff;
  --jav-surface-2: #f1f5f9;
  --jav-border: #e2e8f0;
  --jav-border-strong: #cbd5e1;
  --jav-text: #0f172a;
  --jav-muted: #475569;
  --jav-primary: #0284c7;
  --jav-accent: #16a34a;
  --jav-danger: #dc2626;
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

.jav-config-shell[data-theme='dark'] {
  --jav-bg: #0f172a;
  --jav-surface: #1b2336;
  --jav-surface-2: #243047;
  --jav-border: #2e3b55;
  --jav-border-strong: #475569;
  --jav-text: #f8fafc;
  --jav-muted: #94a3b8;
  --jav-primary: #38bdf8;
  --jav-accent: #22c55e;
  --jav-danger: #ef4444;
}

.jav-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.jav-header-bar {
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

.jav-header-title {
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

.jav-split-layout {
  display: flex;
  gap: 12px;
  align-items: stretch;
  height: clamp(460px, 68vh, 740px);
}

.jav-side-nav {
  width: 180px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px;
  border-radius: 10px;
  border: 1px solid var(--jav-border);
  background: var(--jav-surface);
  height: 100%;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: var(--jav-border-strong) transparent;
}

.jav-nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 12px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--jav-muted);
  font-size: 13.5px;
  font-weight: 500;
  line-height: 1.25;
  text-align: left;
  cursor: pointer;
  transition: background-color 150ms ease, color 150ms ease, border-color 150ms ease;
  white-space: nowrap;
}

.jav-nav-item:hover {
  color: var(--jav-text);
  background: var(--jav-surface-2);
}

.jav-nav-item:focus-visible {
  outline: 2px solid var(--jav-primary);
  outline-offset: -2px;
}

.jav-nav-item.is-active {
  color: var(--jav-text);
  background: var(--jav-surface-2);
  border-color: var(--jav-border-strong);
  font-weight: 600;
}

.jav-nav-item.is-active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 7px;
  bottom: 7px;
  width: 3px;
  border-radius: 2px;
  background: var(--jav-accent);
}

.jav-nav-icon {
  flex-shrink: 0;
  color: inherit;
}

.jav-nav-item.is-active .jav-nav-icon {
  color: var(--jav-accent);
}

.jav-nav-text {
  overflow: hidden;
  text-overflow: ellipsis;
}

.jav-main-pane {
  flex: 1;
  min-width: 0;
  border-radius: 10px;
  border: 1px solid var(--jav-border);
  background: var(--jav-surface);
  padding: 16px 18px;
  height: 100%;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: var(--jav-border-strong) transparent;
}

.jav-main-scroll {
  width: 100%;
}

.jav-main-pane :deep(.v-card),
.jav-main-pane :deep(.v-expansion-panel) {
  background: var(--jav-bg) !important;
  color: var(--jav-text) !important;
  border: 1px solid var(--jav-border) !important;
  border-radius: 8px !important;
  box-shadow: none !important;
  transition: border-color 180ms ease;
}

.jav-main-pane :deep(.v-expansion-panel:hover) {
  border-color: var(--jav-border-strong) !important;
}

.jav-main-pane :deep(.v-expansion-panel-title) {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--jav-text) !important;
}

.jav-main-pane :deep(.v-table) {
  background: transparent !important;
  color: var(--jav-text) !important;
  font-variant-numeric: tabular-nums;
}

.jav-main-pane :deep(.v-table th) {
  font-family: var(--jav-font-mono);
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--jav-muted) !important;
  border-bottom: 1px solid var(--jav-border-strong) !important;
}

.jav-main-pane :deep(.v-table td) {
  font-size: 13px;
  border-bottom: 1px solid var(--jav-border) !important;
}

.jav-main-pane :deep(.v-field) {
  border-radius: 8px;
}

.jav-main-pane :deep(.v-label),
.jav-main-pane :deep(.v-field__input) {
  color: var(--jav-text) !important;
}

.jav-main-pane :deep(.v-messages__message) {
  color: var(--jav-muted) !important;
}

.jav-main-pane :deep(.v-btn),
.jav-footer-bar :deep(.v-btn) {
  cursor: pointer;
}

.jav-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-top: 12px;
  border-radius: 10px;
  border: 1px solid var(--jav-border);
  background: var(--jav-surface);
}

.jav-save-notice {
  font-family: var(--jav-font-mono);
  font-size: 12px;
  font-weight: 500;
  color: var(--jav-accent);
}

.jav-save-notice.is-error {
  color: var(--jav-danger);
}

@media (max-width: 760px) {
  .jav-config-shell { padding: 10px; }
  .jav-split-layout { flex-direction: column; height: auto; gap: 10px; }
  .jav-side-nav { width: 100%; height: auto; flex-direction: row; overflow-x: auto; -webkit-overflow-scrolling: touch; padding: 6px; }
  .jav-nav-item { width: auto; flex-shrink: 0; padding: 7px 10px; font-size: 13px; }
  .jav-nav-item.is-active::before { left: 8px; right: 8px; top: auto; bottom: 0; width: auto; height: 2px; }
  .jav-main-pane { height: auto; max-height: 60vh; padding: 12px; }
  .jav-footer-bar { flex-wrap: wrap; gap: 8px; }
}

@media (prefers-reduced-motion: reduce) {
  .jav-nav-item,
  .jav-icon-btn,
  .jav-main-pane :deep(.v-card),
  .jav-main-pane :deep(.v-expansion-panel) {
    transition: none !important;
  }
}
</style>
