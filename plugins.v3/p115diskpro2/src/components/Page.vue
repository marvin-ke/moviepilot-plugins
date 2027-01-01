<template>
  <div ref="rootRef" class="p115-page-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="p115-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="p115-page-header">
        <div class="p115-header-brand">
          <div class="p115-brand-badge">115</div>
          <div>
            <div class="p115-eyebrow">115 CLOUD DISK PRO 2 · STATUS</div>
            <div class="p115-page-title">
              115网盘Pro2 - 运行数据
              <v-chip size="x-small" :color="statusData.online ? 'success' : 'warning'" variant="tonal" class="ms-2">
                {{ statusData.online ? '在线' : '未就绪' }}
              </v-chip>
            </div>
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

      <div class="p115-page-body">
        <v-alert v-if="toastMsg" type="success" variant="tonal" density="compact" closable class="mb-3" @click:close="toastMsg = ''">
          {{ toastMsg }}
        </v-alert>

        <div class="p115-grid-2 mb-3">
          <div class="p115-card">
            <div class="d-flex justify-space-between align-center mb-3">
              <div class="p115-section-title">115 账户信息</div>
              <v-chip size="x-small" color="primary" variant="tonal">
                {{ statusData.vip_text }}
              </v-chip>
            </div>
            <div class="p115-meta-line">
              存储模块：{{ statusData.disk_name }} · 用户：{{ statusData.user_name }}（UID: {{ statusData.uid }}）
            </div>
            <div class="p115-meta-line mb-3">
              目录节点缓存：{{ statusData.dir_cache_cnt }} 条
            </div>
            <div v-if="statusData.total_bytes !== null">
              <div class="p115-meta-line mb-1">
                空间使用：{{ statusData.used_text }} / {{ statusData.total_text }}（剩余 {{ statusData.avail_text }}，{{ statusData.used_pct }}%）
              </div>
              <v-progress-linear :model-value="statusData.used_pct" color="primary" height="8" rounded />
            </div>
            <div v-else class="text-body-2 text-warning">
              {{ statusData.account_err || '未能获取空间容量' }}
            </div>
          </div>

          <div class="p115-card">
            <div class="d-flex justify-space-between align-center mb-3">
              <div class="p115-section-title">快捷扫码与缓存</div>
              <v-chip size="x-small" color="info" variant="tonal">
                扫码后自动保存
              </v-chip>
            </div>
            <div class="p115-meta-line mb-3">
              选择终端并扫码确认后，将自动保存 Cookie 并启用插件，无需额外点保存。
            </div>

            <div class="d-flex align-center ga-2 mb-3">
              <v-select
                v-model="selectedApp"
                :items="appOptions"
                item-title="title"
                item-value="value"
                density="compact"
                variant="outlined"
                hide-details
                class="flex-grow-1"
              />
              <v-btn color="primary" variant="elevated" prepend-icon="mdi-qrcode-scan" :loading="qrBusy" @click="startQrLogin">
                扫码
              </v-btn>
            </div>

            <div class="d-flex flex-wrap ga-2">
              <v-btn color="primary" variant="tonal" size="small" prepend-icon="mdi-delete-sweep" :loading="clearing" @click="clearCache">
                清理缓存
              </v-btn>
            </div>
          </div>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="p115-page-footer">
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

      <v-dialog v-model="qrDialog" max-width="380" persistent>
        <v-card class="pa-5 text-center rounded-xl">
          <div class="d-flex justify-space-between align-center mb-1">
            <div class="text-h6 font-weight-bold flex-grow-1 text-center pl-6">
              请用【115生活 App】扫码
            </div>
            <v-btn icon="mdi-close" variant="text" size="small" @click="stopPoll(); qrDialog = false" />
          </div>
          <div class="text-caption text-medium-emphasis mb-4">
            Cookie 类型以所选终端为准（{{ selectedApp }}）
          </div>

          <div class="d-flex justify-center mb-4">
            <div class="bg-white pa-3 rounded-lg elevation-2" style="width: 236px; height: 236px; display: flex; align-items: center; justify-content: center;">
              <v-progress-circular v-if="qrStatus === 'loading'" indeterminate color="primary" />
              <img v-else-if="qrImg" :src="qrImg" alt="115 QR" style="width: 212px; height: 212px; display: block;" />
              <v-icon v-else icon="mdi-alert-circle-outline" color="error" size="48" />
            </div>
          </div>

          <v-btn
            block
            size="large"
            :color="qrStatus === 'success' ? 'success' : (qrStatus === 'error' ? 'error' : 'primary')"
            variant="elevated"
            @click="qrStatus === 'error' ? startQrLogin() : null"
          >
            {{ qrMsg }}
          </v-btn>
        </v-card>
      </v-dialog>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'P115DiskPro2' },
})
const emit = defineEmits(['action', 'switch', 'close'])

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
  el.style.maxWidth = 'min(1160px, 95vw)'
  el.style.width = 'min(1160px, 95vw)'
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth
  dialogContentEl.style.width = prevWidth
  dialogContentEl = null
}

const loading = ref(false)
const clearing = ref(false)
const statusData = ref({
  online: false,
  disk_name: '115网盘Pro2',
  uid: '-',
  user_name: '-',
  vip_text: '未知',
  total_text: '-',
  avail_text: '-',
  used_text: '-',
  used_pct: 0,
  account_err: '',
  dir_cache_cnt: 0,
  offline_total: 0,
  offline_running: 0,
  offline_done: 0,
  offline_failed: 0,
  offline_tasks: [],
  offline_err: '',
})

const selectedApp = ref('115ipad')
const appOptions = [
  { title: '115_苹果平板端 (115ipad)', value: '115ipad' },
  { title: '115_苹果端 (115ios)', value: '115ios' },
  { title: '115_安卓端 (115android)', value: '115android' },
  { title: '115生活_苹果端 (ios)', value: 'ios' },
  { title: '115生活_安卓端 (android)', value: 'android' },
  { title: '115生活_安卓电视端 (tv)', value: 'tv' },
  { title: '115生活_微信小程序端 (wechatmini)', value: 'wechatmini' },
  { title: '115生活_支付宝小程序 (alipaymini)', value: 'alipaymini' },
  { title: '网页端 (web)', value: 'web' },
]

const qrDialog = ref(false)
const qrBusy = ref(false)
const qrImg = ref('')
const qrStatus = ref('idle')
const qrMsg = ref('请扫码...')
const toastMsg = ref('')
let pollTimer = null

function stopPoll() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

onBeforeUnmount(() => {
  stopPoll()
  restoreHostDialog()
})

async function fetchStatus() {
  if (!props.api?.get) return
  loading.value = true
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`)
    if (res && res.success) {
      statusData.value = res
    }
  } finally {
    loading.value = false
  }
}

async function clearCache() {
  if (!props.api?.post || clearing.value) return
  clearing.value = true
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/clear_cache`)
    toastMsg.value = res?.message || '缓存已清理'
    await fetchStatus()
  } finally {
    clearing.value = false
  }
}

async function startQrLogin() {
  if (!props.api?.post || qrBusy.value) return
  stopPoll()
  qrBusy.value = true
  qrImg.value = ''
  qrStatus.value = 'loading'
  qrMsg.value = '正在获取二维码...'
  qrDialog.value = true
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/qr_start?app=${encodeURIComponent(selectedApp.value)}`)
    if (res && res.success && res.img_b64) {
      qrImg.value = res.img_b64
      qrStatus.value = res.status || 'waiting'
      qrMsg.value = res.message || '请扫码...'
      pollTimer = setInterval(pollQrStatus, 2000)
    } else {
      qrStatus.value = 'error'
      qrMsg.value = (res && res.message) || '获取二维码失败'
    }
  } catch (err) {
    qrStatus.value = 'error'
    qrMsg.value = `请求失败: ${err?.message || err}`
  } finally {
    qrBusy.value = false
  }
}

async function pollQrStatus() {
  if (!qrDialog.value || !props.api?.get) {
    stopPoll()
    return
  }
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/qr_status`)
    if (!res) return
    qrStatus.value = res.status || 'waiting'
    qrMsg.value = res.message || '请扫码...'
    if (res.status === 'success') {
      stopPoll()
      await fetchStatus()
      setTimeout(() => {
        qrDialog.value = false
      }, 900)
    } else if (res.status === 'error') {
      stopPoll()
    }
  } catch {
    // ignore transient poll errors
  }
}

onMounted(() => {
  expandHostDialog()
  fetchStatus()
})
</script>

<style scoped>
.p115-page-shell {
  --p115-bg: #f8fafc;
  --p115-surface: #ffffff;
  --p115-surface-2: #f1f5f9;
  --p115-border: #e2e8f0;
  --p115-border-strong: #cbd5e1;
  --p115-text: #0f172a;
  --p115-muted: #475569;
  --p115-primary: #0284c7;
  --p115-accent: #16a34a;
  --p115-font-sans: 'IBM Plex Sans', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, -apple-system, sans-serif;
  --p115-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px;
  box-sizing: border-box;
  border-radius: 14px;
  font-family: var(--p115-font-sans);
  color: var(--p115-text);
  background: var(--p115-bg);
  border: 1px solid var(--p115-border);
}

.p115-page-shell[data-theme='dark'] {
  --p115-bg: #0f172a;
  --p115-surface: #1b2336;
  --p115-surface-2: #243047;
  --p115-border: #2e3b55;
  --p115-border-strong: #475569;
  --p115-text: #f8fafc;
  --p115-muted: #94a3b8;
  --p115-primary: #38bdf8;
  --p115-accent: #22c55e;
}

.p115-theme-provider { display: flex; flex-direction: column; width: 100%; background: transparent; }

.p115-page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-bottom: 12px;
  border-radius: 10px;
  border: 1px solid var(--p115-border);
  background: var(--p115-surface);
}

.p115-header-brand { display: flex; align-items: center; gap: 12px; }

.p115-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: var(--p115-surface-2);
  border: 1px solid var(--p115-border-strong);
  color: var(--p115-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--p115-font-mono);
  font-weight: 700;
  font-size: 12px;
  flex-shrink: 0;
}

.p115-eyebrow {
  font-family: var(--p115-font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--p115-muted);
}

.p115-page-title { display: flex; align-items: center; font-size: 15px; font-weight: 600; color: var(--p115-text); }

.p115-page-body {
  height: auto;
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--p115-border);
  background: var(--p115-surface);
}

.p115-grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }

.p115-card {
  padding: 14px 16px;
  border-radius: 10px;
  border: 1px solid var(--p115-border);
  background: var(--p115-bg);
}

.p115-table-card { padding: 0; overflow: hidden; }
.p115-table-card :deep(.v-table) { background: transparent !important; }
.p115-table-card :deep(th) {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--p115-surface-2) !important;
  font-family: var(--p115-font-mono);
  font-size: 11px !important;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--p115-muted) !important;
}
.p115-table-card :deep(tbody tr:hover) { background: rgba(56, 189, 248, 0.06); }

.p115-section-title { display: flex; align-items: center; font-size: 14px; font-weight: 600; color: var(--p115-text); }
.p115-meta-line { font-size: 12.5px; color: var(--p115-muted); margin-bottom: 4px; font-variant-numeric: tabular-nums; }
.p115-task-name { white-space: normal; word-break: break-all; overflow-wrap: anywhere; padding-top: 8px !important; padding-bottom: 8px !important; }

.p115-page-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  margin-top: 12px;
  border-radius: 10px;
  border: 1px solid var(--p115-border);
  background: var(--p115-surface);
}

@media (prefers-reduced-motion: reduce) {
  .p115-page-shell * { transition: none !important; }
}

@media (max-width: 760px) {
  .p115-page-shell { padding: 10px 12px; }
  .p115-grid-2 { grid-template-columns: 1fr; }
}
</style>
