<script setup>
import { computed, onMounted, ref } from 'vue'
import { useHostEnv } from '../hostEnv'
import '../styles.css'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'DockerManagerPro' },
})
const emit = defineEmits(['action', 'switch', 'close'])

const loading = ref(false)
const busyAction = ref('')
const toastMsg = ref('')
const { themeOverride, hostTheme, isShell } = useHostEnv()
const theme = computed({
  get: () => themeOverride.value ?? hostTheme.value,
  set: v => { themeOverride.value = v },
})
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
  toastMsg.value = '正在后台检测容器更新...'
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/check_updates`)
    toastMsg.value = res?.message || res?.summary || '检测已触发'
    setTimeout(fetchStatus, 1800)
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
  if (c.protected) return { text: '受保护', cls: 'pill-warn', canUpdate: false }
  if (upd?.has_update) return { text: '可更新', cls: 'pill-err', canUpdate: true }
  return { text: '正常', cls: 'pill-ok', canUpdate: false }
}

onMounted(() => fetchStatus())
</script>

<template>
  <div class="dmpro-root" :data-theme="theme" :data-host="isShell ? 'app' : 'web'">
    <div class="app-shell">
      <header class="topbar">
        <div class="brand">
          <div class="brand-badge">DK</div>
          <div>
            <div class="brand-title">Docker管理Pro</div>
            <div class="brand-sub">容器运行状态 · 镜像占用 · 升级记录</div>
          </div>
        </div>
        <div class="topbar-actions">
          <button type="button" class="btn btn-soft" @click="theme = theme === 'dark' ? 'light' : 'dark'">
            {{ theme === 'dark' ? '浅色' : '深色' }}
          </button>
          <button type="button" class="btn" @click="emit('switch')">配置</button>
        </div>
      </header>

      <div class="content-wrap">
        <div class="page-heading">
          <div>
            <div class="eyebrow">DOCKER MANAGER · RUNTIME STATUS</div>
            <h1>容器状态</h1>
            <div class="summary-line">
              <span v-if="data.docker_ok" class="summary-chip">
                <i class="status-dot is-on" />Docker 连接正常
              </span>
              <span v-else class="summary-chip is-warning">
                Docker 连接异常
              </span>
              <span class="summary-chip">容器总数 <b>{{ data.containers?.length || 0 }}</b></span>
              <span class="summary-chip">镜像占用 <b>{{ data.image_stats?.total_count || 0 }} / {{ data.image_stats?.total_size || '0 B' }}</b></span>
              <span class="summary-chip">悬空旧镜像 <b>{{ data.image_stats?.dangling_count || 0 }} / {{ data.image_stats?.dangling_size || '0 B' }}</b></span>
              <span class="summary-chip">发现更新 <b>{{ updatableCount }}</b></span>
            </div>
          </div>
          <div class="topbar-actions">
            <button type="button" class="btn btn-primary" :disabled="!!busyAction" @click="runCheckNow">
              {{ busyAction === 'check' ? '检测中...' : '立即检测/升级' }}
            </button>
            <button type="button" class="btn btn-warn" :disabled="!!busyAction" @click="runPruneNow">
              {{ busyAction === 'prune' ? '清理中...' : '清理旧镜像' }}
            </button>
            <button type="button" class="btn" :disabled="loading" @click="fetchStatus">
              {{ loading ? '正在读取...' : '刷新数据' }}
            </button>
          </div>
        </div>

        <div v-if="toastMsg" class="notice-bar">{{ toastMsg }}</div>
        <div v-if="!data.docker_ok && data.docker_errors?.length" class="notice-bar notice-err">
          <div v-for="err in data.docker_errors" :key="err">{{ err }}</div>
        </div>

        <section class="panel">
          <div class="section-heading">
            <div>
              <span class="section-kicker">01 · CONTAINERS</span>
              <h2>容器列表</h2>
              <p>固定高度内部滚动；若显示红色「可更新」，可直接点击触发单容器升级</p>
            </div>
          </div>

          <div class="table-scroll">
            <table>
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
                  <td style="white-space: nowrap; font-weight: 600;">{{ c.display_name || c.name }}</td>
                  <td style="max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" :title="c.image">
                    {{ c.image }}
                  </td>
                  <td style="white-space: nowrap; color: var(--muted);">{{ c.status }}</td>
                  <td>
                    <span
                      class="pill"
                      :class="badgeInfo(c).cls"
                      @click="badgeInfo(c).canUpdate ? updateOne(c) : null"
                    >
                      {{ busyAction === `up:${c.name}` ? '升级中...' : badgeInfo(c).text }}
                    </span>
                  </td>
                </tr>
                <tr v-if="!data.containers?.length">
                  <td colspan="4" style="text-align: center; color: var(--muted); padding: 20px;">暂无容器数据</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="panel">
          <div class="section-heading">
            <div>
              <span class="section-kicker">02 · HISTORY</span>
              <h2>最近运行记录</h2>
            </div>
          </div>

          <div class="table-scroll table-scroll-sm">
            <table>
              <thead>
                <tr>
                  <th>时间</th>
                  <th>触发方式</th>
                  <th>结果</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(h, idx) in data.history" :key="idx">
                  <td style="white-space: nowrap;">{{ h.time }}</td>
                  <td style="white-space: nowrap;">{{ h.trigger }}</td>
                  <td>{{ h.summary }}</td>
                </tr>
                <tr v-if="!data.history?.length">
                  <td colspan="3" style="text-align: center; color: var(--muted); padding: 18px;">暂无运行记录</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>
