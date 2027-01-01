<template>
  <div ref="rootRef" class="p115-config-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="p115-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="p115-header-bar">
        <div class="p115-header-brand">
          <div class="p115-brand-badge">115</div>
          <div>
            <div class="p115-eyebrow">115 CLOUD DISK PRO 2 · CONFIG</div>
            <div class="p115-header-title">115网盘Pro2 - 插件配置</div>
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

      <!-- 主内容区 -->
      <div class="p115-main-pane">
        <div class="p115-card mb-3">
          <div class="p115-section-title mb-3">账号授权与扫码登录</div>
          <div class="p115-auth-row">
            <div class="p115-switch-box">
              <div>
                <strong>启用插件</strong>
                <span>开启 115网盘Pro2 独立存储模块</span>
              </div>
              <v-switch v-model="draft.enabled" color="primary" hide-details />
            </div>
            <div class="p115-qr-box">
              <v-select
                v-model="draft.qr_app"
                :items="appOptions"
                item-title="title"
                item-value="value"
                label="扫码登录终端"
                variant="outlined"
                density="compact"
                hide-details
                class="flex-grow-1"
              />
              <v-btn
                color="primary"
                variant="elevated"
                prepend-icon="mdi-qrcode-scan"
                :loading="qrBusy"
                @click="startQrLogin"
              >
                扫码
              </v-btn>
            </div>
          </div>

          <div class="mt-4">
            <v-textarea
              v-model="draft.cookie"
              label="115 Cookie"
              rows="2"
              auto-grow
              clearable
              variant="outlined"
              hint="可直接粘贴 Cookie，或上方选择终端后点「扫码」，扫码确认会自动填入并保存"
              persistent-hint
            />
          </div>
        </div>

        <div class="p115-card mb-3">
          <div class="p115-switch-box mb-3">
            <div>
              <strong>启用超时控制</strong>
              <span>自定义普通接口与慢操作（秒传/上传/批量）的网络超时时间</span>
            </div>
            <v-switch v-model="draft.timeout_enabled" color="primary" hide-details />
          </div>

          <v-row v-if="draft.timeout_enabled" dense>
            <v-col cols="6" md="3">
              <v-text-field v-model.number="draft.timeout_default_connect" type="number" label="普通-连接超时(秒)" variant="outlined" density="compact" />
            </v-col>
            <v-col cols="6" md="3">
              <v-text-field v-model.number="draft.timeout_default_pool" type="number" label="普通-连接池超时(秒)" variant="outlined" density="compact" />
            </v-col>
            <v-col cols="6" md="3">
              <v-text-field v-model.number="draft.timeout_default_read" type="number" label="普通-读取超时(秒)" variant="outlined" density="compact" />
            </v-col>
            <v-col cols="6" md="3">
              <v-text-field v-model.number="draft.timeout_default_write" type="number" label="普通-写入超时(秒)" variant="outlined" density="compact" />
            </v-col>
            <v-col cols="6" md="3">
              <v-text-field v-model.number="draft.timeout_slow_connect" type="number" label="慢操作-连接超时(秒)" variant="outlined" density="compact" />
            </v-col>
            <v-col cols="6" md="3">
              <v-text-field v-model.number="draft.timeout_slow_pool" type="number" label="慢操作-连接池超时(秒)" variant="outlined" density="compact" />
            </v-col>
            <v-col cols="6" md="3">
              <v-text-field v-model.number="draft.timeout_slow_read" type="number" label="慢操作-读取超时(秒)" variant="outlined" density="compact" />
            </v-col>
            <v-col cols="6" md="3">
              <v-text-field v-model.number="draft.timeout_slow_write" type="number" label="慢操作-写入超时(秒)" variant="outlined" density="compact" />
            </v-col>
          </v-row>
        </div>

        <v-alert type="info" variant="tonal" density="compact">
          <div>• 所有操作均为 Cookie 接口调用，请确保 Cookie 有效</div>
          <div>• 支持多账号隔离：如需第二个 115 账号可与「115网盘Pro」同时安装</div>
        </v-alert>
      </div>

      <!-- 底部操作栏 -->
      <div class="p115-footer-bar">
        <v-btn color="info" variant="tonal" prepend-icon="mdi-database-eye-outline" @click="emit('switch')">
          查看数据
        </v-btn>
        <div class="d-flex ga-3">
          <v-btn variant="text" @click="emit('close')">关闭</v-btn>
          <v-btn color="primary" variant="elevated" prepend-icon="mdi-content-save" @click="handleSave">
            保存
          </v-btn>
        </div>
      </div>

      <v-dialog v-model="qrDialog" max-width="380" persistent>
        <v-card class="pa-5 text-center rounded-xl p115-qr-dialog">
          <div class="d-flex justify-space-between align-center mb-1">
            <div class="text-h6 font-weight-bold flex-grow-1 text-center pl-6">
              请用【115生活 App】扫码
            </div>
            <v-btn icon="mdi-close" variant="text" size="small" @click="closeQrDialog" />
          </div>
          <div class="text-caption text-medium-emphasis mb-4">
            Cookie 类型以所选终端为准（{{ draft.qr_app }}）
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
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'P115DiskPro2' },
  sourcePluginId: { type: String, default: '' },
  nativeSubscribe: { type: Function, default: null },
})
const emit = defineEmits(['save', 'close', 'switch'])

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
  el.style.maxWidth = 'min(1040px, 95vw)'
  el.style.width = 'min(1040px, 95vw)'
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth
  dialogContentEl.style.width = prevWidth
  dialogContentEl = null
}

const clone = v => JSON.parse(JSON.stringify(v || {}))
const draft = ref({
  enabled: false,
  cookie: '',
  qr_app: '115ipad',
  timeout_enabled: true,
  timeout_default_connect: 30,
  timeout_default_pool: 15,
  timeout_default_read: 60,
  timeout_default_write: 60,
  timeout_slow_connect: 30,
  timeout_slow_pool: 15,
  timeout_slow_read: 300,
  timeout_slow_write: 300,
  ...clone(props.initialConfig),
})
if (!draft.value.qr_app || draft.value.qr_app === 'web') {
  draft.value.qr_app = props.initialConfig?.qr_app || '115ipad'
}

watch(() => props.initialConfig, val => {
  draft.value = {
    ...draft.value,
    ...clone(val),
  }
}, { deep: true })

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
  { title: '安卓端 (qandroid)', value: 'qandroid' },
  { title: '鸿蒙端 (harmony)', value: 'harmony' },
]

const qrDialog = ref(false)
const qrBusy = ref(false)
const qrImg = ref('')
const qrStatus = ref('idle')
const qrMsg = ref('请扫码...')
let pollTimer = null

function stopPoll() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

onMounted(() => expandHostDialog())
onBeforeUnmount(() => {
  stopPoll()
  restoreHostDialog()
})

async function startQrLogin() {
  if (!props.api?.post || qrBusy.value) return
  stopPoll()
  qrBusy.value = true
  qrImg.value = ''
  qrStatus.value = 'loading'
  qrMsg.value = '正在获取二维码...'
  qrDialog.value = true
  try {
    const app = draft.value.qr_app || '115ipad'
    const res = await props.api.post(`plugin/${props.pluginId}/qr_start?app=${encodeURIComponent(app)}`)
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
      if (res.cookie) {
        draft.value.cookie = res.cookie
        draft.value.enabled = true
      }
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

function closeQrDialog() {
  stopPoll()
  qrDialog.value = false
}

function handleSave() {
  emit('save', clone(draft.value))
}
</script>

<style scoped>
.p115-config-shell {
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

.p115-config-shell[data-theme='dark'] {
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

.p115-header-bar {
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

.p115-header-title { font-size: 15px; font-weight: 600; color: var(--p115-text); }

.p115-main-pane {
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--p115-border);
  background: var(--p115-surface);
}

.p115-card {
  padding: 14px 16px;
  border-radius: 10px;
  border: 1px solid var(--p115-border);
  background: var(--p115-bg);
}

.p115-section-title { font-size: 14px; font-weight: 600; color: var(--p115-text); }
.p115-auth-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr); gap: 12px; align-items: center; }

.p115-switch-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 10px 14px;
  border-radius: 9px;
  border: 1px solid var(--p115-border);
  background: var(--p115-surface-2);
}

.p115-switch-box strong { display: block; font-size: 13px; color: var(--p115-text); }
.p115-switch-box span { display: block; margin-top: 2px; font-size: 11.5px; color: var(--p115-muted); }
.p115-qr-box { display: flex; align-items: center; gap: 10px; }

.p115-footer-bar {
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
  .p115-config-shell * { transition: none !important; }
}

@media (max-width: 760px) {
  .p115-config-shell { padding: 10px 12px; }
  .p115-auth-row { grid-template-columns: 1fr; }
}
</style>
