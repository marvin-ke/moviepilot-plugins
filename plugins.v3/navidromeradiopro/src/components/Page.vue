<template>
  <div class="ndrp-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="ndrp-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ndrp-header-bar">
        <div class="ndrp-header-brand">
          <div class="ndrp-brand-badge">FM</div>
          <div>
            <div class="ndrp-eyebrow">NAVIDROME RADIO PRO · DASHBOARD</div>
            <div class="ndrp-header-title">
              Navidrome电台源Pro - 同步状态
              <v-chip
                size="x-small"
                :color="config.enabled ? 'success' : 'warning'"
                variant="tonal"
                class="ms-2"
              >
                {{ config.enabled ? '已启用' : '未启用' }}
              </v-chip>
            </div>
          </div>
        </div>
        <div class="d-flex align-center ga-1">
          <v-btn
            icon="mdi-refresh"
            size="small"
            variant="text"
            :loading="loading"
            aria-label="刷新"
            @click="loadStatus"
          />
          <v-btn
            icon="mdi-close"
            size="small"
            variant="text"
            aria-label="关闭"
            @click="emit('close')"
          />
        </div>
      </div>

      <div class="ndrp-main-pane">
        <v-alert
          v-if="toast.msg"
          :type="toast.type"
          variant="tonal"
          density="compact"
          closable
          class="mb-3"
          @click:close="toast.msg = ''"
        >
          {{ toast.msg }}
        </v-alert>

        <!-- 汇总卡片 -->
        <div class="ndrp-card mb-3">
          <div class="ndrp-stats-row mb-3">
            <div class="ndrp-stat-item">
              <span class="ndrp-stat-label">电台总数</span>
              <strong class="ndrp-stat-value">{{ lastSync.total ?? 0 }}</strong>
            </div>
            <div class="ndrp-stat-item is-success">
              <span class="ndrp-stat-label">最近新增</span>
              <strong class="ndrp-stat-value">{{ lastSync.added ?? 0 }}</strong>
            </div>
            <div class="ndrp-stat-item is-info">
              <span class="ndrp-stat-label">最近更新</span>
              <strong class="ndrp-stat-value">{{ lastSync.updated ?? 0 }}</strong>
            </div>
            <div class="ndrp-stat-item is-warning">
              <span class="ndrp-stat-label">最近清理</span>
              <strong class="ndrp-stat-value">{{ lastSync.deleted ?? 0 }}</strong>
            </div>
          </div>

          <div class="d-flex align-center justify-space-between flex-wrap ga-2">
            <div class="ndrp-meta-text">
              服务器：{{ config.navidrome_server || '未选择' }} · 最近同步：{{ lastSync.synced_at || '尚未同步' }}
            </div>
            <div class="d-flex align-center flex-wrap ga-2">
              <v-btn
                size="small"
                color="primary"
                variant="elevated"
                prepend-icon="mdi-sync"
                :loading="syncing"
                @click="syncNow"
              >
                立即同步电台
              </v-btn>
              <v-btn
                size="small"
                variant="outlined"
                prepend-icon="mdi-cog-outline"
                @click="emit('switch')"
              >
                插件设置
              </v-btn>
            </div>
          </div>
        </div>

        <!-- 已同步电台列表 -->
        <div class="ndrp-card">
          <div class="d-flex align-center justify-space-between mb-3">
            <div class="ndrp-section-title">最近同步的电台列表</div>
            <v-chip size="x-small" color="info" variant="tonal">
              {{ radios.length }} 个
            </v-chip>
          </div>

          <div v-if="radios.length === 0" class="text-center py-6 ndrp-meta-text">
            暂无同步记录，配置好 Navidrome 服务器和电台源后点击上方「立即同步电台」。
          </div>

          <div v-else class="ndrp-radio-list">
            <div v-for="(item, idx) in radios" :key="idx" class="ndrp-radio-row">
              <div class="ndrp-radio-name">{{ item.name }}</div>
              <div class="ndrp-radio-url">{{ item.stream_url }}</div>
            </div>
          </div>
        </div>
      </div>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'

const props = defineProps({
  api: { type: Object, required: true },
})

const emit = defineEmits(['close', 'switch'])

const loading = ref(false)
const syncing = ref(false)
const toast = reactive({ type: 'success', msg: '' })
const config = reactive({
  enabled: false,
  navidrome_server: '',
})
const lastSync = reactive({
  total: 0,
  added: 0,
  updated: 0,
  deleted: 0,
  synced_at: '',
})
const radios = ref([])

function applySyncSummary(summary) {
  if (!summary || typeof summary !== 'object') return
  lastSync.total = summary.total ?? 0
  lastSync.added = summary.added ?? 0
  lastSync.updated = summary.updated ?? 0
  lastSync.deleted = summary.deleted ?? 0
  lastSync.synced_at = summary.synced_at || ''
  radios.value = Array.isArray(summary.radios) ? summary.radios : []
}

async function loadStatus() {
  loading.value = true
  try {
    const res = await props.api.get('plugin/NavidromeRadioPro/status')
    if (res?.success && res.data) {
      Object.assign(config, res.data.config || {})
      applySyncSummary(res.data.last_sync || {})
    }
  } catch (err) {
    toast.type = 'error'
    toast.msg = `加载失败: ${err?.message || err}`
  } finally {
    loading.value = false
  }
}

async function syncNow() {
  syncing.value = true
  toast.msg = ''
  try {
    const res = await props.api.post('plugin/NavidromeRadioPro/sync_now')
    toast.type = res?.success ? 'success' : 'error'
    toast.msg = res?.message || (res?.success ? '同步成功' : '同步失败')
    if (res?.data) applySyncSummary(res.data)
  } catch (err) {
    toast.type = 'error'
    toast.msg = `请求失败: ${err?.message || err}`
  } finally {
    syncing.value = false
  }
}

onMounted(loadStatus)
</script>

<style scoped>
.ndrp-shell {
  --ndrp-bg: #f8fafc;
  --ndrp-surface: #ffffff;
  --ndrp-surface-2: #f1f5f9;
  --ndrp-border: #e2e8f0;
  --ndrp-border-strong: #cbd5e1;
  --ndrp-text: #0f172a;
  --ndrp-muted: #475569;
  --ndrp-primary: #0284c7;
  --ndrp-accent: #16a34a;
  --ndrp-font-sans: 'IBM Plex Sans', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, -apple-system, sans-serif;
  --ndrp-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  background: var(--ndrp-bg);
  color: var(--ndrp-text);
  font-family: var(--ndrp-font-sans);
  border: 1px solid var(--ndrp-border);
  border-radius: 14px;
  padding: 16px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  width: 100%;
  box-sizing: border-box;
}

.ndrp-shell[data-theme='dark'] {
  --ndrp-bg: #0f172a;
  --ndrp-surface: #1b2336;
  --ndrp-surface-2: #243047;
  --ndrp-border: #2e3b55;
  --ndrp-border-strong: #475569;
  --ndrp-text: #f8fafc;
  --ndrp-muted: #94a3b8;
  --ndrp-primary: #38bdf8;
  --ndrp-accent: #22c55e;
}

.ndrp-theme-provider { background: transparent; width: 100%; }

.ndrp-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-bottom: 12px;
  border-radius: 10px;
  background: var(--ndrp-surface);
  border: 1px solid var(--ndrp-border);
}

.ndrp-header-brand { display: flex; align-items: center; gap: 12px; }

.ndrp-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--ndrp-font-mono);
  font-weight: 700;
  font-size: 12px;
  color: var(--ndrp-primary);
  background: var(--ndrp-surface-2);
  border: 1px solid var(--ndrp-border-strong);
}

.ndrp-eyebrow {
  font-family: var(--ndrp-font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--ndrp-muted);
}

.ndrp-header-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--ndrp-text);
  display: flex;
  align-items: center;
  flex-wrap: wrap;
}

.ndrp-main-pane {
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--ndrp-border);
  background: var(--ndrp-surface);
  overflow-y: auto;
  max-height: 78vh;
}

.ndrp-card {
  background: var(--ndrp-bg);
  border: 1px solid var(--ndrp-border);
  border-radius: 10px;
  padding: 14px 16px;
}

.ndrp-section-title { font-size: 14px; font-weight: 600; color: var(--ndrp-text); }
.ndrp-stats-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; }

.ndrp-stat-item {
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--ndrp-surface-2);
  border: 1px solid var(--ndrp-border);
}

.ndrp-stat-item.is-success { border-left: 3px solid var(--ndrp-accent); }
.ndrp-stat-item.is-info { border-left: 3px solid var(--ndrp-primary); }
.ndrp-stat-item.is-warning { border-left: 3px solid #f59e0b; }
.ndrp-stat-label { display: block; font-size: 11px; color: var(--ndrp-muted); }

.ndrp-stat-value {
  display: block;
  font-family: var(--ndrp-font-mono);
  font-variant-numeric: tabular-nums;
  font-size: 20px;
  font-weight: 700;
  color: var(--ndrp-text);
  margin-top: 2px;
}

.ndrp-meta-text { font-size: 12px; color: var(--ndrp-muted); }
.ndrp-radio-list { display: flex; flex-direction: column; gap: 6px; max-height: 300px; overflow-y: auto; }

.ndrp-radio-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 12px;
  border-radius: 7px;
  background: var(--ndrp-surface-2);
  border: 1px solid var(--ndrp-border);
}

.ndrp-radio-name { font-size: 13px; font-weight: 600; color: var(--ndrp-text); white-space: nowrap; }
.ndrp-radio-url { font-family: var(--ndrp-font-mono); font-size: 11px; color: var(--ndrp-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

@media (prefers-reduced-motion: reduce) {
  .ndrp-shell * { transition: none !important; }
}
</style>
