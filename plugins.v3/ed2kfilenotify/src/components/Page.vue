<template>
  <div ref="rootRef" class="ed2k-page-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="ed2k-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ed2k-page-header">
        <div class="ed2k-header-brand">
          <div class="ed2k-brand-badge">eD2k</div>
          <div>
            <div class="ed2k-eyebrow">ED2K FILE NOTIFY · WORKBENCH</div>
            <div class="ed2k-page-title">
              ed2k生成助手
              <v-chip
                size="x-small"
                :color="data.running ? 'warning' : (data.enabled ? 'success' : 'default')"
                variant="tonal"
                class="ms-2"
              >
                {{ data.running ? '计算中' : (data.enabled ? '已启用' : '未启用') }}
              </v-chip>
            </div>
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

      <div class="ed2k-page-body">
        <v-alert
          v-if="toastMsg"
          :type="toastType"
          variant="tonal"
          density="compact"
          closable
          class="mb-3"
          @click:close="toastMsg = ''"
        >
          {{ toastMsg }}
        </v-alert>

        <!-- 01 任务状态 -->
        <div class="ed2k-card mb-3">
          <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-2">
            <div class="ed2k-section-title">
              <v-icon icon="mdi-progress-clock" size="18" color="primary" class="me-2" />
              01 · 当前计算状态
            </div>
            <v-btn size="small" variant="tonal" color="primary" prepend-icon="mdi-refresh" :loading="loading" @click="fetchDashboard">
              刷新状态
            </v-btn>
          </div>
          <div class="ed2k-status-box">
            {{ data.enabled ? (data.status || '尚未提交计算。') : '插件尚未启用，请先点击右下角「设置」启用插件并配置本地目录；仍可下载已有历史报表。' }}
          </div>

          <!-- 断点续跑 -->
          <div v-if="data.unfinished_jobs?.length" class="mt-3">
            <div v-for="job in data.unfinished_jobs" :key="job.id" class="ed2k-resume-row">
              <div class="ed2k-resume-info">
                <span class="ed2k-resume-time">{{ job.started }}</span>
                <span class="ed2k-resume-path">{{ job.path }}</span>
                <span class="ed2k-resume-rem">
                  {{ job.remaining ? `还剩 ${job.remaining}/${job.total} 个文件` : (job.planned ? '等待完成报表' : '尚未扫描文件') }}
                </span>
              </div>
              <v-btn
                size="small"
                color="primary"
                variant="tonal"
                prepend-icon="mdi-play"
                :disabled="data.running"
                @click="resumeJob(job.id)"
              >
                继续任务
              </v-btn>
            </div>
          </div>
        </div>

        <!-- 02 本地文件浏览与生成 -->
        <div class="ed2k-card mb-3">
          <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
            <div>
              <div class="ed2k-section-title">
                <v-icon icon="mdi-folder-open-outline" size="18" color="primary" class="me-2" />
                02 · 本地目录与一键生成
              </div>
              <div class="ed2k-section-desc">点击下方目录切换路径，支持单文件生成或整目录批量生成（批量不进入子目录）。</div>
            </div>
          </div>

          <div v-if="!data.enabled" class="ed2k-empty">请先启用插件。</div>
          <div v-else-if="!data.roots?.length" class="ed2k-empty">尚未配置可访问的本地目录，请先在「设置」中添加。</div>
          <template v-else>
            <!-- 根目录快捷切换 -->
            <div class="d-flex flex-wrap ga-2 mb-3">
              <v-chip
                v-for="r in data.roots"
                :key="r"
                size="small"
                :color="data.browser?.root === r ? 'primary' : 'default'"
                :variant="data.browser?.root === r ? 'tonal' : 'outlined'"
                prepend-icon="mdi-folder-home-outline"
                class="ed2k-click-chip"
                @click="browsePath(r, 1)"
              >
                {{ r }}
              </v-chip>
            </div>

            <div v-if="data.browser?.error" class="ed2k-empty text-warning">
              {{ data.browser.error }}
            </div>
            <div v-else-if="data.browser" class="ed2k-browser-box">
              <div class="ed2k-browser-bar">
                <div class="ed2k-browser-path">
                  <span>{{ data.browser.path }}</span>
                  <span class="ed2k-page-tag">第 {{ data.browser.page }}/{{ data.browser.pages }} 页</span>
                </div>
                <div class="d-flex align-center flex-wrap ga-2">
                  <v-btn
                    v-if="data.browser.parent"
                    size="small"
                    variant="tonal"
                    prepend-icon="mdi-arrow-up"
                    @click="browsePath(data.browser.parent, 1)"
                  >
                    上一级
                  </v-btn>
                  <v-btn
                    v-if="data.browser.file_count > 0"
                    size="small"
                    color="primary"
                    variant="elevated"
                    prepend-icon="mdi-lightning-bolt"
                    :disabled="data.running"
                    @click="generateBatch(data.browser.path)"
                  >
                    批量生成本目录 ({{ data.browser.file_count }} 个)
                  </v-btn>
                </div>
              </div>

              <div v-if="!data.browser.entries?.length" class="ed2k-empty">
                当前目录没有子目录或符合扩展名的视频文件。
              </div>
              <div v-else class="ed2k-entry-list">
                <div v-for="item in data.browser.entries" :key="item.path" class="ed2k-entry-row">
                  <div class="ed2k-entry-name" :class="{ 'is-dir': !item.is_file }" @click="!item.is_file && browsePath(item.path, 1)">
                    <v-icon :icon="item.is_file ? 'mdi-file-video-outline' : 'mdi-folder'" size="18" :color="item.is_file ? 'info' : 'warning'" class="me-2" />
                    <span>{{ item.name }}</span>
                  </div>
                  <v-btn
                    v-if="item.is_file"
                    size="x-small"
                    color="primary"
                    variant="tonal"
                    :disabled="data.running"
                    @click="generateSingle(item.path)"
                  >
                    生成 eD2k
                  </v-btn>
                  <v-btn
                    v-else
                    size="x-small"
                    variant="text"
                    @click="browsePath(item.path, 1)"
                  >
                    打开
                  </v-btn>
                </div>
              </div>

              <div v-if="data.browser.pages > 1" class="d-flex justify-end ga-2 mt-3">
                <v-btn size="small" variant="tonal" :disabled="data.browser.page <= 1" @click="browsePath(data.browser.path, data.browser.page - 1)">
                  上一页
                </v-btn>
                <v-btn size="small" variant="tonal" :disabled="data.browser.page >= data.browser.pages" @click="browsePath(data.browser.path, data.browser.page + 1)">
                  下一页
                </v-btn>
              </div>
            </div>
          </template>
        </div>

        <!-- 03 历史 Excel 报表 -->
        <div class="ed2k-card">
          <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-2">
            <div>
              <div class="ed2k-section-title">
                <v-icon icon="mdi-file-excel-outline" size="18" color="success" class="me-2" />
                03 · 历史 Excel 报表（共 {{ data.reports?.total || 0 }} 份）
              </div>
              <div class="ed2k-section-desc">批量生成后会自动生成 Excel，包含文件名、大小与完整 eD2k 链接。</div>
            </div>
          </div>

          <div v-if="!data.reports?.items?.length" class="ed2k-empty">
            暂无报表。生成第一个 eD2k 后，Excel 会自动出现在这里。
          </div>
          <template v-else>
            <div class="d-flex flex-wrap ga-2 mb-3">
              <v-chip
                v-for="fname in data.reports.items"
                :key="fname"
                size="small"
                :color="data.reports.selected === fname ? 'primary' : 'default'"
                :variant="data.reports.selected === fname ? 'tonal' : 'outlined'"
                :prepend-icon="data.reports.selected === fname ? 'mdi-check' : 'mdi-file-excel-outline'"
                class="ed2k-click-chip"
                @click="selectReport(fname, data.reports.page)"
              >
                {{ fname }}
              </v-chip>
            </div>

            <div v-if="data.reports.pages > 1" class="d-flex ga-2 mb-3">
              <v-btn size="x-small" variant="tonal" :disabled="data.reports.page <= 1" @click="selectReport(null, data.reports.page - 1)">上一页</v-btn>
              <v-btn size="x-small" variant="tonal" :disabled="data.reports.page >= data.reports.pages" @click="selectReport(null, data.reports.page + 1)">下一页</v-btn>
            </div>

            <div v-if="data.reports.selected" class="d-flex align-center flex-wrap ga-2">
              <v-btn
                size="small"
                color="primary"
                variant="tonal"
                prepend-icon="mdi-download"
                :loading="downloading"
                @click="downloadSelectedReport"
              >
                下载所选 Excel
              </v-btn>
              <v-btn
                v-if="!confirmDelete"
                size="small"
                color="error"
                variant="text"
                prepend-icon="mdi-trash-can-outline"
                :disabled="data.running || data.reports.protected"
                @click="confirmDelete = true"
              >
                删除报表
              </v-btn>
              <template v-else>
                <v-btn size="small" color="error" variant="elevated" @click="confirmCleanupReport">确认永久删除</v-btn>
                <v-btn size="small" variant="text" @click="confirmDelete = false">取消</v-btn>
              </template>
              <span class="ed2k-report-name">{{ data.reports.selected }}</span>
            </div>
          </template>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="ed2k-page-footer">
        <v-btn color="info" variant="tonal" prepend-icon="mdi-refresh" :loading="loading" @click="fetchDashboard">
          刷新
        </v-btn>
        <div class="d-flex align-center ga-3">
          <v-btn variant="text" @click="emit('close')">关闭</v-btn>
          <v-btn color="primary" variant="elevated" prepend-icon="mdi-cog-outline" @click="emit('switch')">
            设置
          </v-btn>
        </div>
      </div>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'Ed2kFileNotify' },
})
const emit = defineEmits(['switch', 'close'])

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

const loading = ref(false)
const downloading = ref(false)
const confirmDelete = ref(false)
const toastMsg = ref('')
const toastType = ref('info')
const data = ref({
  enabled: false,
  running: false,
  status: '',
  roots: [],
  unfinished_jobs: [],
  reports: { total: 0, page: 1, pages: 1, selected: null, protected: false, items: [] },
  browser: null,
})

function showToast(msg, type = 'info') {
  toastMsg.value = msg
  toastType.value = type
}

async function fetchDashboard() {
  if (!props.api?.get) return
  loading.value = true
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/dashboard`)
    if (res?.success) {
      data.value = res
    }
  } catch (err) {
    showToast(`读取状态失败：${err?.message || err}`, 'error')
  } finally {
    loading.value = false
  }
}

async function browsePath(path, page = 1) {
  const res = await props.api.post(`plugin/${props.pluginId}/browse`, { path, page })
  if (res && !res.success && res.message) showToast(res.message, 'warning')
  await fetchDashboard()
}

async function generateSingle(path) {
  const res = await props.api.post(`plugin/${props.pluginId}/generate`, { storage: 'local', type: 'file', path })
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning')
  await fetchDashboard()
}

async function generateBatch(path) {
  const res = await props.api.post(`plugin/${props.pluginId}/generate_batch`, { path })
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning')
  await fetchDashboard()
}

async function resumeJob(jobId) {
  const res = await props.api.post(`plugin/${props.pluginId}/resume`, { job_id: jobId })
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning')
  await fetchDashboard()
}

async function selectReport(filename, page = 1) {
  confirmDelete.value = false
  await props.api.post(`plugin/${props.pluginId}/select_report`, { filename, page })
  await fetchDashboard()
}

async function downloadSelectedReport() {
  const filename = data.value.reports?.selected
  if (!filename) return
  downloading.value = true
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/download_report?filename=${encodeURIComponent(filename)}`)
    if (res?.success && res.b64) {
      const a = document.createElement('a')
      a.href = `data:${res.mime || 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'};base64,${res.b64}`
      a.download = filename
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
    } else {
      showToast(res?.message || '下载失败', 'error')
    }
  } finally {
    downloading.value = false
  }
}

async function confirmCleanupReport() {
  const filename = data.value.reports?.selected
  if (!filename) return
  await props.api.post(`plugin/${props.pluginId}/cleanup_report`, { filename, action: 'prepare' })
  const res = await props.api.post(`plugin/${props.pluginId}/cleanup_report`, { filename, action: 'confirm' })
  confirmDelete.value = false
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning')
  await fetchDashboard()
}

onMounted(() => {
  expandHostDialog()
  void fetchDashboard()
})
onBeforeUnmount(() => restoreHostDialog())
</script>

<style scoped>
.ed2k-page-shell {
  --ed2k-primary: #60a5fa;
  --ed2k-border: rgba(148, 163, 184, 0.16);
  --ed2k-glass: rgba(20, 26, 40, 0.7);
  --ed2k-glass-strong: rgba(14, 19, 30, 0.9);
  --ed2k-card: rgba(15, 23, 42, 0.56);
  --ed2k-text: #f8fafc;
  --ed2k-muted: rgba(226, 232, 240, 0.65);
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px 20px 14px;
  box-sizing: border-box;
  border-radius: 14px;
  color: var(--ed2k-text);
  background:
    radial-gradient(820px 520px at 4% -6%, rgb(56 189 248 / 14%), transparent 60%),
    radial-gradient(720px 520px at 104% 0%, rgb(139 92 246 / 14%), transparent 62%),
    radial-gradient(820px 580px at 46% 112%, rgb(96 165 250 / 10%), transparent 60%),
    linear-gradient(165deg, #0d121d, #0f1522 48%, #0b0f19);
}

.ed2k-theme-provider {
  display: flex;
  flex-direction: column;
  width: 100%;
  background: transparent;
}

.ed2k-page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  margin-bottom: 14px;
  border-radius: 12px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-glass-strong);
  backdrop-filter: blur(20px) saturate(150%);
}

.ed2k-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ed2k-brand-badge {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: linear-gradient(135deg, #3b82f6, #6366f1);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 11px;
  flex-shrink: 0;
}

.ed2k-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--ed2k-primary);
}

.ed2k-page-title {
  display: flex;
  align-items: center;
  font-size: 15px;
  font-weight: 700;
  color: var(--ed2k-text);
}

.ed2k-page-body {
  height: auto;
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 16px;
  border-radius: 14px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-glass);
  backdrop-filter: blur(20px) saturate(150%);
}

.ed2k-card {
  padding: 16px;
  border-radius: 12px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-card);
}

.ed2k-section-title {
  display: flex;
  align-items: center;
  font-size: 14px;
  font-weight: 700;
  color: var(--ed2k-text);
}

.ed2k-section-desc {
  margin-top: 2px;
  font-size: 12px;
  color: var(--ed2k-muted);
}

.ed2k-status-box {
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: rgba(96, 165, 250, 0.08);
  font-size: 13px;
  color: var(--ed2k-text);
}

.ed2k-resume-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 8px 12px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: rgba(148, 163, 184, 0.05);
  margin-top: 8px;
}

.ed2k-resume-info {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 12.5px;
}

.ed2k-resume-time {
  color: var(--ed2k-muted);
}

.ed2k-resume-path {
  font-weight: 600;
  overflow-wrap: anywhere;
}

.ed2k-resume-rem {
  color: var(--ed2k-primary);
}

.ed2k-click-chip {
  cursor: pointer;
}

.ed2k-browser-box {
  border: 1px solid var(--ed2k-border);
  border-radius: 10px;
  padding: 12px;
  background: rgba(148, 163, 184, 0.04);
}

.ed2k-browser-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding-bottom: 10px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--ed2k-border);
}

.ed2k-browser-path {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13px;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.ed2k-page-tag {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--ed2k-muted);
}

.ed2k-entry-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ed2k-entry-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 6px 10px;
  border-radius: 8px;
  background: rgba(148, 163, 184, 0.04);
}

.ed2k-entry-name {
  display: flex;
  align-items: center;
  min-width: 0;
  font-size: 13px;
  overflow-wrap: anywhere;
}

.ed2k-entry-name.is-dir {
  cursor: pointer;
  color: var(--ed2k-primary);
}

.ed2k-empty {
  padding: 20px 12px;
  text-align: center;
  font-size: 13px;
  color: var(--ed2k-muted);
}

.ed2k-report-name {
  font-size: 12px;
  color: var(--ed2k-muted);
  overflow-wrap: anywhere;
}

.ed2k-page-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  margin-top: 14px;
  border-radius: 12px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-glass-strong);
}

@media (max-width: 760px) {
  .ed2k-page-shell {
    padding: 10px 12px;
  }
}
</style>
