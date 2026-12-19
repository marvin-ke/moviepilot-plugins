<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaServerManager' },
  sourcePluginId: { type: String, default: '' },
  nativeSubscribe: { type: Function, default: null },
})
const emit = defineEmits(['save', 'close', 'switch'])

const clone = value => JSON.parse(JSON.stringify(value || {}))
const draft = ref(clone(props.initialConfig))
const saved = ref(false)
const showTgToken = ref(false)
const showHistory = ref(false)
const actionBusy = ref('')
const actionMsg = ref('')
const actionType = ref('info')

const stats = ref(clone(props.initialConfig?._stats || {}))
const history = ref(clone(props.initialConfig?._history || []))
const cooldownCount = ref(Number(props.initialConfig?._cooldown_count || 0))
const cursorCount = ref(Number(props.initialConfig?._cursor_count || 0))

watch(() => props.initialConfig, value => {
  draft.value = clone(value)
  stats.value = clone(value?._stats || {})
  history.value = clone(value?._history || [])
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

function statusColor(status) {
  if (status === 'success') return 'success'
  if (status === 'partial') return 'warning'
  if (status === 'failed') return 'error'
  return 'default'
}

function statusLabel(status) {
  if (status === 'success') return '成功'
  if (status === 'partial') return '部分失败'
  if (status === 'failed') return '失败'
  return '跳过'
}

async function refreshStatus() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`)
    if (res && res.success) {
      stats.value = res.stats || {}
      history.value = res.history || []
      cooldownCount.value = Number(res.cooldown_count || 0)
      cursorCount.value = Number(res.cursor_count || 0)
    }
  } catch {
    // 静默忽略，避免影响配置编辑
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
</script>

<template>
  <div class="meta-config">
    <VAlert v-if="!draft.enabled" class="mb-4" type="warning" variant="tonal" icon="mdi-database-off-outline">
      插件当前未启用。你仍可编辑配置，启用后才会执行元数据刷新与入库事件监听。
    </VAlert>

    <section class="module-panel" aria-label="运行概况与快捷操作">
      <div class="editor-heading editor-heading--row">
        <div>
          <h2>元数据刷新</h2>
          <p>支持补缺直刷（FullRefresh 不覆盖已有数据）、大库游标巡检、冷却防重与入库事件实时增量。</p>
        </div>
        <div class="quick-actions">
          <VBtn
            size="small"
            color="info"
            variant="tonal"
            prepend-icon="mdi-chart-box-outline"
            @click="emit('switch')"
          >
            查看数据
          </VBtn>
          <VBtn
            size="small"
            color="primary"
            variant="tonal"
            prepend-icon="mdi-play-circle-outline"
            :loading="actionBusy === 'run_now'"
            @click="runAction('run_now', '立即执行')"
          >
            立即执行
          </VBtn>
          <VBtn
            size="small"
            variant="outlined"
            prepend-icon="mdi-broom"
            :loading="actionBusy === 'clear_cooldown'"
            @click="runAction('clear_cooldown', '清空冷却与游标')"
          >
            清空冷却/游标
          </VBtn>
          <VBtn
            size="small"
            variant="text"
            prepend-icon="mdi-delete-outline"
            :loading="actionBusy === 'clear_history'"
            @click="runAction('clear_history', '清空历史')"
          >
            清空历史
          </VBtn>
        </div>
      </div>

      <VAlert v-if="actionMsg" class="mt-3" :type="actionType" variant="tonal" density="compact" closable @click:close="actionMsg = ''">
        {{ actionMsg }}
      </VAlert>

      <div class="stats-strip mt-4">
        <div class="stat-card">
          <span>累计运行</span>
          <strong>{{ stats.total_runs || 0 }}</strong>
        </div>
        <div class="stat-card">
          <span>累计刷新</span>
          <strong>{{ stats.total_refreshed || 0 }}</strong>
        </div>
        <div class="stat-card">
          <span>跳过完整/冷却</span>
          <strong>{{ stats.total_skipped || 0 }}</strong>
        </div>
        <div class="stat-card">
          <span>冷却缓存 / 游标</span>
          <strong>{{ cooldownCount }} / {{ cursorCount }}</strong>
        </div>
      </div>

      <div v-if="history.length" class="history-wrap mt-3">
        <div class="history-toggle" @click="showHistory = !showHistory">
          <span>最近运行记录（{{ history.length }} 条，上次：{{ stats.last_run_at || '-' }}）</span>
          <VIcon :icon="showHistory ? 'mdi-chevron-up' : 'mdi-chevron-down'" size="18" />
        </div>
        <div v-if="showHistory" class="history-list">
          <div v-for="(item, idx) in history" :key="idx" class="history-item">
            <div class="history-item__meta">
              <VChip size="x-small" :color="statusColor(item.status)" variant="tonal">{{ statusLabel(item.status) }}</VChip>
              <span class="history-time">{{ item.time }}</span>
              <span class="history-tag">{{ item.trigger }} · {{ item.mode }}</span>
            </div>
            <div class="history-item__summary">{{ item.summary }}（{{ item.duration_s ?? '-' }}s）</div>
          </div>
        </div>
      </div>
    </section>

    <section class="module-panel mt-4" aria-label="基础与调度">
      <div class="settings-stack">
        <div class="setting-row setting-row--featured">
          <div>
            <strong>启用插件</strong>
            <span>开启媒体库元数据定时、入库事件与手动刷新总开关</span>
          </div>
          <VSwitch v-model="draft.enabled" color="primary" hide-details />
        </div>

        <div class="settings-grid">
          <div class="setting-row">
            <div>
              <strong>启用定时元数据刷新</strong>
              <span>按下方指定时间或间隔自动触发元数据补缺/刷新</span>
            </div>
            <VSwitch v-model="draft.meta_refresh_enabled" color="primary" hide-details />
          </div>
          <div class="setting-row">
            <div>
              <strong>保存后立即执行一次</strong>
              <span>点击底部「保存设置」后立即在后台执行一次</span>
            </div>
            <VSwitch v-model="draft.meta_refresh_run_once" color="primary" hide-details />
          </div>
        </div>

        <div class="settings-grid">
          <VSelect
            v-model="draft.meta_refresh_scope"
            :items="[
              { title: '仅最新入库（按天数，不扫全库）（推荐）', value: 'recent' },
              { title: '轻量游标巡检（大库分批补缺，不扫全库）', value: 'missing_scan' },
              { title: '全部媒体库（触发所选库全量扫描）', value: 'library' },
            ]"
            label="刷新范围"
            variant="outlined"
            hint="推荐「仅最新入库」或「轻量游标巡检」"
            persistent-hint
          />
          <VTextField
            v-if="isRecentScope"
            v-model.number="draft.meta_refresh_days"
            label="最新入库天数"
            type="number"
            min="1"
            variant="outlined"
            hint="仅刷新最近 N 天内入库条目，不扫描旧库"
            persistent-hint
          />
          <VSelect
            v-else
            v-model="draft.meta_refresh_mode"
            :items="[
              { title: '仅补全缺失（FullRefresh 不覆盖已有数据）（推荐）', value: 'missing' },
              { title: '强制全量覆盖元数据与图片', value: 'full' },
            ]"
            label="元数据刷新模式"
            variant="outlined"
            hint="推荐「仅补全缺失」，不覆盖已有封面"
            persistent-hint
          />
        </div>

        <div v-if="isRecentScope" class="settings-grid">
          <VSelect
            v-model="draft.meta_refresh_mode"
            :items="[
              { title: '仅补全缺失（FullRefresh 不覆盖已有数据）（推荐）', value: 'missing' },
              { title: '强制全量覆盖元数据与图片', value: 'full' },
            ]"
            label="元数据刷新模式"
            variant="outlined"
            hint="推荐「仅补全缺失」，不覆盖已有封面"
            persistent-hint
          />
          <VTextField
            v-model="scheduleModel"
            label="定时计划（小时 / 时间 / Cron）"
            placeholder="例如：8 或 20:00 或 0 20 * * *"
            variant="outlined"
            clearable
            hint="数字按小时（0 关闭）· 20:00 · 5 位 Cron"
            persistent-hint
          />
        </div>

        <VTextField
          v-else
          v-model="scheduleModel"
          label="定时计划（小时 / 时间 / Cron）"
          placeholder="例如：8 或 20:00 或 0 20 * * *"
          variant="outlined"
          clearable
          hint="数字按小时（0 关闭）· 20:00 · 5 位 Cron"
          persistent-hint
        />
      </div>
    </section>

    <section class="module-panel mt-4" aria-label="智能补缺与入库事件">
      <div class="editor-heading">
        <h3>智能补缺与入库事件增量</h3>
        <p>先逐条预检缺失再做父子去重，避免完整剧集误跳过缺失单集；入库事件精准匹配新入库条目。</p>
      </div>

      <div class="settings-stack mt-4">
        <div class="settings-grid">
          <div class="setting-row">
            <div>
              <strong>智能缺失预检</strong>
              <span>仅对缺少所选字段的条目发起刷新请求，已完整的直接跳过</span>
            </div>
            <VSwitch v-model="draft.smart_missing_check" color="primary" :disabled="!isMissingMode" hide-details />
          </div>
          <div class="setting-row">
            <div>
              <strong>入库事件实时增量刷新</strong>
              <span>监听 TransferComplete 事件，延迟精准补全刚入库的条目</span>
            </div>
            <VSwitch v-model="draft.event_refresh_enabled" color="primary" hide-details />
          </div>
        </div>

        <div class="setting-row">
          <div>
            <strong>单集占位标题自动更新</strong>
            <span>检测到「第 5 集 / 第五集 / Episode 5 / EP05」等占位标题时，仅刷新标题与简介（不覆盖已有封面）</span>
          </div>
          <VSwitch v-model="draft.refresh_placeholder_title" color="primary" :disabled="!isMissingMode" hide-details />
        </div>

        <div class="settings-grid">
          <VSelect
            v-model="checkFieldsModel"
            :items="checkFieldOptions"
            item-title="title"
            item-value="value"
            label="缺失预检维度"
            multiple
            chips
            closable-chips
            variant="outlined"
            :disabled="!isMissingMode || !draft.smart_missing_check"
            hint="默认检查封面图、简介与外部ID"
            persistent-hint
          />
          <VSelect
            v-model="itemTypesModel"
            :items="itemTypeOptions"
            item-title="title"
            item-value="value"
            label="条目类型筛选"
            multiple
            chips
            closable-chips
            variant="outlined"
            hint="留空或默认全选 Movie / Series / Episode"
            persistent-hint
          />
        </div>

        <div class="settings-grid">
          <VTextField
            v-model.number="draft.cooldown_days"
            label="刷新冷却防重（天）"
            type="number"
            min="0"
            max="365"
            variant="outlined"
            hint="刷过仍缺失的条目在冷却期内不再重复请求，0 为关闭"
            persistent-hint
          />
          <VTextField
            v-model.number="draft.event_refresh_delay"
            label="入库事件延迟（秒）"
            type="number"
            min="0"
            max="300"
            variant="outlined"
            :disabled="!draft.event_refresh_enabled"
            hint="等待 Emby/Jellyfin 扫入文件后再精准匹配刷新"
            persistent-hint
          />
          <VTextField
            v-model.number="draft.max_items_per_lib"
            label="单库每轮最大拉取条数"
            type="number"
            min="1"
            max="5000"
            variant="outlined"
            hint="自动分页拉取，单库达到此上限即停止（默认 500）"
            persistent-hint
          />
          <VTextField
            v-model.number="draft.request_interval_ms"
            label="请求间隔节流（毫秒）"
            type="number"
            min="0"
            max="10000"
            variant="outlined"
            hint="连续刷新条目间的等待时间，降低服务器压力（默认 200）"
            persistent-hint
          />
        </div>
      </div>
    </section>

    <section class="module-panel mt-4" aria-label="范围筛选与通知">
      <div class="settings-stack">
        <VSelect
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
          hint="留空作用于全部已配置服务器"
          persistent-hint
        />
        <VCombobox
          v-model="metaRefreshLibrariesModel"
          :items="libraryOptions"
          label="包含媒体库（白名单，可选）"
          placeholder="留空则作用于全部媒体库"
          multiple
          chips
          closable-chips
          clearable
          variant="outlined"
          hint="下拉勾选或手输回车；留空不限制"
          persistent-hint
        />

        <VCombobox
          v-model="excludeLibrariesModel"
          :items="libraryOptions"
          label="排除媒体库（黑名单，可选）"
          placeholder="选择或输入需要跳过的媒体库名称"
          multiple
          chips
          closable-chips
          clearable
          variant="outlined"
          hint="黑名单优先级高于白名单，匹配的媒体库将被跳过"
          persistent-hint
        />

        <div class="settings-grid">
          <div class="setting-row">
            <div>
              <strong>刷新完成发送通知</strong>
              <span>填写下方 TG 机器人后优先走 TG，留空默认用 MP 通知</span>
            </div>
            <VSwitch v-model="draft.meta_refresh_notify" color="primary" hide-details />
          </div>
          <div class="setting-row">
            <div>
              <strong>空跑也发送通知</strong>
              <span>没有需要补全的条目时也发送一条巡检完成通知</span>
            </div>
            <VSwitch v-model="draft.notify_on_empty" color="primary" :disabled="!draft.meta_refresh_notify" hide-details />
          </div>
        </div>

        <div class="settings-grid">
          <VTextField
            v-model="draft.proxy"
            label="自定义代理（可选）"
            placeholder="http://10.0.0.100:7890"
            variant="outlined"
            clearable
            hint="用于 TG 机器人通知；开启右侧「使用系统代理」时忽略此项"
            persistent-hint
          />
          <div class="setting-row">
            <div>
              <strong>使用系统代理</strong>
              <span>使用 MoviePilot 系统设置中的代理服务器</span>
            </div>
            <VSwitch v-model="draft.use_system_proxy" color="primary" hide-details />
          </div>
          <VTextField
            v-model="draft.tg_bot_token"
            label="TG 机器人 Token（可选）"
            placeholder="123456:ABC-DEF..."
            :type="showTgToken ? 'text' : 'password'"
            :append-inner-icon="showTgToken ? 'mdi-eye-off-outline' : 'mdi-eye-outline'"
            variant="outlined"
            clearable
            hint="同时填写 Token 与 Chat ID 时优先使用 TG 机器人发送；留空默认用 MP 通知"
            persistent-hint
            @click:append-inner="showTgToken = !showTgToken"
          />
          <VTextField
            v-model="draft.tg_chat_id"
            label="TG Chat ID（可选）"
            placeholder="例如：123456789 或 -100..."
            variant="outlined"
            clearable
            hint="接收通知的个人或群组 Chat ID"
            persistent-hint
          />
        </div>

        <div class="info-panel" role="note">
          <VIcon class="info-panel__icon" icon="mdi-information-outline" size="20" />
          <div class="info-panel__content">
            「仅补全缺失」使用 <code>FullRefresh + ReplaceAll=false</code>，真正联网补缺且不覆盖已有 NFO/封面；
            大库建议配合「轻量游标巡检」与「入库事件实时增量刷新」，既省请求又不会漏刷。
          </div>
        </div>
      </div>
    </section>

    <footer class="page-actions">
      <VBtn variant="text" @click="$emit('close')">取消</VBtn>
      <VBtn color="primary" variant="flat" prepend-icon="mdi-content-save-outline" @click="saveConfig">
        {{ saved ? '已保存' : '保存设置' }}
      </VBtn>
    </footer>
  </div>
</template>

<style scoped>
.meta-config { --line: rgba(var(--v-border-color), .18); padding: 4px 2px; color: rgb(var(--v-theme-on-surface)); }
.module-panel { border: 1px solid var(--line); border-radius: 16px; background: rgb(var(--v-theme-surface)); padding: 20px 22px; }
.editor-heading h2 { margin: 0; font-size: 19px; line-height: 1.3; }
.editor-heading h3 { margin: 0; font-size: 16px; line-height: 1.3; }
.editor-heading p { margin: 4px 0 0; color: rgba(var(--v-theme-on-surface), .58); font-size: 13px; }
.editor-heading--row { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.quick-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.stats-strip { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.stat-card { border: 1px solid var(--line); border-radius: 12px; padding: 10px 14px; background: rgba(var(--v-theme-on-surface), .025); }
.stat-card span { display: block; font-size: 12px; color: rgba(var(--v-theme-on-surface), .56); }
.stat-card strong { display: block; margin-top: 2px; font-size: 18px; line-height: 1.2; }
.history-wrap { border: 1px solid var(--line); border-radius: 12px; overflow: hidden; }
.history-toggle { display: flex; align-items: center; justify-content: space-between; padding: 10px 14px; font-size: 13px; cursor: pointer; background: rgba(var(--v-theme-on-surface), .02); }
.history-list { display: flex; flex-direction: column; border-top: 1px solid var(--line); max-height: 220px; overflow-y: auto; }
.history-item { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 9px 14px; font-size: 12px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.history-item:last-child { border-bottom: none; }
.history-item__meta { display: flex; align-items: center; gap: 8px; }
.history-time { color: rgba(var(--v-theme-on-surface), .62); font-variant-numeric: tabular-nums; }
.history-tag { color: rgba(var(--v-theme-on-surface), .78); }
.history-item__summary { color: rgba(var(--v-theme-on-surface), .72); }
.settings-stack { display: flex; flex-direction: column; gap: 18px; min-width: 0; }
.settings-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px 14px; align-items: start; }
.meta-config :deep(.v-input__details) { padding-top: 6px; padding-bottom: 0; min-height: 20px; line-height: 1.35; }
.meta-config :deep(.v-field) { align-items: center; }
.meta-config :deep(.v-field__input) { min-height: 52px; }
.meta-config :deep(.v-field--appended .v-chip) { margin-top: 2px; margin-bottom: 2px; }
.setting-row { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 14px 16px; border: 1px solid var(--line); border-radius: 14px; }
.setting-row--featured { border-color: rgba(var(--v-theme-primary), .32); background: rgba(var(--v-theme-primary), .055); }
.setting-row strong, .setting-row span { display: block; }
.setting-row span { margin-top: 3px; color: rgba(var(--v-theme-on-surface), .52); font-size: 12px; }
.info-panel { display: flex; align-items: flex-start; gap: 12px; min-width: 0; padding: 14px 16px; border-radius: 12px; background: rgba(var(--v-theme-info), .12); color: rgb(var(--v-theme-on-surface)); line-height: 1.55; }
.info-panel__icon { flex: none; margin-top: 2px; color: rgb(var(--v-theme-info)); }
.info-panel__content { min-width: 0; overflow-wrap: anywhere; font-size: 13px; }
.page-actions { display: flex; align-items: center; justify-content: flex-end; gap: 10px; margin-top: 18px; padding-top: 6px; }
@media (max-width: 680px) {
  .settings-grid { grid-template-columns: 1fr; }
  .stats-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
