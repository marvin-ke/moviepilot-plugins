<template>
  <div ref="rootRef" class="ms-page-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="ms-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ms-page-header">
        <div class="ms-header-brand">
          <div class="ms-brand-badge">MS</div>
          <div>
            <div class="ms-eyebrow">MEDIA SERVER MANAGER · STATUS</div>
            <div class="ms-page-title">
              元数据刷新 - 运行数据
              <v-chip size="x-small" :color="running ? 'info' : 'success'" variant="tonal" class="ms-2">
                {{ running ? '运行中' : '空闲' }}
              </v-chip>
            </div>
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
  --ms-primary: #4f6ef7;
  --ms-border: #dbe2f0;
  --ms-glass: rgba(248, 250, 255, 0.72);
  --ms-glass-strong: rgba(243, 246, 255, 0.9);
  --ms-card: rgba(255, 255, 255, 0.74);
  --ms-text: #0f172a;
  --ms-muted: #64748b;
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px 20px 14px;
  box-sizing: border-box;
  border-radius: 14px;
  color: var(--ms-text);
  background:
    radial-gradient(820px 520px at 4% -6%, rgb(96 165 250 / 22%), transparent 60%),
    radial-gradient(720px 520px at 104% 0%, rgb(139 92 246 / 18%), transparent 62%),
    linear-gradient(165deg, #f8faff, #f1f5ff 46%, #f4f7ff);
}

.ms-page-shell[data-theme='dark'] {
  --ms-primary: #60a5fa;
  --ms-border: rgba(148, 163, 184, 0.16);
  --ms-glass: rgba(20, 26, 40, 0.7);
  --ms-glass-strong: rgba(14, 19, 30, 0.9);
  --ms-card: rgba(15, 23, 42, 0.56);
  --ms-text: #f8fafc;
  --ms-muted: rgba(226, 232, 240, 0.65);
  background:
    radial-gradient(820px 520px at 4% -6%, rgb(56 189 248 / 14%), transparent 60%),
    radial-gradient(720px 520px at 104% 0%, rgb(139 92 246 / 14%), transparent 62%),
    radial-gradient(820px 580px at 46% 112%, rgb(96 165 250 / 10%), transparent 60%),
    linear-gradient(165deg, #0d121d, #0f1522 48%, #0b0f19);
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
  padding: 12px 16px;
  margin-bottom: 14px;
  border-radius: 12px;
  border: 1px solid var(--ms-border);
  background: var(--ms-glass-strong);
  backdrop-filter: blur(20px) saturate(150%);
}

.ms-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ms-brand-badge {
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

.ms-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--ms-primary);
}

.ms-page-title {
  display: flex;
  align-items: center;
  font-size: 15px;
  font-weight: 700;
  color: var(--ms-text);
}

.ms-page-body {
  height: auto;
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 16px;
  border-radius: 14px;
  border: 1px solid var(--ms-border);
  background: var(--ms-glass);
  backdrop-filter: blur(20px) saturate(150%);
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
  gap: 12px;
}

.ms-stat-card {
  border: 1px solid var(--ms-border);
  border-radius: 12px;
  padding: 12px 14px;
  background: var(--ms-card);
}

.ms-stat-card span {
  display: block;
  font-size: 12px;
  color: var(--ms-muted);
}

.ms-stat-card strong {
  display: block;
  margin-top: 4px;
  font-size: 20px;
  font-weight: 700;
  color: var(--ms-text);
}

.ms-history-card {
  border: 1px solid var(--ms-border);
  border-radius: 12px;
  padding: 14px 16px;
  background: var(--ms-card);
}

.ms-history-title {
  display: flex;
  align-items: center;
  font-size: 14.5px;
  font-weight: 700;
  margin-bottom: 12px;
  color: var(--ms-text);
}

.ms-empty-state {
  padding: 28px 16px;
  text-align: center;
  font-size: 13px;
  color: var(--ms-muted);
  border: 1px dashed var(--ms-border);
  border-radius: 10px;
}

.ms-history-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ms-history-item {
  border: 1px solid var(--ms-border);
  border-radius: 10px;
  padding: 10px 14px;
  background: rgba(148, 163, 184, 0.04);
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
  color: var(--ms-muted);
  font-variant-numeric: tabular-nums;
}

.ms-history-tag {
  color: var(--ms-text);
}

.ms-history-summary {
  font-size: 12px;
  color: var(--ms-muted);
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
  padding: 12px 16px;
  margin-top: 14px;
  border-radius: 12px;
  border: 1px solid var(--ms-border);
  background: var(--ms-glass-strong);
}

@media (max-width: 760px) {
  .ms-page-shell {
    padding: 10px 12px;
  }

  .ms-stats-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
