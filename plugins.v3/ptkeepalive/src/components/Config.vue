<template>
  <div class="ptka-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="ptka-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ptka-header-bar">
        <div class="ptka-header-brand">
          <div class="ptka-brand-badge">PT</div>
          <div>
            <div class="ptka-eyebrow">PT KEEP-ALIVE · CONFIG</div>
            <div class="ptka-header-title">PT站保活提醒 - 插件配置</div>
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

        <!-- 基础与周期设置 -->
        <div class="ptka-card mb-3">
          <div class="ptka-section-title mb-3">基础设置与保活周期</div>
          <div class="ptka-grid-2 mb-3">
            <div class="ptka-switch-box">
              <div>
                <strong>启用插件</strong>
                <span>开启后按定时计划自动巡检 PT 站保活状态</span>
              </div>
              <v-switch v-model="draft.enabled" color="primary" hide-details />
            </div>
            <div class="ptka-switch-box">
              <div>
                <strong>自动同步 MP 站点</strong>
                <span>巡检或打开面板时自动导入 MoviePilot 已启用站点</span>
              </div>
              <v-switch v-model="draft.auto_sync_sites" color="primary" hide-details />
            </div>
          </div>

          <div class="ptka-grid-3 mb-3">
            <v-text-field
              v-model="draft.cron"
              label="巡检定时 Cron"
              placeholder="0 9 * * *"
              hint="默认每天 09:00 检查一次"
              persistent-hint
              variant="outlined"
              density="compact"
            />
            <v-text-field
              v-model.number="draft.default_keepalive_days"
              type="number"
              min="1"
              max="3650"
              label="默认保活周期（天）"
              hint="新站点默认多少天内需登录一次"
              persistent-hint
              variant="outlined"
              density="compact"
            />
            <v-text-field
              v-model.number="draft.remind_before_days"
              type="number"
              min="0"
              max="365"
              label="提前提醒天数（天）"
              hint="距离到期还剩多少天开始提醒"
              persistent-hint
              variant="outlined"
              density="compact"
            />
          </div>

          <div class="ptka-switch-box">
            <div>
              <strong>仅在有临期或逾期站点时推送提醒</strong>
              <span>开启后全部站点均安全时不打扰；关闭则每次巡检都推送汇总</span>
            </div>
            <v-switch v-model="draft.only_notify_when_due" color="primary" hide-details />
          </div>
        </div>

        <!-- 通知通道配置 -->
        <div class="ptka-card">
          <div class="d-flex justify-space-between align-center flex-wrap ga-2 mb-3">
            <div class="ptka-section-title">提醒通知配置</div>
            <v-btn
              size="small"
              color="secondary"
              variant="tonal"
              prepend-icon="mdi-bell-ring-outline"
              :loading="testing"
              @click="sendTestNotify"
            >
              发送测试通知
            </v-btn>
          </div>

          <div class="ptka-switch-box mb-3">
            <div>
              <strong>启用消息提醒</strong>
              <span>优先使用下方独立 TG Bot 推送，未填时回退 MoviePilot 系统通知</span>
            </div>
            <v-switch v-model="draft.notify" color="primary" hide-details />
          </div>

          <div class="ptka-grid-2 mb-3">
            <v-text-field
              v-model="draft.tg_bot_token"
              :type="showToken ? 'text' : 'password'"
              label="TG Bot Token（可选）"
              placeholder="123456789:AA..."
              variant="outlined"
              density="compact"
              hide-details
              :append-inner-icon="showToken ? 'mdi-eye-off-outline' : 'mdi-eye-outline'"
              @click:append-inner="showToken = !showToken"
            />
            <v-text-field
              v-model="draft.tg_chat_id"
              label="TG Chat ID（可选）"
              placeholder="例如 123456789 或 -100..."
              variant="outlined"
              density="compact"
              hide-details
            />
          </div>

          <v-text-field
            v-model="draft.tg_api_base"
            label="TG Bot API 地址（可选）"
            placeholder="https://api.telegram.org"
            hint="如需反代可填写自定义地址，留空默认官方地址"
            persistent-hint
            variant="outlined"
            density="compact"
          />
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="ptka-footer-bar">
        <v-btn
          variant="tonal"
          color="secondary"
          prepend-icon="mdi-view-dashboard-outline"
          @click="emit('switch')"
        >
          保活看板
        </v-btn>
        <div class="d-flex align-center ga-2">
          <v-btn variant="text" @click="emit('close')">取消</v-btn>
          <v-btn color="primary" variant="elevated" prepend-icon="mdi-content-save-outline" @click="saveConfig">
            保存配置
          </v-btn>
        </div>
      </div>
    </v-theme-provider>
  </div>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'

const props = defineProps({
  api: { type: Object, required: true },
  initialConfig: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['close', 'save', 'switch'])

const showToken = ref(false)
const testing = ref(false)
const toast = reactive({ type: 'success', msg: '' })

const draft = reactive({
  enabled: false,
  cron: '0 9 * * *',
  default_keepalive_days: 30,
  remind_before_days: 5,
  only_notify_when_due: true,
  auto_sync_sites: true,
  notify: true,
  tg_bot_token: '',
  tg_chat_id: '',
  tg_api_base: 'https://api.telegram.org',
})

function applyInitial(cfg) {
  if (!cfg || typeof cfg !== 'object') return
  draft.enabled = Boolean(cfg.enabled ?? false)
  draft.cron = String(cfg.cron || '0 9 * * *')
  draft.default_keepalive_days = Number(cfg.default_keepalive_days || 30)
  draft.remind_before_days = Number(cfg.remind_before_days ?? 5)
  draft.only_notify_when_due = Boolean(cfg.only_notify_when_due ?? true)
  draft.auto_sync_sites = Boolean(cfg.auto_sync_sites ?? true)
  draft.notify = Boolean(cfg.notify ?? true)
  draft.tg_bot_token = String(cfg.tg_bot_token || '')
  draft.tg_chat_id = String(cfg.tg_chat_id || '')
  draft.tg_api_base = String(cfg.tg_api_base || 'https://api.telegram.org')
}

watch(() => props.initialConfig, applyInitial, { immediate: true, deep: true })

function saveConfig() {
  emit('save', {
    enabled: Boolean(draft.enabled),
    cron: String(draft.cron || '0 9 * * *').trim() || '0 9 * * *',
    default_keepalive_days: Math.max(1, Number(draft.default_keepalive_days || 30)),
    remind_before_days: Math.max(0, Number(draft.remind_before_days ?? 5)),
    only_notify_when_due: Boolean(draft.only_notify_when_due),
    auto_sync_sites: Boolean(draft.auto_sync_sites),
    notify: Boolean(draft.notify),
    tg_bot_token: String(draft.tg_bot_token || '').trim(),
    tg_chat_id: String(draft.tg_chat_id || '').trim(),
    tg_api_base: String(draft.tg_api_base || 'https://api.telegram.org').trim(),
  })
}

async function sendTestNotify() {
  testing.value = true
  toast.msg = ''
  try {
    const res = await props.api.post('plugin/PTKeepAlive/test_notify')
    toast.type = res?.success ? 'success' : 'error'
    toast.msg = res?.message || (res?.success ? '测试通知已发送' : '测试通知发送失败')
  } catch (err) {
    toast.type = 'error'
    toast.msg = `请求失败: ${err?.message || err}`
  } finally {
    testing.value = false
  }
}
</script>

<style scoped>
.ptka-shell {
  --ptka-bg: #f8fafc;
  --ptka-surface: #ffffff;
  --ptka-surface-2: #f1f5f9;
  --ptka-border: #e2e8f0;
  --ptka-border-strong: #cbd5e1;
  --ptka-text: #0f172a;
  --ptka-muted: #475569;
  --ptka-primary: #0284c7;
  --ptka-accent: #16a34a;
  --ptka-font-sans: 'IBM Plex Sans', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', system-ui, -apple-system, sans-serif;
  --ptka-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  background: var(--ptka-bg);
  color: var(--ptka-text);
  font-family: var(--ptka-font-sans);
  border: 1px solid var(--ptka-border);
  border-radius: 14px;
  padding: 16px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  width: 100%;
  box-sizing: border-box;
}

.ptka-shell[data-theme='dark'] {
  --ptka-bg: #0f172a;
  --ptka-surface: #1b2336;
  --ptka-surface-2: #243047;
  --ptka-border: #2e3b55;
  --ptka-border-strong: #475569;
  --ptka-text: #f8fafc;
  --ptka-muted: #94a3b8;
  --ptka-primary: #38bdf8;
  --ptka-accent: #22c55e;
}

.ptka-theme-provider { background: transparent; width: 100%; }

.ptka-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  margin-bottom: 12px;
  border-radius: 10px;
  background: var(--ptka-surface);
  border: 1px solid var(--ptka-border);
}

.ptka-header-brand { display: flex; align-items: center; gap: 12px; }

.ptka-brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--ptka-font-mono);
  font-weight: 700;
  font-size: 12px;
  color: var(--ptka-accent);
  background: var(--ptka-surface-2);
  border: 1px solid var(--ptka-border-strong);
}

.ptka-eyebrow {
  font-family: var(--ptka-font-mono);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.09em;
  color: var(--ptka-muted);
}

.ptka-header-title { font-size: 15px; font-weight: 600; color: var(--ptka-text); }

.ptka-main-pane {
  padding: 14px;
  border-radius: 10px;
  border: 1px solid var(--ptka-border);
  background: var(--ptka-surface);
  overflow-y: auto;
  max-height: 74vh;
}

.ptka-card {
  background: var(--ptka-bg);
  border: 1px solid var(--ptka-border);
  border-radius: 10px;
  padding: 14px 16px;
}

.ptka-section-title { font-size: 14px; font-weight: 600; color: var(--ptka-text); }

.ptka-switch-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--ptka-surface-2);
  border: 1px solid var(--ptka-border);
}

.ptka-switch-box strong { display: block; font-size: 13px; color: var(--ptka-text); }
.ptka-switch-box span { display: block; font-size: 11.5px; color: var(--ptka-muted); margin-top: 2px; }

.ptka-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }
.ptka-grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }

.ptka-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 12px;
  padding: 10px 16px;
  border-radius: 10px;
  background: var(--ptka-surface);
  border: 1px solid var(--ptka-border);
}

@media (prefers-reduced-motion: reduce) {
  .ptka-shell * { transition: none !important; }
}
</style>
