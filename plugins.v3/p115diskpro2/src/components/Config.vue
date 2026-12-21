<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'P115DiskPro2' },
  sourcePluginId: { type: String, default: '' },
  nativeSubscribe: { type: Function, default: null },
})
const emit = defineEmits(['save', 'close', 'switch'])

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

onBeforeUnmount(() => stopPoll())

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

<template>
  <v-card flat class="pa-4">
    <v-row dense align="center">
      <v-col cols="12" md="4">
        <v-switch v-model="draft.enabled" label="启用插件" color="primary" hide-details />
      </v-col>
      <v-col cols="12" md="8" class="d-flex align-center ga-2">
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
          size="large"
          :loading="qrBusy"
          @click="startQrLogin"
        >
          扫码
        </v-btn>
      </v-col>
    </v-row>

    <v-row dense class="mt-3">
      <v-col cols="12">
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
      </v-col>
    </v-row>

    <v-divider class="my-4" />

    <v-row dense align="center">
      <v-col cols="12">
        <v-switch v-model="draft.timeout_enabled" label="启用超时控制" color="primary" hide-details />
      </v-col>
    </v-row>

    <v-row v-if="draft.timeout_enabled" dense class="mt-2">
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

    <v-alert type="warning" variant="tonal" density="compact" class="mt-2">
      <div>• 所有操作均为 Cookie 接口调用，请确保 Cookie 有效</div>
      <div>• 支持多账号隔离：如需第二个 115 账号可同时安装「115网盘Pro2」</div>
    </v-alert>

    <div class="d-flex justify-space-between align-center mt-4">
      <v-btn color="info" variant="tonal" prepend-icon="mdi-database-eye" @click="emit('switch')">
        查看数据
      </v-btn>
      <div class="d-flex ga-2">
        <v-btn variant="text" @click="emit('close')">关闭</v-btn>
        <v-btn color="primary" variant="elevated" prepend-icon="mdi-content-save" @click="handleSave">
          保存
        </v-btn>
      </div>
    </div>

    <v-dialog v-model="qrDialog" max-width="380" persistent>
      <v-card class="pa-5 text-center rounded-xl">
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
  </v-card>
</template>
