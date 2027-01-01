<template>
  <div ref="rootRef" class="ed2k-page-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="ed2k-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ed2k-page-header">
        <div class="ed2k-header-brand">
          <div class="ed2k-brand-badge">eD2k</div>
          <div>
            <div class="ed2k-eyebrow">ED2K HELPER · STATUS</div>
            <div class="ed2k-page-title">
              ed2k生成助手 - 运行数据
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

        <!-- 顶部 4 格统计卡片 -->
        <div class="ed2k-stats-grid mb-3">
          <div class="ed2k-stat-card is-purple">
            <div>
              <div class="ed2k-stat-label">累计生成 eD2k</div>
              <div class="ed2k-stat-val">{{ data.stats?.total_generated || 0 }}</div>
            </div>
            <v-icon icon="mdi-link-variant" size="26" color="purple-lighten-2" />
          </div>
          <div class="ed2k-stat-card is-green">
            <div>
              <div class="ed2k-stat-label">今日生成</div>
              <div class="ed2k-stat-val">{{ data.stats?.today_generated || 0 }}</div>
            </div>
            <v-icon icon="mdi-calendar-today" size="26" color="success" />
          </div>
          <div class="ed2k-stat-card is-blue">
            <div>
              <div class="ed2k-stat-label">历史报表数</div>
              <div class="ed2k-stat-val">{{ data.stats?.reports_count || 0 }}</div>
            </div>
            <v-icon icon="mdi-file-excel-outline" size="26" color="info" />
          </div>
          <div class="ed2k-stat-card is-slate">
            <div>
              <div class="ed2k-stat-label">当前状态</div>
              <div class="ed2k-stat-val is-text">{{ data.stats?.state_label || '空闲' }}</div>
            </div>
            <v-icon icon="mdi-progress-clock" size="26" color="grey-lighten-1" />
          </div>
        </div>

        <!-- 任务进度卡片 -->
        <div class="ed2k-card mb-3">
          <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-2">
            <div class="d-flex align-center ga-2">
              <v-icon
                icon="mdi-lightning-bolt-outline"
                size="18"
                :color="data.running ? 'warning' : (data.progress?.label === '已完成' ? 'success' : 'primary')"
              />
              <span class="ed2k-section-title">eD2k 计算任务进度</span>
              <v-chip
                size="x-small"
                variant="tonal"
                :color="data.running ? 'warning' : (data.progress?.label === '已完成' ? 'success' : 'default')"
              >
                {{ data.running ? '进行中' : (data.progress?.label || '空闲') }}
              </v-chip>
            </div>
            <span class="ed2k-muted-text">更新于 {{ data.progress?.updated_at || '-' }}</span>
          </div>

          <v-progress-linear
            :model-value="data.running ? (data.progress?.percent || 0) : (data.progress?.label === '已完成' ? 100 : 0)"
            :color="data.running ? 'warning' : (data.progress?.label === '已完成' ? 'success' : 'primary')"
            height="8"
            rounded
            class="mb-2"
          />

          <div class="ed2k-muted-text">
            <template v-if="data.running">
              已读取 {{ data.progress?.done_text }} / {{ data.progress?.total_text }}（{{ data.progress?.percent }}%）
              | 速度 {{ data.progress?.speed_text }} · 预计剩余 {{ data.progress?.eta_text }}
              | 成功 {{ data.progress?.saved || 0 }} · 跳过 {{ data.progress?.skipped || 0 }} · 失败 {{ data.progress?.failed || 0 }}
            </template>
            <template v-else-if="data.progress?.label === '已完成'">
              已处理 {{ data.progress?.processed_files || 0 }} / {{ data.progress?.total_files || 0 }}（100.0%）
              | 成功 {{ data.progress?.saved || 0 }} · 跳过 {{ data.progress?.skipped || 0 }} · 失败 {{ data.progress?.failed || 0 }}
              <span v-if="data.progress?.target_path"> | 目标：{{ data.progress.target_path }}</span>
            </template>
            <template v-else>
              {{ data.enabled ? (data.status || '当前无运行中任务，可在下方目录选择文件或批量生成。') : '插件未启用，请先点击右下角「设置」启用。' }}
            </template>
          </div>

          <!-- 断点续跑 -->
          <div v-if="data.unfinished_jobs?.length" class="mt-3">
            <div v-for="job in data.unfinished_jobs" :key="job.id" class="ed2k-resume-row">
              <div class="ed2k-resume-info">
                <span class="ed2k-muted-text">{{ job.started }}</span>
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

        <!-- 最近生成记录 -->
        <div class="ed2k-card ed2k-table-card mb-3">
          <div class="d-flex align-center justify-space-between px-4 pt-3 pb-2">
            <div class="ed2k-section-title">
              <v-icon icon="mdi-history" size="18" color="primary" class="me-2" />
              最近生成记录（{{ data.records?.length || 0 }} 条）
            </div>
            <v-btn
              v-if="data.records?.length"
              size="x-small"
              variant="text"
              color="error"
              prepend-icon="mdi-delete-outline"
              @click="clearRecords"
            >
              清空记录
            </v-btn>
          </div>
          <v-divider />
          <v-table density="compact">
            <thead>
              <tr>
                <th class="text-no-wrap">时间</th>
                <th class="text-no-wrap">方式</th>
                <th class="text-no-wrap">文件名</th>
                <th class="text-no-wrap">大小</th>
                <th class="text-no-wrap">eD2k 链接</th>
                <th class="text-no-wrap">状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!data.records?.length">
                <td colspan="6" class="text-center text-medium-emphasis py-5">
                  暂无生成记录，在下方选择文件或目录点击生成后将自动记录。
                </td>
              </tr>
              <tr v-for="(rec, idx) in data.records" :key="`${rec.time}-${idx}`">
                <td class="text-caption text-no-wrap">{{ rec.time }}</td>
                <td class="text-no-wrap">
                  <v-chip size="x-small" :color="rec.mode === '批量' ? 'purple' : 'info'" variant="tonal">
                    {{ rec.mode }}
                  </v-chip>
                </td>
                <td class="ed2k-col-name text-body-2">{{ rec.name }}</td>
                <td class="text-caption text-no-wrap">{{ rec.size }}</td>
                <td class="ed2k-col-link">
                  <div v-if="rec.ed2k" class="d-flex align-center ga-2">
                    <span class="ed2k-link-text" :title="rec.ed2k">{{ rec.ed2k }}</span>
                    <v-btn size="x-small" variant="tonal" color="primary" @click="copyLink(rec.ed2k)">
                      复制
                    </v-btn>
                  </div>
                  <span v-else class="text-medium-emphasis">-</span>
                </td>
                <td class="text-no-wrap">
                  <v-chip
                    size="x-small"
                    :color="rec.status === '成功' ? 'success' : (rec.status === '跳过' ? 'warning' : 'error')"
                    variant="tonal"
                  >
                    {{ rec.status }}
                  </v-chip>
                </td>
              </tr>
            </tbody>
          </v-table>
        </div>

        <!-- 本地目录与一键生成 -->
        <div class="ed2k-card mb-3">
          <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
            <div>
              <div class="ed2k-section-title">
                <v-icon icon="mdi-folder-open-outline" size="18" color="primary" class="me-2" />
                本地目录与一键生成
              </div>
              <div class="ed2k-section-desc">点击下方目录切换路径，支持单文件生成或整目录批量生成（批量不进入子目录）。</div>
            </div>
          </div>

          <div v-if="!data.enabled" class="ed2k-empty">请先启用插件。</div>
          <div v-else-if="!data.roots?.length" class="ed2k-empty">尚未配置可访问的本地目录，请先在「设置」中添加。</div>
          <template v-else>
            <div class="d-flex flex-wrap ga-2 mb-3">
              <v-chip
                v-for="r in data.roots"
                :key="r.raw || r"
                size="small"
                :color="(data.browser?.storage === r.storage && data.browser?.root === r.path) ? 'primary' : 'default'"
                :variant="(data.browser?.storage === r.storage && data.browser?.root === r.path) ? 'tonal' : 'outlined'"
                :prepend-icon="r.storage === 'local' ? 'mdi-folder-home-outline' : 'mdi-cloud-outline'"
                class="ed2k-click-chip"
                @click="browsePath(r.storage || 'local', r.path || r, 1)"
              >
                {{ r.label || r }}
              </v-chip>
            </div>

            <div v-if="data.browser?.error" class="ed2k-empty text-warning">
              {{ data.browser.error }}
            </div>
            <div v-else-if="data.browser" class="ed2k-browser-box">
              <div class="ed2k-browser-bar">
                <div class="ed2k-browser-path">
                  <v-chip size="x-small" color="info" variant="tonal">
                    {{ data.browser.storage === 'local' ? '本地' : data.browser.storage }}
                  </v-chip>
                  <span>{{ data.browser.path }}</span>
                  <span class="ed2k-muted-text">第 {{ data.browser.page }}/{{ data.browser.pages }} 页</span>
                </div>
                <div class="d-flex align-center flex-wrap ga-2">
                  <v-btn
                    v-if="data.browser.parent"
                    size="small"
                    variant="tonal"
                    prepend-icon="mdi-arrow-up"
                    @click="browsePath(data.browser.storage || 'local', data.browser.parent, 1)"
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
                    @click="generateBatch(data.browser.storage || 'local', data.browser.path)"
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
                  <div class="ed2k-entry-name" :class="{ 'is-dir': !item.is_file }" @click="!item.is_file && browsePath(item.storage || 'local', item.path, 1)">
                    <v-icon :icon="item.is_file ? 'mdi-file-video-outline' : 'mdi-folder'" size="18" :color="item.is_file ? 'info' : 'warning'" class="me-2" />
                    <span>{{ item.name }}</span>
                  </div>
                  <v-btn
                    v-if="item.is_file"
                    size="x-small"
                    color="primary"
                    variant="tonal"
                    :disabled="data.running"
                    @click="generateSingle(item.storage || 'local', item.path)"
                  >
                    生成 eD2k
                  </v-btn>
                  <v-btn
                    v-else
                    size="x-small"
                    variant="text"
                    @click="browsePath(item.storage || 'local', item.path, 1)"
                  >
                    打开
                  </v-btn>
                </div>
              </div>

              <div v-if="data.browser.pages > 1" class="d-flex justify-end ga-2 mt-3">
                <v-btn size="small" variant="tonal" :disabled="data.browser.page <= 1" @click="browsePath(data.browser.storage || 'local', data.browser.path, data.browser.page - 1)">
                  上一页
                </v-btn>
                <v-btn size="small" variant="tonal" :disabled="data.browser.page >= data.browser.pages" @click="browsePath(data.browser.storage || 'local', data.browser.path, data.browser.page + 1)">
                  下一页
                </v-btn>
              </div>
            </div>
          </template>
        </div>

        <!-- 历史 Excel 报表 -->
        <div class="ed2k-card">
          <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-2">
            <div>
              <div class="ed2k-section-title">
                <v-icon icon="mdi-file-excel-outline" size="18" color="success" class="me-2" />
                历史 Excel 报表（共 {{ data.reports?.total || 0 }} 份）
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
              <span class="ed2k-muted-text">{{ data.reports.selected }}</span>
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
  pluginId: { type: String, default: 'Ed2kHelper' },
})
const emit = defineEmits(['switch', 'close'])

const rootRef = ref(null)
let dialogContentEl = null
let prevMaxWidth = ''
let prevWidth = ''
let pollTimer = null

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content')
  if (!el) return
  dialogContentEl = el
  prevMaxWidth = el.style.maxWidth
  prevWidth = el.style.width
  el.style.maxWidth = 'min(1360px, 95vw)'
  el.style.width = 'min(1360px, 95vw)'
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
  stats: { total_generated: 0, today_generated: 0, reports_count: 0, state_label: '空闲' },
  progress: { running: false, label: '空闲', percent: 0, updated_at: '-' },
  records: [],
  unfinished_jobs: [],
  reports: { total: 0, page: 1, pages: 1, selected: null, protected: false, items: [] },
  browser: null,
})

function showToast(msg, type = 'info') {
  toastMsg.value = msg
  toastType.value = type
}

function syncPolling(isRunning) {
  if (isRunning && !pollTimer) {
    pollTimer = setInterval(() => { void fetchDashboard(true) }, 2000)
  } else if (!isRunning && pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

async function fetchDashboard(silent = false) {
  if (!props.api?.get) return
  if (!silent) loading.value = true
  try {
    const url = silent
      ? `plugin/${props.pluginId}/dashboard?lite=1`
      : `plugin/${props.pluginId}/dashboard`
    const res = await props.api.get(url)
    if (res?.success) {
      if (silent && res.lite) {
        data.value = {
          ...data.value,
          enabled: res.enabled,
          running: res.running,
          status: res.status,
          stats: { ...data.value.stats, ...res.stats },
          progress: res.progress || data.value.progress,
          records: res.records || data.value.records,
        }
      } else {
        data.value = res
      }
      syncPolling(Boolean(res.running))
    }
  } catch (err) {
    if (!silent) showToast(`读取状态失败：${err?.message || err}`, 'error')
  } finally {
    if (!silent) loading.value = false
  }
}

async function browsePath(storage, path, page = 1) {
  const res = await props.api.post(`plugin/${props.pluginId}/browse`, { storage, path, page })
  if (res && !res.success && res.message) showToast(res.message, 'warning')
  await fetchDashboard()
}

async function generateSingle(storage, path) {
  const res = await props.api.post(`plugin/${props.pluginId}/generate`, { storage, type: 'file', path })
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning')
  await fetchDashboard()
}

async function generateBatch(storage, path) {
  const res = await props.api.post(`plugin/${props.pluginId}/generate_batch`, { storage, path })
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning')
  await fetchDashboard()
}

async function resumeJob(jobId) {
  const res = await props.api.post(`plugin/${props.pluginId}/resume`, { job_id: jobId })
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning')
  await fetchDashboard()
}

async function clearRecords() {
  const res = await props.api.post(`plugin/${props.pluginId}/clear_records`)
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning')
  await fetchDashboard()
}

async function copyLink(text) {
  try {
    await navigator.clipboard.writeText(text)
    showToast('已复制 eD2k 链接到剪贴板', 'success')
  } catch {
    showToast('复制失败，请手动复制', 'warning')
  }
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
onBeforeUnmount(() => {
  syncPolling(false)
  restoreHostDialog()
})
</script>

<style scoped>
.ed2k-page-shell {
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

.ed2k-page-shell[data-theme='dark'] {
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

.ed2k-page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-bottom: 12px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-surface);
}

.ed2k-header-brand { display: flex; align-items: center; gap: 12px; }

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

.ed2k-page-title { display: flex; align-items: center; font-size: 15px; font-weight: 600; color: var(--ed2k-text); }

.ed2k-page-body {
  height: auto;
  max-height: calc(88vh - 150px);
  overflow-y: auto;
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-surface);
}

.ed2k-stats-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }

.ed2k-stat-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-bg);
}

.ed2k-stat-card.is-purple { border-left: 3px solid #a855f7; }
.ed2k-stat-card.is-green { border-left: 3px solid var(--ed2k-accent); }
.ed2k-stat-card.is-blue { border-left: 3px solid var(--ed2k-primary); }

.ed2k-stat-label { font-size: 11.5px; color: var(--ed2k-muted); }

.ed2k-stat-val {
  margin-top: 3px;
  font-family: var(--ed2k-font-mono);
  font-variant-numeric: tabular-nums;
  font-size: 21px;
  font-weight: 700;
  color: var(--ed2k-text);
  line-height: 1.2;
}

.ed2k-stat-val.is-text { font-size: 17px; }

.ed2k-card {
  padding: 14px 16px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-bg);
}

.ed2k-table-card { padding: 0; overflow: hidden; }
.ed2k-table-card :deep(.v-table) { background: transparent !important; }
.ed2k-table-card :deep(.v-table > .v-table__wrapper > table) { width: 100%; table-layout: auto; }
.ed2k-table-card :deep(th) {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--ed2k-surface-2) !important;
  font-family: var(--ed2k-font-mono);
  font-size: 11px !important;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--ed2k-muted) !important;
}
.ed2k-table-card :deep(tbody tr:hover) { background: rgba(56, 189, 248, 0.06); }

.ed2k-col-name {
  white-space: normal;
  word-break: break-all;
  overflow-wrap: anywhere;
  min-width: 160px;
  padding-top: 8px !important;
  padding-bottom: 8px !important;
}

.ed2k-col-link { max-width: 340px; }

.ed2k-link-text {
  display: inline-block;
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--ed2k-font-mono);
  font-size: 11.5px;
  color: var(--ed2k-muted);
}

.ed2k-section-title { display: flex; align-items: center; font-size: 14px; font-weight: 600; color: var(--ed2k-text); }
.ed2k-section-desc { margin-top: 2px; font-size: 12px; color: var(--ed2k-muted); }
.ed2k-muted-text { font-size: 12px; color: var(--ed2k-muted); }

.ed2k-resume-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-surface-2);
  margin-top: 8px;
}

.ed2k-resume-info { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; font-size: 12.5px; }
.ed2k-resume-path { font-weight: 600; font-family: var(--ed2k-font-mono); overflow-wrap: anywhere; }
.ed2k-resume-rem { color: var(--ed2k-primary); font-variant-numeric: tabular-nums; }
.ed2k-click-chip { cursor: pointer; }

.ed2k-browser-box {
  border: 1px solid var(--ed2k-border);
  border-radius: 9px;
  padding: 12px;
  background: var(--ed2k-surface);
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
  font-family: var(--ed2k-font-mono);
  font-size: 12.5px;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.ed2k-entry-list { display: flex; flex-direction: column; gap: 5px; }

.ed2k-entry-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 6px 10px;
  border-radius: 7px;
  border: 1px solid transparent;
  background: var(--ed2k-surface-2);
  transition: border-color 150ms ease;
}

.ed2k-entry-row:hover { border-color: var(--ed2k-border-strong); }
.ed2k-entry-name { display: flex; align-items: center; min-width: 0; font-size: 12.5px; overflow-wrap: anywhere; }
.ed2k-entry-name.is-dir { cursor: pointer; color: var(--ed2k-primary); }
.ed2k-empty { padding: 20px 12px; text-align: center; font-size: 13px; color: var(--ed2k-muted); }

.ed2k-page-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  margin-top: 12px;
  border-radius: 10px;
  border: 1px solid var(--ed2k-border);
  background: var(--ed2k-surface);
}

@media (prefers-reduced-motion: reduce) {
  .ed2k-page-shell * { transition: none !important; }
}

@media (max-width: 760px) {
  .ed2k-page-shell { padding: 10px 12px; }
  .ed2k-stats-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
