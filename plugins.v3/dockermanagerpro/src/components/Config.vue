<script setup>
import { onMounted, ref, watch } from 'vue'

const props = defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'DockerManagerPro' },
})
const emit = defineEmits(['save', 'close', 'switch'])

const clone = v => JSON.parse(JSON.stringify(v || {}))
const draft = ref({
  enabled: false,
  socket_path: '/var/run/docker.sock',
  schedule: '04:00',
  auto_update: false,
  cleanup_after_update: true,
  prune_unused_all: false,
  include_containers: [],
  exclude_containers: ['qbittorrent', 'redis', 'moviepilot'],
  notify_enabled: true,
  notify_on_empty: false,
  proxy: '',
  use_system_proxy: false,
  tg_bot_token: '',
  tg_chat_id: '',
  tg_notify_only: false,
  run_check_now: false,
  run_prune_now: false,
  ...clone(props.initialConfig),
})

watch(() => props.initialConfig, val => {
  draft.value = {
    ...draft.value,
    ...clone(val),
  }
}, { deep: true })

const containerOptions = ref([])
const showToken = ref(false)

async function loadOptions() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`)
    const data = res?.data ?? res ?? {}
    if (Array.isArray(data.container_options)) {
      containerOptions.value = data.container_options
    }
  } catch {
    // ignore if status endpoint unavailable
  }
}

onMounted(() => loadOptions())

function handleSave() {
  emit('save', clone(draft.value))
}
</script>

<template>
  <v-card variant="flat" class="pa-4 dm-config-card">
    <v-alert type="info" variant="tonal" density="compact" class="mb-4">
      前提：本机请在飞牛 Docker 挂载 /var/run/docker.sock:/var/run/docker.sock；远程飞牛可填 副机=tcp://IP:2375（逗号分隔多台）。插件会自动保护本机 moviepilot 自身不触发自我更新，远程 tcp:// 节点可正常升级。
    </v-alert>

    <v-row dense class="mb-2">
      <v-col cols="12" md="4">
        <v-switch v-model="draft.enabled" label="启用插件" color="primary" density="compact" hide-details />
      </v-col>
      <v-col cols="12" md="4">
        <v-switch v-model="draft.auto_update" label="检测到更新自动升级" color="primary" density="compact" hide-details />
      </v-col>
      <v-col cols="12" md="4">
        <v-switch v-model="draft.cleanup_after_update" label="任务后自动清理旧镜像" color="primary" density="compact" hide-details />
      </v-col>
    </v-row>

    <v-row dense class="mb-1">
      <v-col cols="12" md="6">
        <v-text-field
          v-model="draft.socket_path"
          label="Docker 连接地址（支持多台，逗号分隔）"
          placeholder="/var/run/docker.sock, 副机=tcp://192.168.1.20:2375"
          variant="outlined"
          density="compact"
        />
      </v-col>
      <v-col cols="12" md="6">
        <v-text-field
          v-model="draft.schedule"
          label="定时计划（小时 / 时间 / Cron）"
          placeholder="例如：04:00 或 1 或 0 * * * *"
          variant="outlined"
          density="compact"
        />
      </v-col>
    </v-row>

    <v-row dense class="mb-1">
      <v-col cols="12" md="6">
        <v-combobox
          v-model="draft.include_containers"
          :items="containerOptions"
          item-title="title"
          item-value="value"
          :return-object="false"
          :label="`容器白名单（已选 ${draft.include_containers?.length || 0} 个，留空=全部）`"
          placeholder="留空则检查全部容器"
          multiple
          clearable
          variant="outlined"
          density="compact"
          class="dm-singleline-select"
        />
      </v-col>
      <v-col cols="12" md="6">
        <v-combobox
          v-model="draft.exclude_containers"
          :items="containerOptions"
          item-title="title"
          item-value="value"
          :return-object="false"
          :label="`容器黑名单（已选 ${draft.exclude_containers?.length || 0} 个，跳过不升级）`"
          placeholder="例如：qbittorrent, redis, moviepilot"
          multiple
          clearable
          variant="outlined"
          density="compact"
          class="dm-singleline-select"
        />
      </v-col>
    </v-row>

    <v-row dense class="mb-2">
      <v-col cols="12" md="4">
        <v-switch v-model="draft.prune_unused_all" label="清理全部未使用镜像（默认仅悬空）" color="warning" density="compact" hide-details />
      </v-col>
      <v-col cols="12" md="4">
        <v-switch v-model="draft.run_check_now" label="保存后立即检测/升级一次" color="primary" density="compact" hide-details />
      </v-col>
      <v-col cols="12" md="4">
        <v-switch v-model="draft.run_prune_now" label="保存后立即清理镜像一次" color="primary" density="compact" hide-details />
      </v-col>
    </v-row>

    <v-divider class="my-2" />

    <v-row dense class="mb-2">
      <v-col cols="12" md="4">
        <v-switch v-model="draft.notify_enabled" label="启用通知" color="primary" density="compact" hide-details />
      </v-col>
      <v-col cols="12" md="4">
        <v-switch v-model="draft.notify_on_empty" label="无更新/无清理也通知" color="primary" density="compact" hide-details />
      </v-col>
      <v-col cols="12" md="4">
        <v-switch v-model="draft.use_system_proxy" label="使用系统代理" color="primary" density="compact" hide-details />
      </v-col>
    </v-row>

    <v-row dense class="mb-1">
      <v-col cols="12" md="4">
        <v-text-field
          v-model="draft.proxy"
          label="自定义代理（可选）"
          placeholder="http://10.0.0.100:7890"
          variant="outlined"
          density="compact"
        />
      </v-col>
      <v-col cols="12" md="4">
        <div class="d-flex align-start ga-2">
          <v-text-field
            v-model="draft.tg_bot_token"
            label="TG 机器人 Token（可选）"
            :type="showToken ? 'text' : 'password'"
            variant="outlined"
            density="compact"
            class="flex-grow-1"
          />
          <v-btn
            variant="outlined"
            size="small"
            height="40"
            @click="showToken = !showToken"
          >
            {{ showToken ? '隐藏' : '显示' }}
          </v-btn>
        </div>
      </v-col>
      <v-col cols="12" md="4">
        <v-text-field
          v-model="draft.tg_chat_id"
          label="TG Chat ID（可选）"
          variant="outlined"
          density="compact"
        />
      </v-col>
    </v-row>

    <v-row dense class="mb-2">
      <v-col cols="12" md="8">
        <v-switch
          v-model="draft.tg_notify_only"
          label="TG 仅发通知（不轮询命令，多机共用同一 Bot 时副机开启）"
          color="primary"
          density="compact"
          hide-details
        />
      </v-col>
    </v-row>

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
  </v-card>
</template>

<style scoped>
.dm-singleline-select :deep(.v-field__input) {
  flex-wrap: nowrap !important;
  overflow-x: auto !important;
  overflow-y: hidden !important;
  max-height: 40px !important;
  scrollbar-width: none;
}
.dm-singleline-select :deep(.v-field__input::-webkit-scrollbar) {
  display: none;
}
.dm-singleline-select :deep(.v-combobox__selection),
.dm-singleline-select :deep(.v-select__selection) {
  white-space: nowrap !important;
  flex-shrink: 0 !important;
}
</style>
