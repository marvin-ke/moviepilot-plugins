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

watch(() => props.initialConfig, value => {
  draft.value = clone(value)
}, { deep: true })

const serverOptions = computed(() => draft.value._server_options || [])
const libraryOptions = computed(() => draft.value._library_options || [])
const isRecentScope = computed(() => (draft.value.meta_refresh_scope || 'recent') === 'recent')

const metaRefreshLibrariesModel = computed({
  get() {
    const val = draft.value.meta_refresh_libraries
    if (Array.isArray(val)) return val.map(v => String(v || '').trim()).filter(Boolean)
    return String(val || '').split(',').map(v => v.trim()).filter(Boolean)
  },
  set(next) {
    draft.value.meta_refresh_libraries = Array.isArray(next)
      ? next.map(v => String(v || '').trim()).filter(Boolean)
      : []
  },
})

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
      插件当前未启用。你仍可编辑配置，启用后才会执行元数据刷新。
    </VAlert>

    <section class="module-panel" aria-label="元数据刷新">
      <div class="editor-heading">
        <div>
          <h2>元数据刷新</h2>
          <p>支持按最新入库天数仅刷新新入库条目的缺失元数据与图片，避免每次全库扫描。</p>
        </div>
      </div>

      <div class="settings-stack mt-4">
        <div class="setting-row setting-row--featured">
          <div>
            <strong>启用插件</strong>
            <span>开启媒体库元数据定时与立即刷新总开关</span>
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
              { title: '全部媒体库（扫描所选库）', value: 'library' },
            ]"
            label="刷新范围"
            variant="outlined"
            hide-details
          />
          <VTextField
            v-if="isRecentScope"
            v-model.number="draft.meta_refresh_days"
            label="最新入库天数"
            type="number"
            min="1"
            variant="outlined"
            hint="仅刷新最近 N 天内入库的影片/剧集，不扫描旧库"
            persistent-hint
          />
          <VTextField
            v-else
            v-model.number="draft.meta_refresh_interval"
            label="定时刷新间隔（小时）"
            type="number"
            min="0"
            variant="outlined"
            hint="填 0 表示不开启定时，仅在需要时手动触发"
            persistent-hint
          />
        </div>

        <div class="settings-grid">
          <VSelect
            v-model="draft.meta_refresh_mode"
            :items="[
              { title: '仅补全缺失元数据与图片（推荐）', value: 'missing' },
              { title: '强制全量覆盖元数据与图片', value: 'full' },
            ]"
            label="元数据刷新模式"
            variant="outlined"
            hide-details
          />
          <VTextField
            v-if="isRecentScope"
            v-model.number="draft.meta_refresh_interval"
            label="定时刷新间隔（小时）"
            type="number"
            min="0"
            variant="outlined"
            hint="填 0 表示不按间隔定时（可改用下方指定时间/Cron）"
            persistent-hint
          />
        </div>

        <VTextField
          v-model="draft.meta_refresh_cron"
          label="定时执行时间 / Cron（可选）"
          placeholder="例如：03:00 或 03:00,15:00 或 0 3 * * *"
          variant="outlined"
          clearable
          hint="支持填写具体时间（如 03:00、03:00,15:00）或 5 位 Cron（如 0 3 * * *）；填写后优先按指定时间执行，留空则按上方间隔小时执行"
          persistent-hint
        />

        <div class="settings-grid">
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
            hide-details
          />
          <VCombobox
            v-model="metaRefreshLibrariesModel"
            :items="libraryOptions"
            label="指定媒体库名称（可选）"
            placeholder="留空则刷新上方所选服务器下的全部媒体库"
            multiple
            chips
            closable-chips
            clearable
            variant="outlined"
            hint="直接下拉勾选媒体库，也可手动输入后回车添加；留空刷新全部媒体库"
            persistent-hint
          />
        </div>

        <div class="setting-row">
          <div>
            <strong>刷新完成发送通知</strong>
            <span>仅在有条目被刷新时发送汇总（填写下方 TG 机器人后优先走 TG，留空默认用 MP 通知）</span>
          </div>
          <VSwitch v-model="draft.meta_refresh_notify" color="primary" hide-details />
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
            选择「仅最新入库」时，仅向 Emby / Jellyfin 查询最近 N 天入库的条目逐条补全元数据，不会遍历整个媒体库。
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
.editor-heading p { margin: 4px 0 0; color: rgba(var(--v-theme-on-surface), .58); font-size: 13px; }
.settings-stack { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.settings-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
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
}
</style>
