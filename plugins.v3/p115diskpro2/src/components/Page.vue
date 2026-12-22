<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'P115DiskPro2' },
})
const emit = defineEmits(['action', 'switch', 'close'])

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

onBeforeUnmount(() => stopPoll())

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
  fetchStatus()
})
</script>

<template>
  <div class="pa-3">
    <v-alert v-if="toastMsg" type="success" variant="tonal" density="compact" closable class="mb-3" @click:close="toastMsg = ''">
      {{ toastMsg }}
    </v-alert>

    <v-row dense>
      <v-col cols="12" md="6">
        <v-card variant="outlined" class="pa-4 h-100">
          <div class="d-flex justify-space-between align-center mb-2">
            <div class="text-subtitle-1 font-weight-bold">115 账户信息</div>
            <v-chip size="small" :color="statusData.online ? 'success' : 'warning'" variant="tonal">
              {{ statusData.online ? '在线' : '未就绪' }}
            </v-chip>
          </div>
          <div class="text-body-2 mb-1">
            存储模块：{{ statusData.disk_name }} | 用户：{{ statusData.user_name }}（UID: {{ statusData.uid }}）
          </div>
          <div class="text-body-2 mb-2">
            会员状态：{{ statusData.vip_text }} | 目录节点缓存：{{ statusData.dir_cache_cnt }} 条
          </div>
          <div v-if="statusData.total_bytes !== null">
            <div class="text-body-2 mb-1">
              空间使用：{{ statusData.used_text }} / {{ statusData.total_text }}（剩余 {{ statusData.avail_text }}，{{ statusData.used_pct }}%）
            </div>
            <v-progress-linear :model-value="statusData.used_pct" color="primary" height="8" rounded />
          </div>
          <div v-else class="text-body-2 text-warning">
            {{ statusData.account_err || '未能获取空间容量' }}
          </div>
        </v-card>
      </v-col>

      <v-col cols="12" md="6">
        <v-card variant="outlined" class="pa-4 h-100">
          <div class="d-flex justify-space-between align-center mb-2">
            <div class="text-subtitle-1 font-weight-bold">任务与缓存状态</div>
            <v-chip size="small" color="info" variant="tonal">
              进行中 {{ statusData.offline_running }} / 总计 {{ statusData.offline_total }}
            </v-chip>
          </div>
          <div class="text-body-2 mb-3">
            离线任务统计：总计 {{ statusData.offline_total }} | 进行中 {{ statusData.offline_running }} | 已完成 {{ statusData.offline_done }} | 失败 {{ statusData.offline_failed }}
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
            <v-btn color="primary" variant="elevated" :loading="qrBusy" @click="startQrLogin">
              扫码
            </v-btn>
          </div>

          <div class="d-flex flex-wrap ga-2">
            <v-btn color="primary" variant="tonal" size="small" prepend-icon="mdi-delete-sweep" :loading="clearing" @click="clearCache">
              清理缓存
            </v-btn>
            <v-btn variant="tonal" size="small" prepend-icon="mdi-refresh" :loading="loading" @click="fetchStatus">
              刷新状态
            </v-btn>
            <v-btn color="secondary" variant="tonal" size="small" prepend-icon="mdi-cog" @click="emit('switch')">
              插件设置
            </v-btn>
          </div>
        </v-card>
      </v-col>
    </v-row>

    <v-card variant="outlined" class="mt-3">
      <v-card-title class="text-subtitle-1">115 离线任务列表（最近 8 条）</v-card-title>
      <v-table density="compact">
        <thead>
          <tr>
            <th>任务名称</th>
            <th>大小</th>
            <th>状态</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="statusData.offline_err">
            <td colspan="3" class="text-center text-warning">{{ statusData.offline_err }}</td>
          </tr>
          <tr v-else-if="!statusData.offline_tasks?.length">
            <td colspan="3" class="text-center text-medium-emphasis">暂无 115 离线任务</td>
          </tr>
          <tr v-for="(item, idx) in statusData.offline_tasks" :key="idx">
            <td style="max-width: 360px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">{{ item.name }}</td>
            <td>{{ item.size }}</td>
            <td>
              <v-chip size="x-small" :color="item.color" variant="tonal">{{ item.label }}</v-chip>
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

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
  </div>
</template>
