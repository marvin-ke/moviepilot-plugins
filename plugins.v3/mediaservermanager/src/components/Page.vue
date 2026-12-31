<template>
  <div ref="rootRef" class="ms-page-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="ms-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ms-page-header">
        <div class="ms-header-brand">
          <div class="ms-brand-badge" aria-hidden="true">
            <v-icon icon="mdi-database-refresh-outline" size="18" />
          </div>
          <div>
            <div class="ms-eyebrow">MEDIA SERVER MANAGER · STATUS</div>
            <div class="ms-page-title">
              元数据刷新 · 运行数据
              <v-chip size="x-small" :color="running ? 'info' : 'success'" variant="tonal" class="ms-2">
                {{ running ? '运行中' : '空闲' }}
              </v-chip>
            </div>
          </div>
        </div>
        <div class="d-flex align-center ga-1">
          <v-btn
            icon="mdi-close"
            size="small"
            variant="text"
            aria-label="关闭"
            class="ms-icon-btn"
            @click="emit('close')"
          />
        </div>
      </div>

      <div class="ms-page-body">
        <div class="ms-toolbar mb-3">
          <span class="ms-subnote">
            最近运行时间：{{ stats.last_run_at || '暂无记录' }} · 最多保留最近 30 次执行记录与每次更新明细
          </span>
          <div class="d-flex align-center flex-wrap ga-2">
            <v-btn
              size="small"
              color="primary"
              variant="tonal"
              prepend-icon="mdi-play-circle-outline"
              :loading="actionBusy === 'run_now'"
              @click="runAction('run_now', '立即执行')"
            >
              立即执行
            </v-btn>
            <v-btn
              size="small"
              variant="outlined"
              prepend-icon="mdi-broom"
              :loading="actionBusy === 'clear_cooldown'"
              @click="runAction('clear_cooldown', '清空冷却/游标')"
            >
              清空冷却/游标
            </v-btn>
            <v-btn
              size="small"
              variant="text"
              prepend-icon="mdi-delete-outline"
              :loading="actionBusy === 'clear_history'"
              @click="runAction('clear_history', '清空历史')"
            >
              清空历史
            </v-btn>
          </div>
        </div>

        <v-alert v-if="actionMsg" class="mb-3" :type="actionType" variant="tonal" density="compact" closable @click:close="actionMsg = ''">
          {{ actionMsg }}
        </v-alert>

        <div class="ms-stats-grid mb-4">
          <div class="ms-stat-card">
            <span>累计运行</span>
            <strong>{{ stats.total_runs || 0 }}</strong>
          </div>
          <div class="ms-stat-card">
            <span>累计刷新</span>
            <strong>{{ stats.total_refreshed || 0 }}</strong>
          </div>
          <div class="ms-stat-card">
            <span>跳过完整 / 冷却</span>
            <strong>{{ stats.total_skipped || 0 }}</strong>
          </div>
          <div class="ms-stat-card">
            <span>冷却缓存 / 游标</span>
            <strong>{{ cooldownCount }} / {{ cursorCount }}</strong>
          </div>
        </div>

        <div class="ms-history-card">
          <div class="ms-history-title">
            <v-icon icon="mdi-history" size="18" color="primary" class="me-2" />
            历史更新记录（{{ history.length }} 条）
          </div>

          <div v-if="!history.length" class="ms-empty-state">
            暂无刷新历史记录，可点击上方「立即执行」或等待定时 / 入库事件触发。
          </div>

          <div v-else class="ms-history-list">
            <div v-for="(item, idx) in history" :key="`${item.time}-${idx}`" class="ms-history-item">
              <div class="ms-history-item__top">
                <div class="ms-history-item__meta">
                  <v-chip size="x-small" :color="statusColor(item.status)" variant="tonal">{{ statusLabel(item.status) }}</v-chip>
                  <span class="ms-history-time">{{ item.time }}</span>
                  <span class="ms-history-tag">{{ item.trigger }} · {{ item.mode }}</span>
                </div>
                <div class="ms-history-summary">
                  {{ item.summary }}（{{ item.duration_s ?? '-' }}s）
                </div>
              </div>

              <div v-if="Array.isArray(item.items) && item.items.length" class="ms-history-chips-wrap">
                <div
                  class="ms-history-chips"
                  :class="{ 'is-collapsed': item.items.length > 5 && !expandedItems[`${item.time}-${idx}`] }"
                >
                  <span
                    v-for="(label, li) in item.items"
                    :key="`${idx}-${li}`"
                    class="ms-item-tag"
                  >
                    {{ label }}
                  </span>
                </div>
                <v-chip
                  v-if="item.items.length > 5"
                  size="x-small"
                  color="primary"
                  variant="tonal"
                  class="ms-expand-chip"
                  @click="toggleExpand(`${item.time}-${idx}`)"
                >
                  {{ expandedItems[`${item.time}-${idx}`] ? '收起' : `展开全部 (${item.items.length})` }}
                </v-chip>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="ms-page-footer">
        <v-btn
          color="info"
          variant="tonal"
          prepend-icon="mdi-refresh"
          :loading="loading"
          @click="fetchStatus"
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
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaServerManager' },
})
const emit = defineEmits(['action', 'switch', 'close'])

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

const rootRef = ref(null)
let dialogContentEl = null
let prevMaxWidth = ''
let prevWidth = ''

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content')
  if (!el) return
  dialogContentEl = el
  prevMaxWidth = el.style.maxWidth
  prevWidth = el.style.width
  el.style.maxWidth = 'min(1280px, 95vw)'
  el.style.width = 'min(1280px, 95vw)'
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth
  dialogContentEl.style.width = prevWidth
  dialogContentEl = null
}

const loading = ref(false)
const running = ref(false)
const actionBusy = ref('')
const actionMsg = ref('')
const actionType = ref('info')
const stats = ref({})
const history = ref([])
const cooldownCount = ref(0)
const cursorCount = ref(0)
const expandedItems = ref({})

function toggleExpand(key) {
  expandedItems.value[key] = !expandedItems.value[key]
}

function statusColor(status) {
  if (status === 'success') return 'success'
  if (status === 'partial') return 'warning'
  if (status === 'failed') return 'error'
  return 'default'
}

function statusLabel(status) {
  if (status === 'success') return '成功'
  if (status === 'partial') return '部分失败'
  if (status === 'failed') return '失败'
  return '跳过'
}

async function fetchStatus() {
  if (!props.api?.get) return
  loading.value = true
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`)
    if (res && res.success) {
      running.value = Boolean(res.running)
      stats.value = res.stats || {}
      history.value = Array.isArray(res.history) ? res.history : []
      cooldownCount.value = Number(res.cooldown_count || 0)
      cursorCount.value = Number(res.cursor_count || 0)
    }
  } catch (err) {
    actionType.value = 'error'
    actionMsg.value = `读取数据失败：${err?.message || err}`
  } finally {
    loading.value = false
  }
}

async function runAction(path, label) {
  if (!props.api?.post) return
  actionBusy.value = path
  actionMsg.value = ''
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/${path}`)
    if (res && res.success) {
      actionType.value = 'success'
      actionMsg.value = res.message || `${label}成功`
      await fetchStatus()
    } else {
      actionType.value = 'warning'
      actionMsg.value = res?.message || `${label}失败`
    }
  } catch (err) {
    actionType.value = 'error'
    actionMsg.value = `${label}异常：${err?.message || err}`
  } finally {
    actionBusy.value = ''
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
  void fetchStatus()
})

onBeforeUnmount(() => {
  themeObserver?.disconnect()
  restoreHostDialog()
})
</script>

<style scoped>
.ms-page-shell {
  --ms-bg: #f8fafc;
  --ms-surface: #ffffff;
  --ms-surface-2: #f1f5f9;
  --ms-border: #e2e8f0;
  --ms-border-strong: #cbd5e1;
  --ms-text: #0f172a;
  --ms-muted: #475569;
  --ms-primary: #0284c7;
  --ms-accent: #16a34a;
  --ms-font-sans: 'IBM Plex Sans', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, -apple-system, sans-serif;
  --ms-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;

  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px;
  box-sizing: border-box;
  border-radius: 14px;
  font-family: var(--ms-font-sans);
  color: var(--ms-text);
  background: var(--ms-bg);
  border: 1px solid var(--ms-border);
}

.ms-page-shell[data-theme='dark'] {
  --ms-bg: #0f172a;
  --ms-surface: #1b2336;
  --ms-surface-2: #243047;
  --ms-border: #2e3b55;
  --ms-border-strong: #475569;
  --ms-text: #f8fafc;
  --ms-muted: #94a3b8;
  --ms-primary: #38bdf8;
  --ms-accent: #22c55e;
}

.ms-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.ms-page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-bottom: 12px;
  border-radius: 10px;
  border: 1px solid var(--ms-border);
  background: var(--ms-surface);
}

.ms-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ms-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: var(--ms-surface-2);
  border: 1px solid var(--ms-border-strong);
  color: var(--ms-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.ms-eyebrow {
  font-family: var(--ms-font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--ms-muted);
  line-height: 1.2;
}

.ms-page-title {
  display: flex;
  align-items: center;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ms-text);
  line-height: 1.35;
}

.ms-icon-btn {
  color: var(--ms-muted);
  cursor: pointer;
  transition: color 150ms ease;
}
.ms-icon-btn:hover { color: var(--ms-text); }
.ms-icon-btn:focus-visible { outline: 2px solid var(--ms-primary); outline-offset: 2px; }

.ms-page-body {
  height: auto;
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 16px;
  border-radius: 10px;
  border: 1px solid var(--ms-border);
  background: var(--ms-surface);
  scrollbar-width: thin;
  scrollbar-color: var(--ms-border-strong) transparent;
}

.ms-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.ms-subnote {
  font-size: 12.5px;
  color: var(--ms-muted);
}

.ms-stats-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.ms-stat-card {
  border: 1px solid var(--ms-border);
  border-radius: 8px;
  padding: 12px 14px;
  background: var(--ms-bg);
  transition: border-color 180ms ease;
}

.ms-stat-card:hover {
  border-color: var(--ms-border-strong);
}

.ms-stat-card span {
  display: block;
  font-size: 12px;
  color: var(--ms-muted);
}

.ms-stat-card strong {
  display: block;
  margin-top: 4px;
  font-family: var(--ms-font-mono);
  font-variant-numeric: tabular-nums;
  font-size: 20px;
  font-weight: 700;
  color: var(--ms-text);
}

.ms-history-card {
  border: 1px solid var(--ms-border);
  border-radius: 8px;
  padding: 14px 16px;
  background: var(--ms-bg);
}

.ms-history-title {
  display: flex;
  align-items: center;
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--ms-text);
}

.ms-empty-state {
  padding: 28px 16px;
  text-align: center;
  font-size: 13px;
  color: var(--ms-muted);
  border: 1px dashed var(--ms-border-strong);
  border-radius: 8px;
}

.ms-history-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ms-history-item {
  border: 1px solid var(--ms-border);
  border-radius: 8px;
  padding: 10px 14px;
  background: var(--ms-surface);
  transition: border-color 150ms ease;
}

.ms-history-item:hover {
  border-color: var(--ms-border-strong);
}

.ms-history-item__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.ms-history-item__meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 12px;
}

.ms-history-time {
  font-family: var(--ms-font-mono);
  color: var(--ms-muted);
  font-variant-numeric: tabular-nums;
}

.ms-history-tag {
  color: var(--ms-text);
  font-weight: 500;
}

.ms-history-summary {
  font-family: var(--ms-font-mono);
  font-size: 12px;
  color: var(--ms-muted);
  font-variant-numeric: tabular-nums;
}

.ms-history-chips-wrap {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 8px;
  min-width: 0;
}

.ms-history-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  flex: 1;
  min-width: 0;
}

.ms-history-chips.is-collapsed {
  max-height: 24px;
  overflow: hidden;
}

.ms-item-tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 12px;
  line-height: 20px;
  color: var(--ms-muted);
  background: rgba(148, 163, 184, 0.12);
}

.ms-expand-chip {
  flex-shrink: 0;
  cursor: pointer;
}

.ms-page-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-top: 12px;
  border-radius: 10px;
  border: 1px solid var(--ms-border);
  background: var(--ms-surface);
}

.ms-page-footer :deep(.v-btn),
.ms-toolbar :deep(.v-btn) {
  cursor: pointer;
}

@media (max-width: 760px) {
  .ms-page-shell { padding: 10px; }
  .ms-stats-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (prefers-reduced-motion: reduce) {
  .ms-icon-btn,
  .ms-stat-card,
  .ms-history-item {
    transition: none !important;
  }
}
</style>
