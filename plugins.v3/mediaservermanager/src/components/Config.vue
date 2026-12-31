<template>
  <div ref="rootRef" class="ms-config-shell" :data-theme="theme">
    <v-theme-provider :theme="theme" class="ms-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ms-header-bar">
        <div class="ms-header-brand">
          <div class="ms-brand-badge" aria-hidden="true">
            <v-icon icon="mdi-database-refresh-outline" size="18" />
          </div>
          <div>
            <div class="ms-eyebrow">MEDIA SERVER MANAGER · CONFIG</div>
            <div class="ms-header-title">元数据刷新</div>
          </div>
        </div>
        <div class="d-flex align-center ga-1">
          <v-btn
            icon="mdi-close"
            size="small"
            variant="text"
            aria-label="关闭"
            class="ms-icon-btn"
            @click="emit('close')"
          />
        </div>
      </div>

      <v-alert v-if="!draft.enabled" class="mb-3" type="warning" variant="tonal" density="compact" icon="mdi-database-off-outline">
        插件当前未启用。你仍可编辑配置，启用后才会执行元数据刷新与入库事件监听。
      </v-alert>

      <v-alert v-if="actionMsg" class="mb-3" :type="actionType" variant="tonal" density="compact" closable @click:close="actionMsg = ''">
        {{ actionMsg }}
      </v-alert>

      <div class="ms-split-layout">
        <!-- 左侧竖向导航 -->
        <aside class="ms-side-nav">
          <button
            v-for="tab in navTabs"
            :key="tab.value"
            type="button"
            class="ms-nav-item"
            :class="{ 'is-active': activeTab === tab.value }"
            @click="activeTab = tab.value"
          >
            <v-icon :icon="tab.icon" size="19" class="ms-nav-icon" />
            <span class="ms-nav-text">{{ tab.title }}</span>
          </button>
        </aside>

        <!-- 右侧内容区 -->
        <div class="ms-main-pane">
          <div class="ms-main-scroll">
            <!-- Tab 1: 基础与调度 -->
            <template v-if="activeTab === 'base_tab'">
              <div class="ms-section-head">
                <div>
                  <div class="ms-section-title">基础与调度</div>
                  <div class="ms-section-desc">控制总开关、刷新范围、刷新模式与定时计划，支持一键立即执行或清理冷却游标。</div>
                </div>
                <div class="d-flex align-center flex-wrap ga-2">
                  <v-btn
                    size="small"
                    color="primary"
                    variant="tonal"
                    prepend-icon="mdi-play-circle-outline"
                    :loading="actionBusy === 'run_now'"
                    @click="runAction('run_now', '立即执行')"
                  >
                    立即执行
                  </v-btn>
                  <v-btn
                    size="small"
                    variant="outlined"
                    prepend-icon="mdi-broom"
                    :loading="actionBusy === 'clear_cooldown'"
                    @click="runAction('clear_cooldown', '清空冷却与游标')"
                  >
                    清空冷却/游标
                  </v-btn>
                </div>
              </div>

              <div class="ms-stats-strip mb-4">
                <div class="ms-stat-pill">
                  <span>累计运行</span>
                  <strong>{{ stats.total_runs || 0 }}</strong>
                </div>
                <div class="ms-stat-pill">
                  <span>累计刷新</span>
                  <strong>{{ stats.total_refreshed || 0 }}</strong>
                </div>
                <div class="ms-stat-pill">
                  <span>跳过完整/冷却</span>
                  <strong>{{ stats.total_skipped || 0 }}</strong>
                </div>
                <div class="ms-stat-pill">
                  <span>冷却缓存 / 游标</span>
                  <strong>{{ cooldownCount }} / {{ cursorCount }}</strong>
                </div>
              </div>

              <div class="ms-card mb-3">
                <div class="ms-setting-row ms-setting-row--featured">
                  <div>
                    <strong>启用插件</strong>
                    <span>开启媒体库元数据定时、入库事件与手动刷新总开关</span>
                  </div>
                  <v-switch v-model="draft.enabled" color="primary" hide-details />
                </div>

                <div class="ms-grid-2 mt-3">
                  <div class="ms-setting-row">
                    <div>
                      <strong>启用定时元数据刷新</strong>
                      <span>按下方指定时间或间隔自动触发元数据补缺/刷新</span>
                    </div>
                    <v-switch v-model="draft.meta_refresh_enabled" color="primary" hide-details />
                  </div>
                  <div class="ms-setting-row">
                    <div>
                      <strong>保存后立即执行一次</strong>
                      <span>点击底部「保存」后立即在后台执行一次</span>
                    </div>
                    <v-switch v-model="draft.meta_refresh_run_once" color="primary" hide-details />
                  </div>
                </div>
              </div>

              <div class="ms-card">
                <div class="ms-grid-2">
                  <v-select
                    v-model="draft.meta_refresh_scope"
                    :items="[
                      { title: '仅最新入库（按天数，不扫全库）（推荐）', value: 'recent' },
                      { title: '轻量游标巡检（大库分批补缺，不扫全库）', value: 'missing_scan' },
                      { title: '全部媒体库（触发所选库全量扫描）', value: 'library' },
                    ]"
                    label="刷新范围"
                    variant="outlined"
                    density="comfortable"
                    hint="推荐「仅最新入库」或「轻量游标巡检」"
                    persistent-hint
                  />
                  <v-text-field
                    v-if="isRecentScope"
                    v-model.number="draft.meta_refresh_days"
                    label="最新入库天数"
                    type="number"
                    min="1"
                    variant="outlined"
                    density="comfortable"
                    hint="仅刷新最近 N 天内入库条目，不扫描旧库"
                    persistent-hint
                  />
                  <v-select
                    v-else
                    v-model="draft.meta_refresh_mode"
                    :items="[
                      { title: '仅补全缺失（FullRefresh 不覆盖已有数据）（推荐）', value: 'missing' },
                      { title: '强制全量覆盖元数据与图片', value: 'full' },
                    ]"
                    label="元数据刷新模式"
                    variant="outlined"
                    density="comfortable"
                    hint="推荐「仅补全缺失」，不覆盖已有封面"
                    persistent-hint
                  />
                </div>

                <div v-if="isRecentScope" class="ms-grid-2 mt-4">
                  <v-select
                    v-model="draft.meta_refresh_mode"
                    :items="[
                      { title: '仅补全缺失（FullRefresh 不覆盖已有数据）（推荐）', value: 'missing' },
                      { title: '强制全量覆盖元数据与图片', value: 'full' },
                    ]"
                    label="元数据刷新模式"
                    variant="outlined"
                    density="comfortable"
                    hint="推荐「仅补全缺失」，不覆盖已有封面"
                    persistent-hint
                  />
                  <v-text-field
                    v-model="scheduleModel"
                    label="定时计划（小时 / 时间 / Cron）"
                    placeholder="例如：8 或 20:00 或 0 20 * * *"
                    variant="outlined"
                    density="comfortable"
                    clearable
                    hint="数字按小时（0 关闭）· 20:00 · 5 位 Cron"
                    persistent-hint
                  />
                </div>

                <div v-else class="mt-4">
                  <v-text-field
                    v-model="scheduleModel"
                    label="定时计划（小时 / 时间 / Cron）"
                    placeholder="例如：8 或 20:00 或 0 20 * * *"
                    variant="outlined"
                    density="comfortable"
                    clearable
                    hint="数字按小时（0 关闭）· 20:00 · 5 位 Cron"
                    persistent-hint
                  />
                </div>
              </div>
            </template>

            <!-- Tab 2: 智能补缺与入库事件 -->
            <template v-else-if="activeTab === 'smart_tab'">
              <div class="ms-section-head">
                <div>
                  <div class="ms-section-title">智能补缺与入库事件增量</div>
                  <div class="ms-section-desc">先逐条预检缺失再做父子去重，避免完整剧集误跳过缺失单集；入库事件精准匹配新入库条目。</div>
                </div>
              </div>

              <div class="ms-card mb-3">
                <div class="ms-grid-2">
                  <div class="ms-setting-row">
                    <div>
                      <strong>智能缺失预检</strong>
                      <span>仅对缺少所选字段的条目发起刷新请求，已完整的直接跳过</span>
                    </div>
                    <v-switch v-model="draft.smart_missing_check" color="primary" :disabled="!isMissingMode" hide-details />
                  </div>
                  <div class="ms-setting-row">
                    <div>
                      <strong>入库事件实时增量刷新</strong>
                      <span>监听 TransferComplete 事件，延迟精准补全刚入库的条目</span>
                    </div>
                    <v-switch v-model="draft.event_refresh_enabled" color="primary" hide-details />
                  </div>
                </div>

                <div class="ms-setting-row mt-3">
                  <div>
                    <strong>单集占位标题自动更新</strong>
                    <span>检测到「第 5 集 / 第五集 / Episode 5 / EP05」等占位标题时，仅刷新标题与简介（不覆盖已有封面）</span>
                  </div>
                  <v-switch v-model="draft.refresh_placeholder_title" color="primary" :disabled="!isMissingMode" hide-details />
                </div>
              </div>

              <div class="ms-card">
                <div class="ms-grid-2">
                  <v-select
                    v-model="checkFieldsModel"
                    :items="checkFieldOptions"
                    item-title="title"
                    item-value="value"
                    label="缺失预检维度"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="comfortable"
                    :disabled="!isMissingMode || !draft.smart_missing_check"
                    hint="默认检查封面图、简介与外部ID"
                    persistent-hint
                  />
                  <v-select
                    v-model="itemTypesModel"
                    :items="itemTypeOptions"
                    item-title="title"
                    item-value="value"
                    label="条目类型筛选"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="comfortable"
                    hint="留空或默认全选 Movie / Series / Episode"
                    persistent-hint
                  />
                  <v-text-field
                    v-model.number="draft.cooldown_days"
                    label="刷新冷却防重（天）"
                    type="number"
                    min="0"
                    max="365"
                    variant="outlined"
                    density="comfortable"
                    hint="刷过仍缺失的条目在冷却期内不再重复请求，0 为关闭"
                    persistent-hint
                  />
                  <v-text-field
                    v-model.number="draft.event_refresh_delay"
                    label="入库事件延迟（秒）"
                    type="number"
                    min="0"
                    max="300"
                    variant="outlined"
                    density="comfortable"
                    :disabled="!draft.event_refresh_enabled"
                    hint="等待 Emby/Jellyfin 扫入文件后再精准匹配刷新"
                    persistent-hint
                  />
                  <v-text-field
                    v-model.number="draft.max_items_per_lib"
                    label="单库每轮最大拉取条数"
                    type="number"
                    min="1"
                    max="5000"
                    variant="outlined"
                    density="comfortable"
                    hint="自动分页拉取，单库达到此上限即停止（默认 500）"
                    persistent-hint
                  />
                  <v-text-field
                    v-model.number="draft.request_interval_ms"
                    label="请求间隔节流（毫秒）"
                    type="number"
                    min="0"
                    max="10000"
                    variant="outlined"
                    density="comfortable"
                    hint="连续刷新条目间的等待时间，降低服务器压力（默认 200）"
                    persistent-hint
                  />
                </div>
              </div>
            </template>

            <!-- Tab 3: 媒体库筛选 -->
            <template v-else-if="activeTab === 'scope_tab'">
              <div class="ms-section-head">
                <div>
                  <div class="ms-section-title">目标服务器与媒体库筛选</div>
                  <div class="ms-section-desc">指定作用的媒体服务器、包含白名单与排除黑名单；黑名单优先级高于白名单。</div>
                </div>
              </div>

              <div class="ms-card ms-stack">
                <v-select
                  v-model="draft.mediaservers"
                  :items="serverOptions"
                  item-title="title"
                  item-value="value"
                  label="目标媒体服务器"
                  placeholder="未选择时作用于全部"
                  multiple
                  chips
                  closable-chips
                  clearable
                  variant="outlined"
                  density="comfortable"
                  hint="留空作用于全部已配置服务器"
                  persistent-hint
                />
                <v-combobox
                  v-model="metaRefreshLibrariesModel"
                  :items="libraryOptions"
                  label="包含媒体库（白名单，可选）"
                  placeholder="留空则作用于全部媒体库"
                  multiple
                  chips
                  closable-chips
                  clearable
                  variant="outlined"
                  density="comfortable"
                  hint="下拉勾选或手输回车；留空不限制"
                  persistent-hint
                />
                <v-combobox
                  v-model="excludeLibrariesModel"
                  :items="libraryOptions"
                  label="排除媒体库（黑名单，可选）"
                  placeholder="选择或输入需要跳过的媒体库名称"
                  multiple
                  chips
                  closable-chips
                  clearable
                  variant="outlined"
                  density="comfortable"
                  hint="黑名单优先级高于白名单，匹配的媒体库将被跳过"
                  persistent-hint
                />
              </div>
            </template>

            <!-- Tab 4: 代理与通知 -->
            <template v-else-if="activeTab === 'notify_tab'">
              <div class="ms-section-head">
                <div>
                  <div class="ms-section-title">代理与通知设置</div>
                  <div class="ms-section-desc">配置刷新完成通知、TG 机器人推送与网络代理策略。</div>
                </div>
              </div>

              <div class="ms-card mb-3">
                <div class="ms-grid-2">
                  <div class="ms-setting-row">
                    <div>
                      <strong>刷新完成发送通知</strong>
                      <span>填写下方 TG 机器人后优先走 TG，留空默认用 MP 通知</span>
                    </div>
                    <v-switch v-model="draft.meta_refresh_notify" color="primary" hide-details />
                  </div>
                  <div class="ms-setting-row">
                    <div>
                      <strong>空跑也发送通知</strong>
                      <span>没有需要补全的条目时也发送一条巡检完成通知</span>
                    </div>
                    <v-switch v-model="draft.notify_on_empty" color="primary" :disabled="!draft.meta_refresh_notify" hide-details />
                  </div>
                </div>
              </div>

              <div class="ms-card">
                <div class="ms-grid-2">
                  <v-text-field
                    v-model="draft.proxy"
                    label="自定义代理（可选）"
                    placeholder="http://10.0.0.100:7890"
                    variant="outlined"
                    density="comfortable"
                    clearable
                    hint="用于 TG 机器人通知；开启右侧「使用系统代理」时忽略此项"
                    persistent-hint
                  />
                  <div class="ms-setting-row">
                    <div>
                      <strong>使用系统代理</strong>
                      <span>使用 MoviePilot 系统设置中的代理服务器</span>
                    </div>
                    <v-switch v-model="draft.use_system_proxy" color="primary" hide-details />
                  </div>
                  <v-text-field
                    v-model="draft.tg_bot_token"
                    label="TG 机器人 Token（可选）"
                    placeholder="123456:ABC-DEF..."
                    :type="showTgToken ? 'text' : 'password'"
                    :append-inner-icon="showTgToken ? 'mdi-eye-off-outline' : 'mdi-eye-outline'"
                    variant="outlined"
                    density="comfortable"
                    clearable
                    hint="同时填写 Token 与 Chat ID 时优先使用 TG 机器人发送；留空默认用 MP 通知"
                    persistent-hint
                    @click:append-inner="showTgToken = !showTgToken"
                  />
                  <v-text-field
                    v-model="draft.tg_chat_id"
                    label="TG Chat ID（可选）"
                    placeholder="例如：123456789 或 -100..."
                    variant="outlined"
                    density="comfortable"
                    clearable
                    hint="接收通知的个人或群组 Chat ID"
                    persistent-hint
                  />
                </div>

                <v-alert type="info" variant="tonal" density="compact" class="mt-4">
                  「仅补全缺失」使用 <code>FullRefresh + ReplaceAll=false</code>，真正联网补缺且不覆盖已有 NFO/封面；大库建议配合「轻量游标巡检」与「入库事件实时增量刷新」，既省请求又不会漏刷。
                </v-alert>
              </div>
            </template>
          </div>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="ms-footer-bar">
        <div class="d-flex align-center ga-3">
          <v-btn
            color="info"
            variant="tonal"
            prepend-icon="mdi-database-eye-outline"
            @click="emit('switch')"
          >
            查看数据
          </v-btn>
          <span v-if="saved" class="ms-save-notice">✓ 已保存配置</span>
        </div>

        <div class="d-flex align-center ga-3">
          <v-btn variant="text" @click="emit('close')">关闭</v-btn>
          <v-btn
            color="primary"
            variant="elevated"
            prepend-icon="mdi-content-save-outline"
            @click="saveConfig"
          >
            {{ saved ? '已保存' : '保存' }}
          </v-btn>
        </div>
      </div>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaServerManager' },
  sourcePluginId: { type: String, default: '' },
  nativeSubscribe: { type: Function, default: null },
})
const emit = defineEmits(['save', 'close', 'switch'])

const themeOverride = ref(null)
const hostTheme = ref('dark')
const theme = computed(() => themeOverride.value ?? hostTheme.value)
let themeObserver = null

function detectTheme() {
  if (typeof document === 'undefined') return 'dark'
  const root = document.documentElement
  const shellTheme = root.dataset?.mpShellTheme
  if (shellTheme === 'light' || shellTheme === 'dark') return shellTheme
  if (document.body?.classList?.contains('v-theme--light') || root.classList?.contains('v-theme--light')) return 'light'
  if (document.body?.classList?.contains('v-theme--dark') || root.classList?.contains('v-theme--dark')) return 'dark'
  return window?.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

const navTabs = [
  { value: 'base_tab', title: '基础与调度', icon: 'mdi-tune-variant' },
  { value: 'smart_tab', title: '智能补缺', icon: 'mdi-auto-fix' },
  { value: 'scope_tab', title: '媒体库筛选', icon: 'mdi-server-network' },
  { value: 'notify_tab', title: '代理与通知', icon: 'mdi-bell-outline' },
]

const activeTab = ref('base_tab')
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
  el.style.maxWidth = 'min(1200px, 95vw)'
  el.style.width = 'min(1200px, 95vw)'
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth
  dialogContentEl.style.width = prevWidth
  dialogContentEl = null
}

const clone = value => JSON.parse(JSON.stringify(value || {}))
const draft = ref(clone(props.initialConfig))
const saved = ref(false)
const showTgToken = ref(false)
const actionBusy = ref('')
const actionMsg = ref('')
const actionType = ref('info')

const stats = ref(clone(props.initialConfig?._stats || {}))
const cooldownCount = ref(Number(props.initialConfig?._cooldown_count || 0))
const cursorCount = ref(Number(props.initialConfig?._cursor_count || 0))

watch(() => props.initialConfig, value => {
  draft.value = clone(value)
  stats.value = clone(value?._stats || {})
  cooldownCount.value = Number(value?._cooldown_count || 0)
  cursorCount.value = Number(value?._cursor_count || 0)
}, { deep: true })

const serverOptions = computed(() => draft.value._server_options || [])
const libraryOptions = computed(() => draft.value._library_options || [])
const scopeValue = computed(() => draft.value.meta_refresh_scope || 'recent')
const isRecentScope = computed(() => scopeValue.value === 'recent')
const isMissingMode = computed(() => (draft.value.meta_refresh_mode || 'missing') === 'missing')

const itemTypeOptions = [
  { title: '电影 (Movie)', value: 'Movie' },
  { title: '剧集 (Series)', value: 'Series' },
  { title: '单集 (Episode)', value: 'Episode' },
]
const checkFieldOptions = [
  { title: '封面图', value: 'primary' },
  { title: '背景图', value: 'backdrop' },
  { title: '简介', value: 'overview' },
  { title: '外部ID', value: 'provider_ids' },
]

function normalizeList(val) {
  if (Array.isArray(val)) return val.map(v => String(v || '').trim()).filter(Boolean)
  return String(val || '').replace(/，/g, ',').split(',').map(v => v.trim()).filter(Boolean)
}

const scheduleModel = computed({
  get: () => {
    const cron = String(draft.value.meta_refresh_cron || '').trim()
    if (cron) return cron
    const hours = draft.value.meta_refresh_interval
    return hours === undefined || hours === null || hours === '' ? '24' : String(hours)
  },
  set: next => {
    const text = String(next ?? '').trim()
    if (!text) {
      draft.value.meta_refresh_cron = ''
      draft.value.meta_refresh_interval = 0
    } else if (/^\d+$/.test(text)) {
      draft.value.meta_refresh_cron = ''
      draft.value.meta_refresh_interval = parseInt(text, 10)
    } else {
      draft.value.meta_refresh_cron = text
    }
  },
})

const metaRefreshLibrariesModel = computed({
  get: () => normalizeList(draft.value.meta_refresh_libraries),
  set: next => { draft.value.meta_refresh_libraries = normalizeList(next) },
})
const excludeLibrariesModel = computed({
  get: () => normalizeList(draft.value.exclude_libraries),
  set: next => { draft.value.exclude_libraries = normalizeList(next) },
})
const itemTypesModel = computed({
  get: () => {
    const list = normalizeList(draft.value.item_types)
    return list.length ? list : ['Movie', 'Series', 'Episode']
  },
  set: next => {
    const list = normalizeList(next)
    draft.value.item_types = list.length ? list : ['Movie', 'Series', 'Episode']
  },
})
const checkFieldsModel = computed({
  get: () => {
    const list = normalizeList(draft.value.missing_check_fields)
    return list.length ? list : ['primary', 'overview', 'provider_ids']
  },
  set: next => {
    const list = normalizeList(next)
    draft.value.missing_check_fields = list.length ? list : ['primary', 'overview', 'provider_ids']
  },
})

async function refreshStatus() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`)
    if (res && res.success) {
      stats.value = res.stats || {}
      cooldownCount.value = Number(res.cooldown_count || 0)
      cursorCount.value = Number(res.cursor_count || 0)
    }
  } catch {
    // 静默忽略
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
      await refreshStatus()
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

function cleanPayload() {
  const payload = clone(draft.value)
  Object.keys(payload).filter(key => key.startsWith('_')).forEach(key => delete payload[key])
  return payload
}

function saveConfig() {
  emit('save', cleanPayload())
  saved.value = true
  window.setTimeout(() => { saved.value = false }, 1800)
}

onMounted(() => {
  hostTheme.value = detectTheme()
  if (typeof MutationObserver !== 'undefined' && typeof document !== 'undefined') {
    themeObserver = new MutationObserver(() => { hostTheme.value = detectTheme() })
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-mp-shell-theme'] })
    if (document.body) themeObserver.observe(document.body, { attributes: true, attributeFilter: ['class'] })
  }
  expandHostDialog()
})

onBeforeUnmount(() => {
  themeObserver?.disconnect()
  restoreHostDialog()
})
</script>

<style scoped>
.ms-config-shell {
  --ms-bg: #f8fafc;
  --ms-surface: #ffffff;
  --ms-surface-2: #f1f5f9;
  --ms-border: #e2e8f0;
  --ms-border-strong: #cbd5e1;
  --ms-text: #0f172a;
  --ms-muted: #475569;
  --ms-primary: #0284c7;
  --ms-accent: #16a34a;
  --ms-accent-soft: rgba(22, 163, 74, 0.1);
  --ms-font-sans: 'IBM Plex Sans', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, -apple-system, sans-serif;
  --ms-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;

  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px;
  box-sizing: border-box;
  border-radius: 14px;
  font-family: var(--ms-font-sans);
  color: var(--ms-text);
  background: var(--ms-bg);
  border: 1px solid var(--ms-border);
}

.ms-config-shell[data-theme='dark'] {
  --ms-bg: #0f172a;
  --ms-surface: #1b2336;
  --ms-surface-2: #243047;
  --ms-border: #2e3b55;
  --ms-border-strong: #475569;
  --ms-text: #f8fafc;
  --ms-muted: #94a3b8;
  --ms-primary: #38bdf8;
  --ms-accent: #22c55e;
  --ms-accent-soft: rgba(34, 197, 94, 0.12);
}

.ms-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.ms-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-bottom: 12px;
  border-radius: 10px;
  border: 1px solid var(--ms-border);
  background: var(--ms-surface);
}

.ms-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ms-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: var(--ms-surface-2);
  border: 1px solid var(--ms-border-strong);
  color: var(--ms-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.ms-eyebrow {
  font-family: var(--ms-font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--ms-muted);
  line-height: 1.2;
}

.ms-header-title {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ms-text);
  line-height: 1.35;
}

.ms-icon-btn {
  color: var(--ms-muted);
  cursor: pointer;
  transition: color 150ms ease;
}
.ms-icon-btn:hover { color: var(--ms-text); }
.ms-icon-btn:focus-visible { outline: 2px solid var(--ms-primary); outline-offset: 2px; }

.ms-split-layout {
  display: flex;
  gap: 12px;
  height: clamp(460px, 66vh, 720px);
  min-height: 0;
  align-items: stretch;
}

.ms-side-nav {
  width: 180px;
  flex-shrink: 0;
  height: 100%;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px;
  border-radius: 10px;
  border: 1px solid var(--ms-border);
  background: var(--ms-surface);
}

.ms-nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 12px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--ms-muted);
  font-size: 13.5px;
  font-weight: 500;
  text-align: left;
  cursor: pointer;
  transition: background-color 150ms ease, color 150ms ease, border-color 150ms ease;
}

.ms-nav-item:hover {
  color: var(--ms-text);
  background: var(--ms-surface-2);
}

.ms-nav-item:focus-visible {
  outline: 2px solid var(--ms-primary);
  outline-offset: -2px;
}

.ms-nav-item.is-active {
  color: var(--ms-text);
  background: var(--ms-surface-2);
  border-color: var(--ms-border-strong);
  font-weight: 600;
}

.ms-nav-item.is-active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 7px;
  bottom: 7px;
  width: 3px;
  border-radius: 2px;
  background: var(--ms-accent);
}

.ms-nav-icon {
  flex-shrink: 0;
  color: inherit;
}

.ms-nav-item.is-active .ms-nav-icon {
  color: var(--ms-accent);
}

.ms-nav-text {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ms-main-pane {
  flex: 1;
  min-width: 0;
  height: 100%;
  overflow-y: auto;
  padding: 16px 18px;
  border-radius: 10px;
  border: 1px solid var(--ms-border);
  background: var(--ms-surface);
  scrollbar-width: thin;
  scrollbar-color: var(--ms-border-strong) transparent;
}

.ms-main-scroll {
  min-width: 0;
}

.ms-section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

.ms-section-title {
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ms-text);
}

.ms-section-desc {
  margin-top: 3px;
  font-size: 12.5px;
  color: var(--ms-muted);
}

.ms-stats-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.ms-stat-pill {
  padding: 11px 14px;
  border-radius: 8px;
  border: 1px solid var(--ms-border);
  background: var(--ms-bg);
  transition: border-color 180ms ease;
}

.ms-stat-pill:hover {
  border-color: var(--ms-border-strong);
}

.ms-stat-pill span {
  display: block;
  font-size: 11.5px;
  color: var(--ms-muted);
}

.ms-stat-pill strong {
  display: block;
  margin-top: 4px;
  font-family: var(--ms-font-mono);
  font-variant-numeric: tabular-nums;
  font-size: 19px;
  font-weight: 700;
  color: var(--ms-text);
}

.ms-card {
  padding: 16px;
  border-radius: 8px;
  border: 1px solid var(--ms-border);
  background: var(--ms-bg);
}

.ms-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.ms-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  align-items: start;
}

.ms-setting-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 14px;
  border-radius: 8px;
  border: 1px solid var(--ms-border);
  background: var(--ms-surface);
  transition: border-color 180ms ease;
}

.ms-setting-row:hover {
  border-color: var(--ms-border-strong);
}

.ms-setting-row--featured {
  border-color: var(--ms-accent);
  background: var(--ms-accent-soft);
}

.ms-setting-row strong {
  display: block;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ms-text);
}

.ms-setting-row span {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  color: var(--ms-muted);
}

.ms-main-pane :deep(.v-field) {
  border-radius: 8px;
}

.ms-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-top: 12px;
  border-radius: 10px;
  border: 1px solid var(--ms-border);
  background: var(--ms-surface);
}

.ms-footer-bar :deep(.v-btn),
.ms-section-head :deep(.v-btn) {
  cursor: pointer;
}

.ms-save-notice {
  font-family: var(--ms-font-mono);
  font-size: 12px;
  font-weight: 500;
  color: var(--ms-accent);
}

@media (max-width: 760px) {
  .ms-config-shell { padding: 10px; }
  .ms-split-layout { flex-direction: column; height: auto; gap: 10px; }
  .ms-side-nav { width: 100%; height: auto; flex-direction: row; overflow-x: auto; padding: 6px; }
  .ms-nav-item { width: auto; flex-shrink: 0; padding: 7px 10px; font-size: 13px; }
  .ms-nav-item.is-active::before { left: 8px; right: 8px; top: auto; bottom: 0; width: auto; height: 2px; }
  .ms-main-pane { height: auto; max-height: 60vh; padding: 12px; }
  .ms-grid-2,
  .ms-stats-strip { grid-template-columns: 1fr; }
}

@media (prefers-reduced-motion: reduce) {
  .ms-nav-item,
  .ms-icon-btn,
  .ms-stat-pill,
  .ms-setting-row {
    transition: none !important;
  }
}
</style>
