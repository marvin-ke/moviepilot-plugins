<template>
  <div ref="rootRef" class="ed2k-config-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="ed2k-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ed2k-header-bar">
        <div class="ed2k-header-brand">
          <div class="ed2k-brand-badge">eD2k</div>
          <div>
            <div class="ed2k-eyebrow">ED2K HELPER · CONFIG</div>
            <div class="ed2k-header-title">ed2k生成助手 - 插件配置</div>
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
      <div class="ed2k-main-pane">
        <!-- 01 基础开关 -->
        <div class="ed2k-card mb-3">
          <div class="ed2k-section-title mb-3">01 · 基础设置</div>
          <div class="ed2k-grid-2">
            <div class="ed2k-switch-box">
              <div>
                <strong>启用 ed2k 生成助手</strong>
                <span>开启本地/115目录浏览、单文件与批量 eD2k 生成</span>
              </div>
              <v-switch v-model="draft.enabled" color="primary" hide-details />
            </div>
            <div class="ed2k-switch-box">
              <div>
                <strong>跳过已记录且未变更文件</strong>
                <span>参考历史 Excel 去重，续跑仍保留已完成记录</span>
              </div>
              <v-switch v-model="draft.skip_existing" color="primary" hide-details />
            </div>
          </div>
        </div>

        <!-- 02 扫描目录列表（支持本地与 115 下拉选择） -->
        <div class="ed2k-card mb-3">
          <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
            <div>
              <div class="ed2k-section-title">02 · 扫描目录（本地 / 115 网盘）</div>
              <div class="ed2k-section-desc">选择存储位置后，可手动输入或点击右侧图标下拉浏览选择本地目录或 115 网盘目录（最多 8 个）。</div>
            </div>
            <v-btn
              size="small"
              color="primary"
              variant="tonal"
              prepend-icon="mdi-plus"
              :disabled="rootList.length >= 8"
              @click="addRootRow"
            >
              添加目录
            </v-btn>
          </div>

          <div class="ed2k-roots-list">
            <div v-for="(item, idx) in rootList" :key="idx" class="ed2k-root-item">
              <v-select
                v-model="item.storage"
                :items="storageOptions"
                item-title="title"
                item-value="value"
                label="存储位置"
                variant="outlined"
                density="compact"
                hide-details
                class="ed2k-storage-select"
              />
              <v-text-field
                v-model="item.path"
                :label="`目录路径 ${idx + 1}`"
                :placeholder="item.storage === 'local' ? '/downloads 或 /media/movies' : '/LTX999 或 /媒体库'"
                variant="outlined"
                density="compact"
                hide-details
                class="flex-grow-1"
              >
                <template #append-inner>
                  <v-btn
                    icon="mdi-folder-search-outline"
                    size="x-small"
                    variant="text"
                    color="primary"
                    title="浏览选择目录"
                    @click="openDirPicker(idx)"
                  />
                </template>
              </v-text-field>
              <v-btn
                v-if="rootList.length > 1"
                icon="mdi-delete-outline"
                size="small"
                variant="text"
                color="error"
                @click="removeRootRow(idx)"
              />
            </div>
          </div>
        </div>

        <!-- 03 扩展名、并发与通知 -->
        <div class="ed2k-card">
          <div class="ed2k-section-title mb-3">03 · 扫描参数与通知渠道</div>
          <div class="ed2k-grid-2">
            <v-text-field
              v-model="draft.extensions"
              label="生成 eD2k 的文件扩展名"
              placeholder="mp4, mkv, iso"
              prepend-inner-icon="mdi-file-cog-outline"
              variant="outlined"
              density="comfortable"
              clearable
              hint="英文逗号分隔，不区分大小写；留空恢复默认视频格式"
              persistent-hint
            />
            <v-select
              v-model="draft.parallel_tasks"
              :items="[1, 2, 3, 4, 5].map(v => ({ title: `${v} 线程`, value: v }))"
              label="并行计算任务数"
              variant="outlined"
              density="comfortable"
              hint="默认 1；CD2 挂载建议不超过 3，本地磁盘不超过 5"
              persistent-hint
            />
          </div>

          <div class="mt-4">
            <v-select
              v-model="draft.notification"
              :items="channelItems"
              label="通知渠道（可选）"
              placeholder="留空则不推送通知，仅在数据页下载 Excel"
              variant="outlined"
              density="comfortable"
              clearable
              hint="所选渠道须在 MoviePilot 中启用「插件」通知；支持附件的渠道可直接收到 Excel"
              persistent-hint
            />
          </div>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="ed2k-footer-bar">
        <v-btn color="info" variant="tonal" prepend-icon="mdi-database-eye-outline" @click="emit('switch')">
          进入生成面板
        </v-btn>
        <div class="d-flex align-center ga-3">
          <span v-if="savedNotice" class="ed2k-save-notice">✓ 已保存</span>
          <v-btn variant="text" @click="emit('close')">关闭</v-btn>
          <v-btn color="primary" variant="elevated" prepend-icon="mdi-content-save" @click="handleSave">
            保存
          </v-btn>
        </div>
      </div>

      <!-- 目录选择弹窗 -->
      <v-dialog v-model="pickerOpen" max-width="640">
        <v-card class="ed2k-picker-card">
          <div class="d-flex align-center justify-space-between px-4 py-3">
            <div class="d-flex align-center ga-2">
              <v-icon icon="mdi-folder-search-outline" color="primary" size="20" />
              <span class="font-weight-bold text-subtitle-1">
                选择目录（{{ pickerStorage === 'local' ? '本地存储' : pickerStorage }}）
              </span>
            </div>
            <v-btn icon="mdi-close" size="small" variant="text" @click="pickerOpen = false" />
          </div>
          <v-divider />

          <div class="px-4 py-3">
            <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
              <div class="ed2k-picker-path">{{ pickerPath }}</div>
              <v-btn
                v-if="pickerParent"
                size="small"
                variant="tonal"
                prepend-icon="mdi-arrow-up"
                :loading="pickerLoading"
                @click="loadPickerDirs(pickerParent)"
              >
                上一级
              </v-btn>
            </div>

            <v-alert v-if="pickerErr" type="warning" variant="tonal" density="compact" class="mb-3">
              {{ pickerErr }}
            </v-alert>

            <div v-if="pickerLoading" class="d-flex justify-center py-8">
              <v-progress-circular indeterminate color="primary" size="26" />
            </div>
            <div v-else-if="!pickerDirs.length" class="text-center text-medium-emphasis py-6 text-body-2">
              当前目录下没有子文件夹，可直接点击下方「选择当前目录」。
            </div>
            <div v-else class="ed2k-picker-list">
              <div
                v-for="d in pickerDirs"
                :key="d.path"
                class="ed2k-picker-row"
                @click="loadPickerDirs(d.path)"
              >
                <div class="d-flex align-center ga-2">
                  <v-icon icon="mdi-folder" color="warning" size="18" />
                  <span class="text-body-2">{{ d.name }}</span>
                </div>
                <v-icon icon="mdi-chevron-right" size="18" class="text-medium-emphasis" />
              </div>
            </div>
          </div>

          <v-divider />
          <div class="d-flex align-center justify-end ga-2 px-4 py-3">
            <v-btn variant="text" @click="pickerOpen = false">取消</v-btn>
            <v-btn color="primary" variant="elevated" prepend-icon="mdi-check" @click="confirmPickerDir">
              选择当前目录
            </v-btn>
          </div>
        </v-card>
      </v-dialog>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'Ed2kHelper' },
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
  el.style.maxWidth = 'min(1080px, 95vw)'
  el.style.width = 'min(1080px, 95vw)'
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
  extensions: 'mp4,mkv,avi,mov,wmv,flv,ts,m2ts,rmvb,webm,iso',
  skip_existing: true,
  parallel_tasks: 1,
  notification: '',
  ...clone(props.initialConfig),
})

const storageOptions = ref([
  { title: '本地存储 (local)', value: 'local' },
  { title: '115网盘Pro', value: '115网盘Pro' },
  { title: '115网盘Pro2', value: '115网盘Pro2' },
])

function parseEntry(raw) {
  const s = String(raw || '').trim()
  if (!s) return null
  const idx = s.indexOf('::')
  if (idx > 0) {
    return { storage: s.slice(0, idx).trim() || 'local', path: s.slice(idx + 2).trim() || '/' }
  }
  return { storage: 'local', path: s }
}

const rootList = ref([])
function syncRootsFromConfig(cfg) {
  const items = []
  const seen = new Set()
  for (let i = 1; i <= 8; i++) {
    const val = String(cfg?.[`local_root_${i}`] || cfg?.[`root_dir_${i}`] || '').trim()
    const parsed = parseEntry(val)
    if (parsed && !seen.has(`${parsed.storage}::${parsed.path}`)) {
      seen.add(`${parsed.storage}::${parsed.path}`)
      items.push(parsed)
    }
  }
  const legacy = String(cfg?.roots || cfg?.root_dirs || '').split(/\r?\n/)
  for (const line of legacy) {
    const parsed = parseEntry(line)
    if (parsed && !seen.has(`${parsed.storage}::${parsed.path}`)) {
      seen.add(`${parsed.storage}::${parsed.path}`)
      items.push(parsed)
    }
  }
  rootList.value = items.length ? items : [{ storage: 'local', path: '' }]
}
syncRootsFromConfig(props.initialConfig)

watch(() => props.initialConfig, val => {
  draft.value = { ...draft.value, ...clone(val) }
  syncRootsFromConfig(val)
}, { deep: true })

const channels = ref([])
const channelItems = computed(() => {
  const list = [...channels.value]
  if (draft.value.notification && !list.some(it => it.value === draft.value.notification)) {
    list.push({ title: `${draft.value.notification}（已停用或已删除）`, value: draft.value.notification })
  }
  return list
})

async function loadMeta() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/dashboard`)
    if (res?.success) {
      if (Array.isArray(res.channels)) channels.value = res.channels
      if (Array.isArray(res.storage_options) && res.storage_options.length) {
        storageOptions.value = res.storage_options
      }
    }
  } catch {
    // ignore
  }
}

function addRootRow() {
  if (rootList.value.length < 8) rootList.value.push({ storage: 'local', path: '' })
}

function removeRootRow(idx) {
  rootList.value.splice(idx, 1)
}

// 目录浏览选择弹窗
const pickerOpen = ref(false)
const pickerIdx = ref(0)
const pickerStorage = ref('local')
const pickerPath = ref('/')
const pickerParent = ref(null)
const pickerDirs = ref([])
const pickerLoading = ref(false)
const pickerErr = ref('')

async function loadPickerDirs(path) {
  pickerLoading.value = true
  pickerErr.value = ''
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/list_dirs`, {
      storage: pickerStorage.value,
      path: path || '/',
    })
    if (res) {
      pickerPath.value = res.path || path || '/'
      pickerParent.value = res.parent || null
      pickerDirs.value = Array.isArray(res.dirs) ? res.dirs : []
      if (!res.success && res.message) pickerErr.value = res.message
    }
  } catch (err) {
    pickerErr.value = `读取目录失败：${err?.message || err}`
  } finally {
    pickerLoading.value = false
  }
}

function openDirPicker(idx) {
  pickerIdx.value = idx
  const row = rootList.value[idx] || { storage: 'local', path: '/' }
  pickerStorage.value = row.storage || 'local'
  pickerOpen.value = true
  void loadPickerDirs(row.path || '/')
}

function confirmPickerDir() {
  if (rootList.value[pickerIdx.value]) {
    rootList.value[pickerIdx.value].path = pickerPath.value
  }
  pickerOpen.value = false
}

const savedNotice = ref(false)
function handleSave() {
  const payload = clone(draft.value)
  delete payload.root_dirs
  delete payload.roots
  const cleaned = rootList.value
    .map(it => {
      const p = String(it.path || '').trim()
      if (!p) return ''
      const st = String(it.storage || 'local').trim() || 'local'
      return st === 'local' ? p : `${st}::${p}`
    })
    .filter(Boolean)
  for (let i = 1; i <= 8; i++) {
    payload[`local_root_${i}`] = cleaned[i - 1] || ''
  }
  emit('save', payload)
  savedNotice.value = true
  setTimeout(() => { savedNotice.value = false }, 1800)
}

onMounted(() => {
  expandHostDialog()
  void loadMeta()
})
onBeforeUnmount(() => restoreHostDialog())
</script>

<style scoped>
.ed2k-config-shell {
  --ed2k-bg: #f8fafc;
  --ed2k-surface: #ffffff;
  --ed2k-surface-2: #f1f5f9;
  --ed2k-border: #e2e8f0;
  --ed2k-border-strong: #cbd5e1;
  --ed2k-text: #0f172a;
  --ed2k-muted: #475569;
  --ed2k-primary: #0284c7;
  --ed2k-accent: #16a34a;
  --ed2k-danger: #dc2626;
  --ed2k-font-sans: 'IBM Plex Sans', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, -apple-system, sans-serif;
  --ed2k-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px;
  box-sizing: border-box;
  border-radius: 14px;
  font-family: var(--ed2k-font-sans);
  color: var(--ed2k-text);
  background: var(--ed2k-bg);
  border: 1px solid var(--ed2k-border);
}

.ed2k-config-shell[data-theme='dark'] {
  --ed2k-bg: #0f172a;
  --ed2k-surface: #1b2336;
  --ed2k-surface-2: #243047;
  --ed2k-border: #2e3b55;
  --ed2k-border-strong: #475569;
  --ed2k-text: #f8fafc;
  --ed2k-muted: #94a3b8;
  --ed2k-primary: #38bdf8;
  --ed2k-accent: #22c55e;
  --ed2k-danger: #ef4444;
}

.ed2k-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.ed2k-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-bottom: 12px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-surface);
}

.ed2k-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ed2k-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: var(--ed2k-surface-2);
  border: 1px solid var(--ed2k-border-strong);
  color: var(--ed2k-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--ed2k-font-mono);
  font-weight: 700;
  font-size: 11px;
  flex-shrink: 0;
}

.ed2k-eyebrow {
  font-family: var(--ed2k-font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--ed2k-muted);
}

.ed2k-header-title {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ed2k-text);
}

.ed2k-main-pane {
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-surface);
}

.ed2k-card {
  padding: 14px 16px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-bg);
}

.ed2k-section-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--ed2k-text);
}

.ed2k-section-desc {
  margin-top: 2px;
  font-size: 12px;
  color: var(--ed2k-muted);
}

.ed2k-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  align-items: start;
}

.ed2k-switch-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 11px 14px;
  border-radius: 9px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-surface-2);
}

.ed2k-switch-box strong {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--ed2k-text);
}

.ed2k-switch-box span {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  color: var(--ed2k-muted);
}

.ed2k-roots-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ed2k-root-item {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ed2k-storage-select {
  width: 210px;
  max-width: 210px;
  flex-shrink: 0;
}

.ed2k-picker-card {
  background: var(--ed2k-surface, #1b2336) !important;
  color: var(--ed2k-text, #f8fafc) !important;
  border: 1px solid var(--ed2k-border-strong, #475569);
}

.ed2k-picker-path {
  font-family: var(--ed2k-font-mono);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ed2k-primary, #38bdf8);
  overflow-wrap: anywhere;
}

.ed2k-picker-list {
  max-height: 320px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ed2k-picker-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  border-radius: 7px;
  cursor: pointer;
  border: 1px solid transparent;
  background: rgba(148, 163, 184, 0.06);
  transition: background-color 150ms ease, border-color 150ms ease;
}

.ed2k-picker-row:hover {
  background: rgba(56, 189, 248, 0.12);
  border-color: rgba(56, 189, 248, 0.35);
}

.ed2k-picker-row:focus-visible {
  outline: 2px solid var(--ed2k-primary, #38bdf8);
  outline-offset: 2px;
}

.ed2k-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  margin-top: 12px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-surface);
}

.ed2k-save-notice {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ed2k-accent);
}

@media (prefers-reduced-motion: reduce) {
  .ed2k-config-shell * { transition: none !important; }
}

@media (max-width: 760px) {
  .ed2k-config-shell { padding: 10px 12px; }
  .ed2k-grid-2 { grid-template-columns: 1fr; }
  .ed2k-root-item { flex-wrap: wrap; }
  .ed2k-storage-select { width: 100%; max-width: 100%; }
}
</style>
