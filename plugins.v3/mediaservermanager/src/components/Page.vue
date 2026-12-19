<script setup>
import { onMounted, ref } from 'vue'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaServerManager' },
})
const emit = defineEmits(['action', 'switch', 'close'])

const loading = ref(false)
const running = ref(false)
const actionBusy = ref('')
const actionMsg = ref('')
const actionType = ref('info')
const stats = ref({})
const history = ref([])
const cooldownCount = ref(0)
const cursorCount = ref(0)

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

onMounted(fetchStatus)
</script>

<template>
  <div class="meta-page">
    <section class="panel">
      <div class="panel-header">
        <div class="panel-title">
          <h2>元数据刷新 · 数据面板</h2>
          <VChip size="x-small" :color="running ? 'info' : 'success'" variant="tonal">
            {{ running ? '运行中' : '空闲' }}
          </VChip>
        </div>
        <div class="panel-actions">
          <VBtn
            size="small"
            variant="outlined"
            prepend-icon="mdi-refresh"
            :loading="loading"
            @click="fetchStatus"
          >
            刷新
          </VBtn>
          <VBtn
            size="small"
            color="primary"
            variant="tonal"
            prepend-icon="mdi-play-circle-outline"
            :loading="actionBusy === 'run_now'"
            @click="runAction('run_now', '立即执行')"
          >
            立即执行
          </VBtn>
          <VBtn
            size="small"
            variant="outlined"
            prepend-icon="mdi-broom"
            :loading="actionBusy === 'clear_cooldown'"
            @click="runAction('clear_cooldown', '清空冷却/游标')"
          >
            清空冷却/游标
          </VBtn>
          <VBtn
            size="small"
            variant="text"
            prepend-icon="mdi-delete-outline"
            :loading="actionBusy === 'clear_history'"
            @click="runAction('clear_history', '清空历史')"
          >
            清空历史
          </VBtn>
          <VBtn
            size="small"
            color="primary"
            variant="flat"
            prepend-icon="mdi-cog-outline"
            @click="emit('switch')"
          >
            设置
          </VBtn>
        </div>
      </div>

      <p class="panel-subtitle">
        最近运行时间：{{ stats.last_run_at || '暂无记录' }} · 最多保留最近 30 次执行记录与每次更新明细
      </p>

      <VAlert v-if="actionMsg" class="mt-3" :type="actionType" variant="tonal" density="compact" closable @click:close="actionMsg = ''">
        {{ actionMsg }}
      </VAlert>

      <div class="stats-grid mt-4">
        <div class="stat-card">
          <span>累计运行</span>
          <strong>{{ stats.total_runs || 0 }}</strong>
        </div>
        <div class="stat-card">
          <span>累计刷新</span>
          <strong>{{ stats.total_refreshed || 0 }}</strong>
        </div>
        <div class="stat-card">
          <span>跳过完整 / 冷却</span>
          <strong>{{ stats.total_skipped || 0 }}</strong>
        </div>
        <div class="stat-card">
          <span>冷却缓存 / 游标</span>
          <strong>{{ cooldownCount }} / {{ cursorCount }}</strong>
        </div>
      </div>
    </section>

    <section class="panel mt-4">
      <div class="section-head">
        <h3>历史更新记录（{{ history.length }} 条）</h3>
      </div>

      <div v-if="!history.length" class="empty-state">
        暂无刷新历史记录，可点击上方「立即执行」或等待定时 / 入库事件触发。
      </div>

      <div v-else class="history-list">
        <div v-for="(item, idx) in history" :key="`${item.time}-${idx}`" class="history-card">
          <div class="history-card__top">
            <div class="history-card__meta">
              <VChip size="x-small" :color="statusColor(item.status)" variant="tonal">{{ statusLabel(item.status) }}</VChip>
              <span class="history-time">{{ item.time }}</span>
              <span class="history-tag">{{ item.trigger }} · {{ item.mode }}</span>
            </div>
            <div class="history-card__summary">
              {{ item.summary }}（{{ item.duration_s ?? '-' }}s）
            </div>
          </div>

          <div v-if="Array.isArray(item.items) && item.items.length" class="history-items">
            <VChip
              v-for="(label, li) in item.items"
              :key="`${idx}-${li}`"
              size="x-small"
              variant="outlined"
              class="item-chip"
            >
              {{ label }}
            </VChip>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.meta-page { --line: rgba(var(--v-border-color), .18); padding: 4px 2px; color: rgb(var(--v-theme-on-surface)); }
.panel { border: 1px solid var(--line); border-radius: 16px; background: rgb(var(--v-theme-surface)); padding: 20px 22px; }
.panel-header { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.panel-title { display: flex; align-items: center; gap: 10px; }
.panel-title h2 { margin: 0; font-size: 19px; line-height: 1.3; }
.panel-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.panel-subtitle { margin: 8px 0 0; font-size: 13px; color: rgba(var(--v-theme-on-surface), .58); }
.stats-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.stat-card { border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; background: rgba(var(--v-theme-on-surface), .025); }
.stat-card span { display: block; font-size: 12px; color: rgba(var(--v-theme-on-surface), .56); }
.stat-card strong { display: block; margin-top: 4px; font-size: 20px; line-height: 1.2; }
.section-head { margin-bottom: 12px; }
.section-head h3 { margin: 0; font-size: 16px; }
.empty-state { padding: 32px 16px; text-align: center; font-size: 13px; color: rgba(var(--v-theme-on-surface), .56); border: 1px dashed var(--line); border-radius: 12px; }
.history-list { display: flex; flex-direction: column; gap: 10px; max-height: 440px; overflow-y: auto; }
.history-card { border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; background: rgba(var(--v-theme-on-surface), .02); }
.history-card__top { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.history-card__meta { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12px; }
.history-time { color: rgba(var(--v-theme-on-surface), .65); font-variant-numeric: tabular-nums; }
.history-tag { color: rgba(var(--v-theme-on-surface), .82); }
.history-card__summary { font-size: 12px; color: rgba(var(--v-theme-on-surface), .74); }
.history-items { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.item-chip { font-size: 11px; }
@media (max-width: 680px) {
  .stats-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
