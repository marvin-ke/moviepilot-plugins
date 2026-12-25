<script setup>
import { computed, onMounted, ref } from 'vue'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'DockerManagerPro' },
})
const emit = defineEmits(['action', 'switch', 'close'])

const loading = ref(false)
const busyAction = ref('')
const toastMsg = ref('')
const data = ref({
  docker_ok: false,
  docker_errors: [],
  containers: [],
  image_stats: { total_count: 0, total_size: '0 B', dangling_count: 0, dangling_size: '0 B' },
  updates: {},
  history: [],
})

const updatableCount = computed(() =>
  Object.values(data.value.updates || {}).filter(v => v && v.has_update).length
)

async function fetchStatus() {
  if (!props.api?.get) return
  loading.value = true
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`)
    data.value = res?.data ?? res ?? data.value
  } catch (err) {
    toastMsg.value = `加载失败: ${err?.message || err}`
  } finally {
    loading.value = false
  }
}

async function runCheckNow() {
  if (!props.api?.post || busyAction.value) return
  busyAction.value = 'check'
  toastMsg.value = '正在检测容器更新...'
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/check_updates`)
    toastMsg.value = res?.message || res?.summary || '检测完成'
    await fetchStatus()
  } catch (err) {
    toastMsg.value = `检测失败: ${err?.message || err}`
  } finally {
    busyAction.value = ''
  }
}

async function runPruneNow() {
  if (!props.api?.post || busyAction.value) return
  busyAction.value = 'prune'
  toastMsg.value = '正在清理旧镜像...'
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/prune_images`)
    toastMsg.value = res?.message || '清理完成'
    await fetchStatus()
  } catch (err) {
    toastMsg.value = `清理失败: ${err?.message || err}`
  } finally {
    busyAction.value = ''
  }
}

async function updateOne(c) {
  if (!props.api?.post || busyAction.value) return
  busyAction.value = `up:${c.name}`
  toastMsg.value = `正在升级 ${c.display_name || c.name}...`
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/update_container`, {
      name: c.name,
      host: c.host || '',
    })
    toastMsg.value = res?.message || (res?.ok ? '升级成功' : '升级失败')
    await fetchStatus()
  } catch (err) {
    toastMsg.value = `升级失败: ${err?.message || err}`
  } finally {
    busyAction.value = ''
  }
}

function badgeInfo(c) {
  const upd = (data.value.updates || {})[c.update_key || c.name] || (data.value.updates || {})[c.name]
  if (c.protected) return { text: '受保护', color: 'warning', canUpdate: false }
  if (upd?.has_update) return { text: '可更新', color: 'error', canUpdate: true }
  return { text: '正常', color: 'success', canUpdate: false }
}

onMounted(() => fetchStatus())
</script>

<template>
  <v-card variant="flat" class="pa-4">
    <div class="d-flex flex-wrap justify-space-between align-center ga-2 mb-3">
      <div class="d-flex flex-wrap ga-2">
        <v-btn
          color="primary"
          variant="elevated"
          size="small"
          prepend-icon="mdi-update"
          :loading="busyAction === 'check'"
          @click="runCheckNow"
        >
          立即检测/升级
        </v-btn>
        <v-btn
          color="warning"
          variant="tonal"
          size="small"
          prepend-icon="mdi-broom"
          :loading="busyAction === 'prune'"
          @click="runPruneNow"
        >
          清理旧镜像
        </v-btn>
        <v-btn
          variant="tonal"
          size="small"
          prepend-icon="mdi-refresh"
          :loading="loading"
          @click="fetchStatus"
        >
          刷新
        </v-btn>
      </div>
      <v-btn color="info" variant="tonal" size="small" prepend-icon="mdi-cog" @click="emit('switch')">
        配置
      </v-btn>
    </div>

    <v-alert v-if="toastMsg" type="info" variant="tonal" density="compact" closable class="mb-3" @click:close="toastMsg = ''">
      {{ toastMsg }}
    </v-alert>

    <v-alert v-if="!data.docker_ok && data.docker_errors?.length" type="error" variant="tonal" density="compact" class="mb-3">
      <div v-for="err in data.docker_errors" :key="err">{{ err }}</div>
    </v-alert>

    <v-row dense class="mb-3">
      <v-col cols="6" md="3">
        <v-card variant="outlined" class="pa-3">
          <div class="text-caption text-medium-emphasis">容器总数</div>
          <div class="text-h6">{{ data.containers?.length || 0 }}</div>
        </v-card>
      </v-col>
      <v-col cols="6" md="3">
        <v-card variant="outlined" class="pa-3">
          <div class="text-caption text-medium-emphasis">镜像总数 / 占用</div>
          <div class="text-h6">{{ data.image_stats?.total_count || 0 }} / {{ data.image_stats?.total_size || '0 B' }}</div>
        </v-card>
      </v-col>
      <v-col cols="6" md="3">
        <v-card variant="outlined" class="pa-3">
          <div class="text-caption text-medium-emphasis">悬空旧镜像</div>
          <div class="text-h6">{{ data.image_stats?.dangling_count || 0 }} / {{ data.image_stats?.dangling_size || '0 B' }}</div>
        </v-card>
      </v-col>
      <v-col cols="6" md="3">
        <v-card variant="outlined" class="pa-3">
          <div class="text-caption text-medium-emphasis">发现更新</div>
          <div class="text-h6">{{ updatableCount }}</div>
        </v-card>
      </v-col>
    </v-row>

    <v-card variant="outlined" class="mb-3">
      <v-card-title class="text-subtitle-2 py-2 px-3">容器列表</v-card-title>
      <v-table density="compact" height="320" fixed-header>
        <thead>
          <tr>
            <th>名称</th>
            <th>镜像</th>
            <th>状态</th>
            <th>更新</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="c in data.containers" :key="`${c.host}-${c.name}`">
            <td class="text-no-wrap">{{ c.display_name || c.name }}</td>
            <td style="max-width: 280px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" :title="c.image">
              {{ c.image }}
            </td>
            <td class="text-no-wrap">{{ c.status }}</td>
            <td class="text-no-wrap">
              <v-chip
                size="x-small"
                :color="badgeInfo(c).color"
                variant="tonal"
                :class="{ 'cursor-pointer': badgeInfo(c).canUpdate }"
                @click="badgeInfo(c).canUpdate ? updateOne(c) : null"
              >
                {{ busyAction === `up:${c.name}` ? '升级中...' : badgeInfo(c).text }}
              </v-chip>
            </td>
          </tr>
          <tr v-if="!data.containers?.length">
            <td colspan="4" class="text-center text-medium-emphasis py-4">暂无容器数据</td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <v-card variant="outlined">
      <v-card-title class="text-subtitle-2 py-2 px-3">最近运行记录</v-card-title>
      <v-table density="compact" height="170" fixed-header>
        <thead>
          <tr>
            <th>时间</th>
            <th>触发方式</th>
            <th>结果</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(h, idx) in data.history" :key="idx">
            <td class="text-no-wrap">{{ h.time }}</td>
            <td class="text-no-wrap">{{ h.trigger }}</td>
            <td>{{ h.summary }}</td>
          </tr>
          <tr v-if="!data.history?.length">
            <td colspan="3" class="text-center text-medium-emphasis py-4">暂无运行记录</td>
          </tr>
        </tbody>
      </v-table>
    </v-card>
  </v-card>
</template>
