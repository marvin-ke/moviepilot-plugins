<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useHostEnv } from '../hostEnv'
import '../styles.css'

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
const openMenu = ref('')
const { themeOverride, hostTheme, isShell } = useHostEnv()
const theme = computed({
  get: () => themeOverride.value ?? hostTheme.value,
  set: v => { themeOverride.value = v },
})

const includeSummary = computed(() => {
  const list = draft.value.include_containers || []
  if (!list.length) return '留空 = 检查全部容器'
  return `已选 ${list.length} 个（${list.slice(0, 2).join(', ')}${list.length > 2 ? ' ...' : ''}）`
})

const excludeSummary = computed(() => {
  const list = draft.value.exclude_containers || []
  if (!list.length) return '未选择（不跳过）'
  return `已选 ${list.length} 个（${list.slice(0, 2).join(', ')}${list.length > 2 ? ' ...' : ''}）`
})

function toggleOption(field, value) {
  const arr = Array.isArray(draft.value[field]) ? [...draft.value[field]] : []
  const idx = arr.indexOf(value)
  if (idx >= 0) arr.splice(idx, 1)
  else arr.push(value)
  draft.value[field] = arr
}

function isSelected(field, value) {
  return Array.isArray(draft.value[field]) && draft.value[field].includes(value)
}

function onDocClick(e) {
  if (!e.target?.closest?.('.dmpro-dropdown-anchor')) {
    openMenu.value = ''
  }
}

async function loadOptions() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`)
    const data = res?.data ?? res ?? {}
    if (Array.isArray(data.container_options)) {
      containerOptions.value = data.container_options
    }
  } catch {
    // ignore
  }
}

onMounted(() => {
  document.addEventListener('click', onDocClick)
  loadOptions()
})

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocClick)
})

function handleSave() {
  emit('save', clone(draft.value))
}
</script>

<template>
  <div class="dmpro-root" :data-theme="theme" :data-host="isShell ? 'app' : 'web'">
    <div class="app-shell">
      <header class="topbar">
        <div class="brand">
          <div class="brand-badge">DK</div>
          <div>
            <div class="brand-title">Docker管理Pro</div>
            <div class="brand-sub">多节点容器检测升级与镜像清理</div>
          </div>
        </div>
        <div class="topbar-actions">
          <button type="button" class="btn btn-soft" @click="theme = theme === 'dark' ? 'light' : 'dark'">
            {{ theme === 'dark' ? '浅色' : '深色' }}
          </button>
          <button type="button" class="btn" @click="emit('switch')">状态数据</button>
          <button type="button" class="btn" @click="emit('close')">关闭</button>
          <button type="button" class="btn btn-primary" @click="handleSave">保存设置</button>
        </div>
      </header>

      <div class="content-wrap">
        <section class="panel">
          <div class="section-heading">
            <div>
              <span class="section-kicker">01 · GENERAL</span>
              <h2>基础与定时设置</h2>
              <p>本机挂载 /var/run/docker.sock；远程节点支持 副机=tcp://IP:2375（自动保护本机 MP）</p>
            </div>
          </div>

          <div class="config-grid">
            <label class="setting-row">
              <span><strong>启用插件</strong><small>按定时计划自动检测与清理。</small></span>
              <input v-model="draft.enabled" type="checkbox" role="switch" /><i class="switch" />
            </label>
            <label class="setting-row">
              <span><strong>检测到更新自动升级</strong><small>发现新版镜像自动重建容器并失败回滚。</small></span>
              <input v-model="draft.auto_update" type="checkbox" role="switch" /><i class="switch" />
            </label>
            <label class="setting-row">
              <span><strong>任务后自动清理旧镜像</strong><small>升级完成后自动清理多余旧镜像释放空间。</small></span>
              <input v-model="draft.cleanup_after_update" type="checkbox" role="switch" /><i class="switch" />
            </label>
            <label class="setting-row">
              <span><strong>清理全部未使用镜像</strong><small>开启后将清理所有未被容器引用的旧镜像。</small></span>
              <input v-model="draft.prune_unused_all" type="checkbox" role="switch" /><i class="switch" />
            </label>

            <div class="config-field">
              <label>Docker 连接地址（支持多台，逗号分隔）</label>
              <input
                v-model="draft.socket_path"
                type="text"
                placeholder="/var/run/docker.sock, 副机=tcp://192.168.1.20:2375"
              />
            </div>

            <div class="config-field">
              <label>定时计划（小时 / 时间 / Cron）</label>
              <input
                v-model="draft.schedule"
                type="text"
                placeholder="例如：04:00 或 1 或 0 * * * *"
              />
            </div>
          </div>
        </section>

        <section class="panel">
          <div class="section-heading">
            <div>
              <span class="section-kicker">02 · CONTAINERS</span>
              <h2>容器黑白名单</h2>
              <p>单行下拉勾选，留空代表检测全部容器（支持多主机独立选择）</p>
            </div>
          </div>

          <div class="config-grid">
            <div class="config-field dmpro-dropdown-anchor">
              <label>容器白名单（已选 {{ draft.include_containers?.length || 0 }} 个）</label>
              <button
                type="button"
                class="dropdown-trigger"
                @click.stop="openMenu = openMenu === 'include' ? '' : 'include'"
              >
                <span class="dropdown-trigger-text" :class="{ 'dropdown-trigger-muted': !(draft.include_containers?.length) }">
                  {{ includeSummary }}
                </span>
                <span>{{ openMenu === 'include' ? '▴' : '▾' }}</span>
              </button>
              <div v-if="openMenu === 'include'" class="dropdown-menu">
                <div v-if="draft.include_containers?.length" class="dropdown-item" @click="draft.include_containers = []">
                  <span style="color: var(--error); font-weight: 600;">清空已选（恢复全部）</span>
                </div>
                <label v-for="item in containerOptions" :key="item.value" class="dropdown-item">
                  <input
                    type="checkbox"
                    :checked="isSelected('include_containers', item.value)"
                    @change="toggleOption('include_containers', item.value)"
                  />
                  <span>{{ item.title }}</span>
                </label>
                <div v-if="!containerOptions.length" class="dropdown-item">
                  <span style="color: var(--muted);">暂无容器列表（请先保存连接地址）</span>
                </div>
              </div>
            </div>

            <div class="config-field dmpro-dropdown-anchor">
              <label>容器黑名单（已选 {{ draft.exclude_containers?.length || 0 }} 个）</label>
              <button
                type="button"
                class="dropdown-trigger"
                @click.stop="openMenu = openMenu === 'exclude' ? '' : 'exclude'"
              >
                <span class="dropdown-trigger-text" :class="{ 'dropdown-trigger-muted': !(draft.exclude_containers?.length) }">
                  {{ excludeSummary }}
                </span>
                <span>{{ openMenu === 'exclude' ? '▴' : '▾' }}</span>
              </button>
              <div v-if="openMenu === 'exclude'" class="dropdown-menu">
                <div v-if="draft.exclude_containers?.length" class="dropdown-item" @click="draft.exclude_containers = []">
                  <span style="color: var(--error); font-weight: 600;">清空黑名单</span>
                </div>
                <label v-for="item in containerOptions" :key="item.value" class="dropdown-item">
                  <input
                    type="checkbox"
                    :checked="isSelected('exclude_containers', item.value)"
                    @change="toggleOption('exclude_containers', item.value)"
                  />
                  <span>{{ item.title }}</span>
                </label>
                <div v-if="!containerOptions.length" class="dropdown-item">
                  <span style="color: var(--muted);">暂无容器列表（请先保存连接地址）</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section class="panel">
          <div class="section-heading">
            <div>
              <span class="section-kicker">03 · NOTIFY &amp; ACTIONS</span>
              <h2>通知、代理与 TG 机器人</h2>
              <p>支持独立 Bot 或多台副机共用同一 Bot（副机开启「仅发通知」防冲突）</p>
            </div>
          </div>

          <div class="config-grid">
            <label class="setting-row">
              <span><strong>启用通知</strong><small>发现更新或升级完成后发送汇总通知。</small></span>
              <input v-model="draft.notify_enabled" type="checkbox" role="switch" /><i class="switch" />
            </label>
            <label class="setting-row">
              <span><strong>无更新/无清理也通知</strong><small>每次定时任务结束均发送状态报告。</small></span>
              <input v-model="draft.notify_on_empty" type="checkbox" role="switch" /><i class="switch" />
            </label>
            <label class="setting-row">
              <span><strong>使用系统代理</strong><small>使用 MoviePilot 系统设置中的代理服务器（推荐开启）。</small></span>
              <input v-model="draft.use_system_proxy" type="checkbox" role="switch" /><i class="switch" />
            </label>
            <label class="setting-row">
              <span><strong>TG 仅发通知（不轮询命令）</strong><small>多台共用同一 Bot Token 时副机开启防冲突。</small></span>
              <input v-model="draft.tg_notify_only" type="checkbox" role="switch" /><i class="switch" />
            </label>

            <div class="config-field">
              <label>自定义代理（可选）</label>
              <input v-model="draft.proxy" type="text" placeholder="http://10.0.0.100:7890" />
              <small>用于查询远端镜像与 TG 机器人通知；开启「使用系统代理」时忽略此项。</small>
            </div>

            <div class="config-field">
              <label>TG Chat ID（可选）</label>
              <input v-model="draft.tg_chat_id" type="text" placeholder="例如：866309914" />
            </div>

            <div class="config-field config-wide">
              <label>TG 机器人 Token（可选）</label>
              <div class="password-control">
                <input
                  v-model="draft.tg_bot_token"
                  :type="showToken ? 'text' : 'password'"
                  placeholder="留空则默认走 MP 系统通知"
                />
                <button type="button" class="btn btn-inline" @click="showToken = !showToken">
                  {{ showToken ? '隐藏' : '显示' }}
                </button>
              </div>
            </div>

            <label class="setting-row">
              <span><strong>保存后立即检测/升级一次</strong><small>保存设置后立刻后台运行一次检测。</small></span>
              <input v-model="draft.run_check_now" type="checkbox" role="switch" /><i class="switch" />
            </label>
            <label class="setting-row">
              <span><strong>保存后立即清理镜像一次</strong><small>保存设置后立刻后台清理无用旧镜像。</small></span>
              <input v-model="draft.run_prune_now" type="checkbox" role="switch" /><i class="switch" />
            </label>
          </div>
        </section>

        <div class="settings-savebar">
          <button type="button" class="btn" @click="emit('switch')">查看数据</button>
          <div style="display: flex; gap: 8px;">
            <button type="button" class="btn" @click="emit('close')">关闭</button>
            <button type="button" class="btn btn-primary" @click="handleSave">保存</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
