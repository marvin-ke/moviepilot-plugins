<template>
  <div class="ptka-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="ptka-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ptka-header-bar">
        <div class="ptka-header-brand">
          <div class="ptka-brand-badge">PT</div>
          <div>
            <div class="ptka-eyebrow">PT KEEP-ALIVE · DASHBOARD</div>
            <div class="ptka-header-title">
              PT站保活提醒
              <v-chip
                v-if="stats.overdue > 0"
                size="x-small"
                color="error"
                variant="tonal"
                class="ms-2"
              >
                {{ stats.overdue }} 逾期
              </v-chip>
              <v-chip
                v-if="stats.warning > 0"
                size="x-small"
                color="warning"
                variant="tonal"
                class="ms-1"
              >
                {{ stats.warning }} 临期
              </v-chip>
              <v-chip
                v-if="stats.overdue === 0 && stats.warning === 0"
                size="x-small"
                color="success"
                variant="tonal"
                class="ms-2"
              >
                全部安全
              </v-chip>
            </div>
          </div>
        </div>
        <div class="d-flex align-center ga-1">
          <v-btn
            icon="mdi-refresh"
            size="small"
            variant="text"
            :loading="loading"
            aria-label="刷新"
            @click="loadStatus"
          />
          <v-btn
            icon="mdi-close"
            size="small"
            variant="text"
            aria-label="关闭"
            @click="emit('close')"
          />
        </div>
      </div>

      <div class="ptka-main-pane">
        <v-alert
          v-if="toast.msg"
          :type="toast.type"
          variant="tonal"
          density="compact"
          closable
          class="mb-3"
          @click:close="toast.msg = ''"
        >
          {{ toast.msg }}
        </v-alert>

        <!-- 汇总卡片与快捷操作 -->
        <div class="ptka-card mb-3">
          <div class="ptka-stats-row mb-3">
            <div class="ptka-stat-item">
              <span class="ptka-stat-label">监控站点</span>
              <strong class="ptka-stat-value">{{ stats.total }}</strong>
            </div>
            <div class="ptka-stat-item is-error">
              <span class="ptka-stat-label">已逾期 / 今日到期</span>
              <strong class="ptka-stat-value">{{ stats.overdue }}</strong>
            </div>
            <div class="ptka-stat-item is-warning">
              <span class="ptka-stat-label">临期提醒（≤{{ config.remind_before_days }}天）</span>
              <strong class="ptka-stat-value">{{ stats.warning }}</strong>
            </div>
            <div class="ptka-stat-item is-success">
              <span class="ptka-stat-label">安全</span>
              <strong class="ptka-stat-value">{{ stats.safe }}</strong>
            </div>
          </div>

          <div class="d-flex align-center justify-space-between flex-wrap ga-2">
            <div class="ptka-meta-text">
              最近巡检：{{ lastCheck || '尚未巡检' }} · 默认周期 {{ config.default_keepalive_days }} 天
            </div>
            <div class="d-flex align-center flex-wrap ga-2">
              <v-btn
                size="small"
                color="primary"
                variant="elevated"
                prepend-icon="mdi-bell-check-outline"
                :loading="busyAction === 'check'"
                @click="runCheckNow"
              >
                立即检查提醒
              </v-btn>
              <v-btn
                size="small"
                color="info"
                variant="tonal"
                prepend-icon="mdi-sync"
                :loading="busyAction === 'sync'"
                @click="syncMpSites"
              >
                同步 MP 站点
              </v-btn>
              <v-btn
                size="small"
                color="success"
                variant="tonal"
                prepend-icon="mdi-check-all"
                :loading="busyAction === 'checkin_all'"
                @click="checkinAll"
              >
                全部已登录
              </v-btn>
              <v-btn
                size="small"
                color="secondary"
                variant="tonal"
                prepend-icon="mdi-plus"
                @click="showAddForm = !showAddForm"
              >
                添加站点
              </v-btn>
              <v-btn
                size="small"
                variant="outlined"
                prepend-icon="mdi-cog-outline"
                @click="emit('switch')"
              >
                插件设置
              </v-btn>
            </div>
          </div>
        </div>

        <!-- 添加自定义站点折叠表单 -->
        <div v-if="showAddForm" class="ptka-card mb-3">
          <div class="ptka-section-title mb-3">添加自定义 PT 站点</div>
          <div class="ptka-grid-4 mb-3">
            <v-text-field
              v-model="newSite.name"
              label="站点名称"
              placeholder="例如：HDHome"
              variant="outlined"
              density="compact"
              hide-details
            />
            <v-text-field
              v-model="newSite.url"
              label="站点网址"
              placeholder="https://..."
              variant="outlined"
              density="compact"
              hide-details
            />
            <v-text-field
              v-model.number="newSite.keepalive_days"
              type="number"
              min="1"
              max="3650"
              label="保活周期（天）"
              variant="outlined"
              density="compact"
              hide-details
            />
            <v-text-field
              v-model="newSite.last_login_date"
              type="date"
              label="上次登录日期"
              variant="outlined"
              density="compact"
              hide-details
            />
          </div>
          <div class="d-flex justify-end ga-2">
            <v-btn size="small" variant="text" @click="showAddForm = false">取消</v-btn>
            <v-btn
              size="small"
              color="primary"
              variant="elevated"
              :loading="busyAction === 'add'"
              @click="addCustomSite"
            >
              确认添加
            </v-btn>
          </div>
        </div>

        <!-- 站点保活列表 -->
        <div v-if="sites.length === 0" class="ptka-card text-center py-8">
          <div class="text-body-1 mb-2">暂无监控站点</div>
          <div class="ptka-meta-text mb-3">点击上方「同步 MP 站点」一键导入，或「添加站点」手动录入。</div>
        </div>

        <div v-else class="ptka-site-list">
          <div
            v-for="site in sites"
            :key="site.key"
            class="ptka-site-card"
            :class="`status-${site.status}`"
          >
            <div class="ptka-site-main">
              <div class="ptka-site-info">
                <div class="d-flex align-center flex-wrap ga-2 mb-1">
                  <span class="ptka-site-name">{{ site.name }}</span>
                  <v-chip size="x-small" variant="outlined" color="info">
                    {{ site.source === 'mp' ? 'MP' : '自定义' }}
                  </v-chip>
                  <v-chip size="x-small" :color="statusColor(site.status)" variant="tonal">
                    {{ statusBadgeText(site) }}
                  </v-chip>
                </div>
                <div class="ptka-meta-text">
                  <a
                    v-if="site.url"
                    :href="site.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="ptka-link"
                  >
                    {{ site.domain || site.url }}
                  </a>
                  <span v-else>{{ site.domain || '未填写网址' }}</span>
                  · 上次登录：{{ site.last_login_date }}
                  · 已过 {{ site.days_elapsed }} / {{ site.keepalive_days }} 天
                  <span v-if="site.note"> · {{ site.note }}</span>
                </div>
              </div>

              <div class="ptka-site-actions">
                <v-btn
                  size="small"
                  color="success"
                  variant="tonal"
                  prepend-icon="mdi-check"
                  :loading="busyAction === `checkin:${site.key}`"
                  @click="checkinOne(site.key)"
                >
                  刚登录
                </v-btn>
                <v-btn
                  size="small"
                  variant="text"
                  icon="mdi-pencil-outline"
                  aria-label="编辑"
                  @click="toggleEdit(site)"
                />
                <v-btn
                  size="small"
                  variant="text"
                  color="error"
                  icon="mdi-delete-outline"
                  aria-label="删除"
                  @click="deleteSite(site)"
                />
              </div>
            </div>

            <v-progress-linear
              :model-value="site.progress"
              :color="statusColor(site.status)"
              height="5"
              rounded
              class="mt-2"
            />

            <!-- 内联编辑区 -->
            <div v-if="editingKey === site.key" class="ptka-edit-box mt-3">
              <div class="ptka-grid-4 mb-2">
                <v-text-field
                  v-model.number="editDraft.keepalive_days"
                  type="number"
                  min="1"
                  max="3650"
                  label="保活周期（天）"
                  variant="outlined"
                  density="compact"
                  hide-details
                />
                <v-text-field
                  v-model="editDraft.last_login_date"
                  type="date"
                  label="上次登录日期"
                  variant="outlined"
                  density="compact"
                  hide-details
                />
                <v-text-field
                  v-model="editDraft.note"
                  label="备注"
                  placeholder="如：需网页登录"
                  variant="outlined"
                  density="compact"
                  hide-details
                />
                <div class="d-flex align-center justify-space-between px-2">
                  <span class="text-caption">参与保活监控</span>
                  <v-switch v-model="editDraft.enabled" color="primary" hide-details density="compact" />
                </div>
              </div>
              <div class="d-flex justify-end ga-2">
                <v-btn size="x-small" variant="text" @click="editingKey = ''">取消</v-btn>
                <v-btn
                  size="x-small"
                  color="primary"
                  variant="elevated"
                  :loading="busyAction === `save:${site.key}`"
                  @click="saveEdit(site.key)"
                >
                  保存修改
                </v-btn>
              </div>
            </div>
          </div>
        </div>
      </div>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'

const props = defineProps({
  api: { type: Object, required: true },
})

const emit = defineEmits(['close', 'switch'])

const loading = ref(false)
const busyAction = ref('')
const showAddForm = ref(false)
const editingKey = ref('')
const lastCheck = ref('')

const toast = reactive({ type: 'success', msg: '' })
const config = reactive({
  default_keepalive_days: 30,
  remind_before_days: 5,
})
const stats = reactive({
  total: 0,
  overdue: 0,
  warning: 0,
  safe: 0,
  disabled: 0,
})
const sites = ref([])

const todayStr = () => new Date().toISOString().slice(0, 10)

const newSite = reactive({
  name: '',
  url: '',
  keepalive_days: 30,
  last_login_date: todayStr(),
})

const editDraft = reactive({
  keepalive_days: 30,
  last_login_date: todayStr(),
  enabled: true,
  note: '',
})

function applyPayload(data) {
  if (!data) return
  Object.assign(config, data.config || {})
  Object.assign(stats, data.stats || {})
  sites.value = Array.isArray(data.sites) ? data.sites : []
  lastCheck.value = data.last_check || ''
  newSite.keepalive_days = config.default_keepalive_days || 30
}

function showToast(ok, msg) {
  toast.type = ok ? 'success' : 'error'
  toast.msg = msg || ''
}

async function loadStatus() {
  loading.value = true
  try {
    const res = await props.api.get('plugin/PTKeepAlive/status')
    if (res?.success) applyPayload(res.data)
  } catch (err) {
    showToast(false, `加载失败: ${err?.message || err}`)
  } finally {
    loading.value = false
  }
}

async function syncMpSites() {
  busyAction.value = 'sync'
  try {
    const res = await props.api.post('plugin/PTKeepAlive/sync_sites')
    if (res?.success) applyPayload(res.data)
    showToast(Boolean(res?.success), res?.message || '同步完成')
  } finally {
    busyAction.value = ''
  }
}

async function runCheckNow() {
  busyAction.value = 'check'
  try {
    const res = await props.api.post('plugin/PTKeepAlive/check_now')
    if (res?.success) applyPayload(res.data)
    showToast(Boolean(res?.success), res?.message || '检查完成')
  } finally {
    busyAction.value = ''
  }
}

async function checkinOne(key) {
  busyAction.value = `checkin:${key}`
  try {
    const res = await props.api.post('plugin/PTKeepAlive/checkin', { key })
    if (res?.success) applyPayload(res.data)
    showToast(Boolean(res?.success), res?.message)
  } finally {
    busyAction.value = ''
  }
}

async function checkinAll() {
  busyAction.value = 'checkin_all'
  try {
    const res = await props.api.post('plugin/PTKeepAlive/checkin', { all: true })
    if (res?.success) applyPayload(res.data)
    showToast(Boolean(res?.success), res?.message)
  } finally {
    busyAction.value = ''
  }
}

async function addCustomSite() {
  if (!newSite.name.trim()) {
    showToast(false, '请填写站点名称')
    return
  }
  busyAction.value = 'add'
  try {
    const res = await props.api.post('plugin/PTKeepAlive/add_site', { ...newSite })
    if (res?.success) {
      applyPayload(res.data)
      newSite.name = ''
      newSite.url = ''
      newSite.last_login_date = todayStr()
      showAddForm.value = false
    }
    showToast(Boolean(res?.success), res?.message)
  } finally {
    busyAction.value = ''
  }
}

function toggleEdit(site) {
  if (editingKey.value === site.key) {
    editingKey.value = ''
    return
  }
  editingKey.value = site.key
  editDraft.keepalive_days = site.keepalive_days
  editDraft.last_login_date = site.last_login_date
  editDraft.enabled = Boolean(site.enabled)
  editDraft.note = site.note || ''
}

async function saveEdit(key) {
  busyAction.value = `save:${key}`
  try {
    const res = await props.api.post('plugin/PTKeepAlive/update_site', {
      key,
      ...editDraft,
    })
    if (res?.success) {
      applyPayload(res.data)
      editingKey.value = ''
    }
    showToast(Boolean(res?.success), res?.message)
  } finally {
    busyAction.value = ''
  }
}

async function deleteSite(site) {
  busyAction.value = `del:${site.key}`
  try {
    const res = await props.api.post('plugin/PTKeepAlive/delete_site', { key: site.key })
    if (res?.success) applyPayload(res.data)
    showToast(Boolean(res?.success), res?.message)
  } finally {
    busyAction.value = ''
  }
}

function statusColor(status) {
  if (status === 'overdue') return 'error'
  if (status === 'warning') return 'warning'
  if (status === 'safe') return 'success'
  return 'grey'
}

function statusBadgeText(site) {
  if (site.status === 'disabled') return '已停用'
  if (site.days_remaining < 0) return `已逾期 ${Math.abs(site.days_remaining)} 天`
  if (site.days_remaining === 0) return '今日到期'
  return `还剩 ${site.days_remaining} 天`
}

onMounted(loadStatus)
</script>

<style scoped>
.ptka-shell,
.ptka-theme-provider {
  background: radial-gradient(circle at top right, rgba(34, 211, 238, 0.12), transparent 38%),
    radial-gradient(circle at bottom left, rgba(168, 85, 247, 0.14), transparent 42%),
    #0b1021;
  color: #e2e8f0;
  border-radius: 14px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  width: 100%;
  box-sizing: border-box;
}

.ptka-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px;
  background: rgba(15, 23, 42, 0.88);
  border-bottom: 1px solid rgba(56, 189, 248, 0.18);
}

.ptka-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ptka-brand-badge {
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
}

.ptka-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 1.2px;
  color: #22d3ee;
}

.ptka-header-title {
  font-size: 16px;
  font-weight: 700;
  color: #f8fafc;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
}

.ptka-main-pane {
  padding: 16px 18px;
  overflow-y: auto;
  max-height: 78vh;
}

.ptka-card {
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 12px;
  padding: 14px 16px;
  backdrop-filter: blur(10px);
}

.ptka-section-title {
  font-size: 14px;
  font-weight: 700;
  color: #f1f5f9;
}

.ptka-stats-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 10px;
}

.ptka-stat-item {
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(30, 41, 59, 0.52);
  border: 1px solid rgba(148, 163, 184, 0.12);
}

.ptka-stat-item.is-error {
  border-color: rgba(248, 113, 113, 0.35);
}

.ptka-stat-item.is-warning {
  border-color: rgba(251, 191, 36, 0.35);
}

.ptka-stat-item.is-success {
  border-color: rgba(52, 211, 153, 0.32);
}

.ptka-stat-label {
  display: block;
  font-size: 11px;
  color: #94a3b8;
}

.ptka-stat-value {
  display: block;
  font-size: 20px;
  font-weight: 800;
  color: #f8fafc;
  margin-top: 2px;
}

.ptka-meta-text {
  font-size: 12px;
  color: #94a3b8;
}

.ptka-link {
  color: #38bdf8;
  text-decoration: none;
}

.ptka-link:hover {
  text-decoration: underline;
}

.ptka-grid-4 {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
}

.ptka-site-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ptka-site-card {
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 12px;
  padding: 12px 14px;
}

.ptka-site-card.status-overdue {
  border-color: rgba(248, 113, 113, 0.45);
}

.ptka-site-card.status-warning {
  border-color: rgba(251, 191, 36, 0.4);
}

.ptka-site-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}

.ptka-site-info {
  min-width: 220px;
  flex: 1;
}

.ptka-site-name {
  font-size: 14px;
  font-weight: 700;
  color: #f8fafc;
}

.ptka-site-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.ptka-edit-box {
  padding-top: 10px;
  border-top: 1px dashed rgba(148, 163, 184, 0.2);
}
</style>
