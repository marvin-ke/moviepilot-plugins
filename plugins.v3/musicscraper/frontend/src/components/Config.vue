<script setup lang="ts">
import { ref, computed, inject, onMounted } from 'vue'
import FlowPipeline from './FlowPipeline.vue'
import { FLOW_STEPS } from './flow'

const props = defineProps({
  initialConfig: { type: Object as any, default: () => ({}) },
  api: { type: Object as () => MoviePilotApi, default: () => ({}) as any },
  pluginId: { type: String, default: '' },
  sourcePluginId: { type: String, default: '' },
  nativeSubscribe: { type: Function as any, default: null },
  // 侧栏全页里自己开的这个配置框：宿主不给 AppPage 传 initialConfig，
  // 起头和落盘都得走插件自己的 /config，而不是 emit('save') 交给宿主整体替换。
  standalone: { type: Boolean, default: false }
})

const emit = defineEmits(['save', 'close', 'switch', 'layout', 'updated'])

const DEFAULTS = {
  enabled: false,
  // 缺键按开：升级过来的装机没有这一项，默认关会让入口"升级完就消失"
  show_sidebar_nav: true,
  onlyonce: false,
  mode: '',
  cron: '0 3 * * sun',
  scraper_paths: '',
  exclude_paths: '',
  // 识别源留空 = 全部源：预填五个等于把这条规则从界面上抹掉
  resources: [] as string[],
  min_score: 3,
  // 关掉时歌词仍由宿主 lrclib / AMLL 取
  fill_lyrics: false,
  direct_write: true,
  lyric_mode: 'embed',
  cover_mode: 'embed',
  clean_lyrics_yaml: true,
  lrcapi_url: 'https://lrc.422000.xyz:42222',
  lrcapi_token: '123456'
}

const DOCS_URL = ''

// 老配置里的多选可能是分号/逗号分隔的字符串，控件要数组。这里只做拆分与去重，
// 不替用户把选项补全 —— 留空就是"全部源"，交给后端解释。
function toResourceList(value: any): string[] {
  const raw = Array.isArray(value) ? value : String(value ?? '').split(/[;,]/)
  const out: string[] = []
  for (const item of raw) {
    const name = String(item ?? '').trim()
    if (name && !out.includes(name)) out.push(name)
  }
  return out
}

const config = ref<Record<string, any>>({
  ...DEFAULTS,
  ...(props.initialConfig || {}),
  resources: toResourceList((props.initialConfig || {}).resources)
})

const saving = ref(false)
const showLrcToken = ref(false)
const audioExtensions = ref<string[]>([])
const snackbar = ref({ show: false, text: '', color: 'info' })

const storageOptions = ref([
  { title: '本地存储 (local)', value: 'local' },
  { title: '115网盘Pro', value: '115网盘Pro' },
  { title: '115网盘Pro2', value: '115网盘Pro2' },
])

interface RootRow {
  storage: string
  path: string
}

function parseRootsFromText(raw: string): RootRow[] {
  const lines = String(raw || '').split('\n').map(s => s.trim()).filter(Boolean)
  if (!lines.length) return [{ storage: 'local', path: '' }]
  return lines.map((line) => {
    if (line.startsWith('/') || line.startsWith('\\') || /^[a-zA-Z]:[\\/]/.test(line)) {
      return { storage: 'local', path: line }
    }
    const idx = line.indexOf(':')
    if (idx > 0) {
      return {
        storage: line.slice(0, idx).trim() || 'local',
        path: line.slice(idx + 1).trim() || '/',
      }
    }
    return { storage: 'local', path: line }
  })
}

const rootList = ref<RootRow[]>(parseRootsFromText(config.value.scraper_paths))

function syncRootsToConfig() {
  config.value.scraper_paths = rootList.value
    .map((r) => {
      const p = String(r.path || '').trim()
      if (!p) return ''
      return r.storage && r.storage !== 'local' ? `${r.storage}:${p}` : p
    })
    .filter(Boolean)
    .join('\n')
}

function addRootRow() {
  if (rootList.value.length >= 12) return
  rootList.value.push({ storage: 'local', path: '' })
}

function removeRootRow(idx: number) {
  rootList.value.splice(idx, 1)
  if (!rootList.value.length) rootList.value.push({ storage: 'local', path: '' })
  syncRootsToConfig()
}

const pickerOpen = ref(false)
const pickerIndex = ref(0)
const pickerStorage = ref('local')
const pickerPath = ref('/')
const pickerParent = ref<string | null>(null)
const pickerDirs = ref<Array<{ name: string; path: string }>>([])
const pickerLoading = ref(false)
const pickerError = ref('')

async function loadStorageOptions() {
  try {
    const res = await (props.api as MoviePilotApi).get(`${base.value}/storage_options`)
    if (res?.success && Array.isArray(res.storage_options) && res.storage_options.length) {
      storageOptions.value = res.storage_options
    }
  } catch (_) {
    // 保留默认选项
  }
}

async function loadPickerDirs(path: string) {
  pickerLoading.value = true
  pickerError.value = ''
  try {
    const q = `storage=${encodeURIComponent(pickerStorage.value)}&path=${encodeURIComponent(path || '/')}`
    const res = await (props.api as MoviePilotApi).get(`${base.value}/browse_dirs?${q}`)
    pickerPath.value = res?.path || path || '/'
    pickerParent.value = res?.parent ?? null
    pickerDirs.value = Array.isArray(res?.entries) ? res.entries : []
    if (res && res.success === false && res.message) {
      pickerError.value = res.message
    }
  } catch (e: any) {
    pickerError.value = e?.message || '读取目录失败'
    pickerDirs.value = []
  } finally {
    pickerLoading.value = false
  }
}

function openDirPicker(idx: number) {
  const row = rootList.value[idx] || { storage: 'local', path: '/' }
  pickerIndex.value = idx
  pickerStorage.value = row.storage || 'local'
  pickerOpen.value = true
  loadPickerDirs(row.path || '/')
}

function confirmPickerDir() {
  if (rootList.value[pickerIndex.value]) {
    rootList.value[pickerIndex.value].path = pickerPath.value
    syncRootsToConfig()
  }
  pickerOpen.value = false
}

interface HostToast {
  error(msg: string): unknown
  info(msg: string): unknown
  success(msg: string): unknown
  warning(msg: string): unknown
}
const toast = inject<HostToast | null>('moviepilot:toast', null)
const base = computed(() => `plugin/${props.pluginId || props.sourcePluginId}`)

function notify(msg: string, color = 'info') {
  if (toast) {
    const fn = (toast as any)[color] || toast.info
    fn.call(toast, msg)
    return
  }
  snackbar.value = { show: true, text: msg, color }
}

const modeItems = [
  { title: '只补缺（推荐）', value: '' },
  { title: '强制覆盖已有标签', value: 'force_all' }
]

const writeTargetItems = [
  { title: '仅内嵌到歌曲文件（推荐）', value: 'embed' },
  { title: '仅外挂文件（.lrc / cover.jpg）', value: 'sidecar' },
  { title: '内嵌 + 外挂同时保存', value: 'both' }
]

const resourceItems = [
  { title: '网易云 (netease)', value: 'netease' },
  { title: 'QQ 音乐 (qmusic)', value: 'qmusic' },
  { title: '酷狗 (kugou)', value: 'kugou' },
  { title: '咪咕 (migu)', value: 'migu' },
  { title: 'MusicBrainz', value: 'musicbrainz' },
  { title: '本地 LrcAPI (lrcapi)', value: 'lrcapi' }
]

const picked = computed(() => toResourceList(config.value.resources))
const sourceNote = computed(() =>
  picked.value.length
    ? `已勾选 ${picked.value.length} 个刮削源，将并行检索并按分数与完整度择优`
    : `未单独勾选时默认启用全部可用源（${resourceItems.map(i => i.title.split(' ')[0]).join(' / ')}）`
)

function selectAllSources() {
  config.value.resources = resourceItems.map(i => i.value)
}

function selectCommonSources() {
  config.value.resources = ['netease', 'qmusic', 'lrcapi']
}

function clearSources() {
  config.value.resources = []
}

const orderedSources = computed(() => {
  const list = picked.value.length ? picked.value : resourceItems.map(i => i.value)
  return list.map(val => ({
    value: val,
    title: resourceItems.find(i => i.value === val)?.title || val
  }))
})

function moveSource(idx: number, delta: number) {
  const list = picked.value.length ? [...picked.value] : resourceItems.map(i => i.value)
  const target = idx + delta
  if (target < 0 || target >= list.length) return
  const tmp = list[idx]
  list[idx] = list[target]
  list[target] = tmp
  config.value.resources = list
}

function saveConfig() {
  syncRootsToConfig()
  if (props.standalone) return saveStandalone()
  // 只负责把配置交给宿主：宿主自己 PUT /plugin/{id} 并弹「已保存 / 保存失败」。
  // 这里再弹一条会出现两条通知，而且它在请求发出前就报成功，失败了也照样说已保存。
  emit('save', config.value)
}

/** GET /config 回的是存下来的配置原值：resources 留空就是留空，不展开成全部源。
 *  保存成功后也重新取一次 —— POST 回的是整份 /status，那里的 resources 是本轮生效值，
 *  拿它起头会把"留空 = 全部源"这条规则在界面上写成显式选中的五个源。 */
async function loadStandalone() {
  try {
    const res = await (props.api as MoviePilotApi).get(`${base.value}/config`)
    if (!res) return
    config.value = {
      ...DEFAULTS,
      ...res,
      onlyonce: false,
      resources: toResourceList(res.resources)
    }
    rootList.value = parseRootsFromText(config.value.scraper_paths)
    // 实际会处理的扩展名（宿主白名单 ∩ 插件支持表）：宿主收走某个格式时这里立刻看得出
    audioExtensions.value = Array.isArray(res.audio_extensions) ? res.audio_extensions : []
  } catch (e: any) {
    notify(`配置读取失败：${e?.message || e}`, 'error')
  }
}

async function saveStandalone() {
  saving.value = true
  try {
    const body: Record<string, any> = { ...config.value, onlyonce: !!config.value.onlyonce }
    const res = await (props.api as MoviePilotApi).post(`${base.value}/config`, body)
    if (res && res.ok === false) {
      notify(res.message || '保存失败', 'warning')
      return
    }
    await loadStandalone()
    notify('配置已保存', 'success')
    emit('updated')
  } catch (e: any) {
    notify(`保存失败：${e?.message || e}`, 'error')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  // 一页摊开后没有左侧导航占宽，但两条路径输入框与流水线仍要比宿主默认 60rem 松一点
  emit('layout', { maxWidth: '64rem' })
  loadStorageOptions()
  if (props.standalone) loadStandalone()
})
</script>

<template>
  <v-theme-provider theme="dark">
  <v-card flat :class="['mls-card', standalone ? 'mls-card-fit' : '']" data-theme="dark">
    <div class="mls-head">
      <div class="ms-brand-badge mr-3">MS</div>
      <div class="mls-head-text">
        <div class="ms-eyebrow">MUSIC SCRAPER · CONFIG</div>
        <div class="text-h6">音乐刮削助手 · 配置</div>
        <div class="text-caption text-medium-emphasis">
          每个开关最后都落到音乐文件上且无法回滚，先看它管流水线哪一环
        </div>
      </div>
      <v-spacer />
      <v-switch v-model="config.enabled" color="success" hide-details inset
                :label="config.enabled ? '已启用' : '已停用'" />
    </div>
    <v-divider />

    <div class="mls-body">
      <!-- 流程：动画讲环节，细节去 docs；一页摊开后这里只留一句提醒，
           逐项判据与警告的完整版都在下面的具体项里说，不重复占一整屏 -->
      <section class="mls-group">
        <div class="mls-group-title">流程</div>
        <FlowPipeline :steps="FLOW_STEPS" variant="config" :running="true" />

        <div class="mls-docs">
          <div class="text-caption mls-warn">
            分数调到 1 会把翻唱、钢琴版当成原曲；强制覆盖会替换手工改过的标签 ——
            两者都写进文件、无法回滚，先小范围试一轮再全库跑。
          </div>
          <div class="text-caption text-grey mt-1">
            目录结构兜底、同分时取哪一份与各源现状可在数据看板中核对。
          </div>
        </div>
      </section>

      <!-- 运行与写入 -->
      <section class="mls-group">
        <div class="mls-group-title">运行与写入</div>

        <v-row dense>
          <v-col cols="12" md="6">
            <v-select v-model="config.mode" :items="modeItems" label="写入模式" hide-details />
          </v-col>
          <v-col cols="12" md="6">
            <v-text-field
              v-model="config.cron"
              label="执行周期"
              placeholder="5 位 cron；星期 0=周一…6=周日、7=周日，留空默认 0 3 * * sun"
              hide-details
            />
          </v-col>
        </v-row>

        <div class="text-caption text-grey mt-2">
          {{ config.mode === 'force_all' ? '强制覆盖：全库重扫重问，手工改过的标签会被替换（候选里没有的字段不会清空）。'
            : '只补缺：四项齐全的文件直接跳过，缺哪项补哪项，手工改过的标签不动。' }}
          最终是否覆盖取这里与宿主「设置 → 媒体刮削」的较强者。
        </div>

        <v-switch v-model="config.onlyonce" label="保存后立即运行一次" hide-details
                  color="primary" inset class="mt-2" />

        <div class="mt-2">
          <v-switch v-model="config.show_sidebar_nav" label="在主界面「整理」显示侧栏入口"
                    hide-details color="primary" inset />
          <div class="text-caption text-grey mt-1">
            数据页（逐文件核对与补齐）在这个入口里；关掉不影响周期扫描，也不影响宿主「插件管理 → 配置」。
          </div>
        </div>
      </section>

      <!-- 识别与匹配 -->
      <section class="mls-group">
        <div class="mls-group-title">识别与匹配</div>

        <v-row dense>
          <v-col cols="12" md="4">
            <v-text-field
              v-model.number="config.min_score"
              label="最低匹配分数（1-3）"
              type="number"
              min="1"
              max="3"
              hide-details
            />
          </v-col>
          <v-col cols="12" md="8" class="d-flex align-center flex-wrap ga-2">
            <span class="text-caption text-grey">快捷选择刮削源：</span>
            <v-btn size="x-small" variant="tonal" color="primary" @click="selectAllSources">全选</v-btn>
            <v-btn size="x-small" variant="tonal" color="info" @click="selectCommonSources">常用（网易云+QQ+本地）</v-btn>
            <v-btn size="x-small" variant="text" @click="clearSources">清空（默认全部）</v-btn>
          </v-col>
        </v-row>

        <div class="mls-source-grid mt-3">
          <v-checkbox
            v-for="item in resourceItems"
            :key="item.value"
            v-model="config.resources"
            :value="item.value"
            :label="item.title"
            color="primary"
            density="compact"
            hide-details
          />
        </div>
        <div class="text-caption text-grey mt-2">{{ sourceNote }}。</div>

        <div class="mls-order-box mt-2">
          <div class="text-caption text-grey mb-1">
            刮削源优先级排序（同分且字段完整度相同时，优先采用排在前面的源）：
          </div>
          <div class="mls-order-list">
            <div v-for="(item, idx) in orderedSources" :key="item.value" class="mls-order-item">
              <span class="mls-order-rank">#{{ idx + 1 }}</span>
              <span class="mls-order-name">{{ item.title }}</span>
              <v-btn
                icon="mdi-arrow-up"
                size="x-small"
                variant="text"
                density="compact"
                :disabled="idx === 0"
                @click="moveSource(idx, -1)"
              />
              <v-btn
                icon="mdi-arrow-down"
                size="x-small"
                variant="text"
                density="compact"
                :disabled="idx === orderedSources.length - 1"
                @click="moveSource(idx, 1)"
              />
            </div>
          </div>
        </div>

        <v-row dense class="mt-2">
          <v-col cols="12" md="7">
            <v-text-field
              v-model="config.lrcapi_url"
              label="本地 LrcAPI 服务地址（支持直接填到 /jsonapi）"
              placeholder="https://lrc.422000.xyz:42222/jsonapi"
              density="compact"
              hide-details
            />
          </v-col>
          <v-col cols="12" md="5">
            <v-text-field
              v-model="config.lrcapi_token"
              :type="showLrcToken ? 'text' : 'password'"
              label="LrcAPI 密钥（Authorization，可选）"
              placeholder="如开启鉴权请填写"
              density="compact"
              hide-details
              :append-inner-icon="showLrcToken ? 'mdi-eye-off-outline' : 'mdi-eye-outline'"
              @click:append-inner="showLrcToken = !showLrcToken"
            />
          </v-col>
        </v-row>

        <v-switch
          v-model="config.direct_write"
          label="直接写入标签、封面与歌词（不走 MP 刮削链，无 115 刷屏日志与 .yaml 文件）"
          hide-details
          color="primary"
          inset
          class="mt-2"
        />

        <v-row v-if="config.direct_write" dense class="mt-2">
          <v-col cols="12" md="6">
            <v-select
              v-model="config.lyric_mode"
              :items="writeTargetItems"
              label="歌词写入方式（内嵌 / 外挂）"
              density="compact"
              hide-details
            />
          </v-col>
          <v-col cols="12" md="6">
            <v-select
              v-model="config.cover_mode"
              :items="writeTargetItems"
              label="专辑封面写入方式（内嵌 / 外挂）"
              density="compact"
              hide-details
            />
          </v-col>
        </v-row>

        <v-switch
          v-model="config.fill_lyrics"
          label="缺歌词时主动去识别源抓（网易云 / QQ / LrcAPI）"
          hide-details
          color="primary"
          inset
          class="mt-1"
        />

        <v-switch
          v-model="config.clean_lyrics_yaml"
          label="自动清理伴生 .lyricsfile.yaml 文件（仅保留音频与 .lrc）"
          hide-details
          color="primary"
          inset
          class="mt-1"
        />

        <div class="text-caption text-grey mt-2">
          曲名 / 艺人 / 专辑 各 1 分，默认要 3 分全中才写；分数只是门槛，低于阈值只记失败、不碰文件。
          过了门槛的候选不止一个时，比谁给得全（年份 / 音轨 / 碟号 / 封面）。
          调低到 1-2 就可能把翻唱、纯音乐版当成原曲，标签写进文件无法回滚。
        </div>
        <div class="text-caption text-grey mt-1">
          五个源都是插件直连的公开检索接口，不必部署任何服务；只发清洗后的「曲名-艺人」，
          库内路径与目录结构不出本机。
        </div>
        <div class="text-caption text-grey mt-1">
          比对用的本地身份优先读文件已有标签，缺哪项就按目录结构兜底；猜不出来宁可判未达阈值，
          也不拿目录名凑假身份改写标签。
        </div>
      </section>

      <!-- 音乐库范围 -->
      <section class="mls-group">
        <div class="d-flex align-center justify-space-between mb-2">
          <div class="mls-group-title mb-0">音乐库范围（本地 / 115 网盘）</div>
          <v-btn
            size="small"
            color="primary"
            variant="tonal"
            prepend-icon="mdi-plus"
            :disabled="rootList.length >= 12"
            @click="addRootRow"
          >
            添加目录
          </v-btn>
        </div>
        <div class="text-caption text-grey mb-2">
          选择存储位置后，可手动输入或点击右侧文件夹图标下拉浏览选择本地或 115 网盘目录（最多 12 个）。
        </div>

        <div class="mls-roots-list">
          <div v-for="(item, idx) in rootList" :key="idx" class="mls-root-item">
            <v-select
              v-model="item.storage"
              :items="storageOptions"
              item-title="title"
              item-value="value"
              label="存储位置"
              variant="outlined"
              density="compact"
              hide-details
              class="mls-storage-select"
              @update:model-value="syncRootsToConfig"
            />
            <v-text-field
              v-model="item.path"
              :label="`目录路径 ${idx + 1}`"
              :placeholder="item.storage === 'local' ? '/media/music' : '/音乐'"
              variant="outlined"
              density="compact"
              hide-details
              class="flex-grow-1"
              @update:model-value="syncRootsToConfig"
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

        <v-textarea v-model="config.exclude_paths" :rows="1" auto-grow
                    label="排除路径（本地目录，一行一个）" hide-details class="mt-3" />

        <div class="text-caption text-grey mt-2">
          只处理宿主音频白名单与本插件支持列表的交集；.trickplay 缓存目录整棵跳过，
          指向库外的软链不碰 —— 写标签是按路径落到真实文件的。
        </div>
        <div v-if="audioExtensions.length" class="mls-chips mt-2">
          <v-chip v-for="ext in audioExtensions" :key="ext" size="x-small" variant="tonal"
                  color="grey">{{ ext }}</v-chip>
        </div>
      </section>
    </div>

    <v-divider />
    <div class="mls-actions">
      <v-btn v-if="!standalone" variant="text" class="text-none" prepend-icon="mdi-database-eye-outline"
             @click="emit('switch')">
        查看数据页
      </v-btn>
      <v-btn v-else variant="text" class="text-none" prepend-icon="mdi-close" @click="emit('close')">
        关闭
      </v-btn>
      <v-spacer />
      <v-btn color="primary" variant="flat" prepend-icon="mdi-content-save" class="text-none"
             :loading="saving" @click="saveConfig">
        保存配置
      </v-btn>
    </div>

    <v-snackbar v-model="snackbar.show" :color="snackbar.color" timeout="3500" location="bottom">
      {{ snackbar.text }}
    </v-snackbar>

    <!-- 目录浏览弹窗 -->
    <v-dialog v-model="pickerOpen" max-width="640">
      <v-card class="mls-picker-card">
        <div class="mls-head">
          <div class="ms-brand-badge mr-2">DIR</div>
          <div class="mls-head-text">
            <div class="text-subtitle-1 font-weight-bold">浏览选择目录（{{ pickerStorage }}）</div>
            <div class="text-caption text-grey">{{ pickerPath }}</div>
          </div>
          <v-spacer />
          <v-btn icon="mdi-close" size="small" variant="text" @click="pickerOpen = false" />
        </div>
        <div class="pa-4">
          <div class="d-flex align-center ga-2 mb-3">
            <v-btn
              size="small"
              variant="tonal"
              prepend-icon="mdi-arrow-up"
              :disabled="!pickerParent || pickerLoading"
              @click="pickerParent && loadPickerDirs(pickerParent)"
            >
              上一级
            </v-btn>
            <v-btn
              size="small"
              variant="text"
              prepend-icon="mdi-refresh"
              :loading="pickerLoading"
              @click="loadPickerDirs(pickerPath)"
            >
              刷新
            </v-btn>
          </div>
          <v-alert v-if="pickerError" type="warning" variant="tonal" density="compact" class="mb-2">
            {{ pickerError }}
          </v-alert>
          <div v-if="pickerLoading" class="d-flex justify-center py-6">
            <v-progress-circular indeterminate color="primary" size="26" />
          </div>
          <div v-else-if="!pickerDirs.length" class="text-center text-grey py-6 text-body-2">
            当前目录下没有子文件夹，可直接点击下方「选择当前目录」。
          </div>
          <div v-else class="mls-picker-list">
            <div
              v-for="d in pickerDirs"
              :key="d.path"
              class="mls-picker-row"
              @click="loadPickerDirs(d.path)"
            >
              <div class="d-flex align-center ga-2">
                <v-icon icon="mdi-folder" color="warning" size="18" />
                <span class="text-body-2">{{ d.name }}</span>
              </div>
              <v-icon icon="mdi-chevron-right" size="18" class="text-grey" />
            </div>
          </div>
        </div>
        <v-divider />
        <div class="mls-actions">
          <v-spacer />
          <v-btn variant="text" @click="pickerOpen = false">取消</v-btn>
          <v-btn color="primary" variant="elevated" prepend-icon="mdi-check" @click="confirmPickerDir">
            选择当前目录
          </v-btn>
        </div>
      </v-card>
    </v-dialog>
  </v-card>
  </v-theme-provider>
</template>

<style scoped>
/* 仅插件内局部样式；不得写全局 v- 或 mdi- 类规则（构建有 postcss 门禁）。 */
.mls-card {
  width: 100%;
  display: flex;
  flex-direction: column;
  background: radial-gradient(circle at top right, rgba(34, 211, 238, 0.12), transparent 38%),
    radial-gradient(circle at bottom left, rgba(168, 85, 247, 0.14), transparent 42%),
    #0b1021 !important;
  color: #e2e8f0;
  border-radius: 14px;
  overflow: hidden;
}
.mls-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 18px;
  background: rgba(15, 23, 42, 0.88);
  border-bottom: 1px solid rgba(56, 189, 248, 0.18);
}
.ms-brand-badge {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 800;
  font-size: 14px;
  color: #f8fafc;
  background: linear-gradient(135deg, #06b6d4 0%, #8b5cf6 100%);
  box-shadow: 0 4px 14px rgba(34, 211, 238, 0.28);
  flex-shrink: 0;
}
.ms-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 1.2px;
  color: #22d3ee;
}
.mls-head-text { min-width: 0; }
.mls-body { flex: 1 1 auto; min-height: 0; overflow-y: auto; padding: 12px 18px 16px; }
/* 侧栏对话框里整张卡要被限高：限在卡片上、让正文自己滚，
   底部的保存条才不会顶出可视区被裁掉（宿主那层滚动交给 v-dialog 做不了这件事）。 */
.mls-card-fit { max-height: 86vh; }
.mls-group {
  padding: 14px 16px;
  margin-bottom: 12px;
  border-radius: 12px;
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.16);
  backdrop-filter: blur(10px);
}
.mls-group-title { font-size: 13px; font-weight: 700; margin-bottom: 10px; color: #f1f5f9; }
.mls-docs { margin-top: 14px; padding-top: 10px; border-top: 1px solid rgba(148, 163, 184, 0.16); }
.mls-warn { color: rgb(var(--v-theme-warning)); }
.mls-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.mls-source-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 4px 12px; padding: 8px 12px; border-radius: 10px; background: rgba(30, 41, 59, 0.52); border: 1px solid rgba(148, 163, 184, 0.14); }
.mls-order-box { padding: 8px 12px; border-radius: 10px; background: rgba(30, 41, 59, 0.42); border: 1px dashed rgba(56, 189, 248, 0.25); }
.mls-order-list { display: flex; flex-wrap: wrap; gap: 6px; }
.mls-order-item { display: inline-flex; align-items: center; gap: 4px; padding: 3px 8px; border-radius: 8px; background: rgba(34, 211, 238, 0.12); border: 1px solid rgba(34, 211, 238, 0.28); font-size: 12px; }
.mls-order-rank { font-weight: 700; color: #22d3ee; }
.mls-order-name { margin-right: 2px; }
.mls-roots-list { display: flex; flex-direction: column; gap: 10px; }
.mls-root-item { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.mls-storage-select { min-width: 170px; max-width: 210px; }
.mls-picker-card { background: #0f172a !important; color: #e2e8f0; border: 1px solid rgba(56, 189, 248, 0.25); }
.mls-picker-list { max-height: 300px; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; }
.mls-picker-row { display: flex; align-items: center; justify-content: space-between; padding: 8px 12px; border-radius: 8px; cursor: pointer; background: rgba(30, 41, 59, 0.5); }
.mls-picker-row:hover { background: rgba(34, 211, 238, 0.14); }
.mls-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 18px;
  background: rgba(15, 23, 42, 0.9);
  border-top: 1px solid rgba(56, 189, 248, 0.16);
}
</style>
