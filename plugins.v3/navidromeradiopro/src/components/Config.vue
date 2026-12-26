<template>
  <div class="ndrp-shell" data-theme="dark">
    <v-theme-provider theme="dark" class="ndrp-theme-provider">
      <!-- 顶部标题栏 -->
      <div class="ndrp-header-bar">
        <div class="ndrp-header-brand">
          <div class="ndrp-brand-badge">FM</div>
          <div>
            <div class="ndrp-eyebrow">NAVIDROME RADIO PRO · CONFIG</div>
            <div class="ndrp-header-title">Navidrome电台源Pro - 插件配置</div>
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
      <div class="ndrp-main-pane">
        <div class="ndrp-card mb-3">
          <div class="ndrp-section-title mb-3">基础设置与定时周期</div>
          <div class="ndrp-switch-box mb-3">
            <div>
              <strong>启用插件</strong>
              <span>开启后按 Cron 定时同步公开电台到 Navidrome</span>
            </div>
            <v-switch v-model="draft.enabled" color="primary" hide-details />
          </div>

          <div class="ndrp-grid-2">
            <v-select
              v-model="draft.navidrome_server"
              :items="serverOptions"
              item-title="title"
              item-value="value"
              label="Navidrome 服务器（必选）"
              placeholder="从 MP 媒体服务器中选择"
              variant="outlined"
              density="compact"
              hide-details
            />
            <v-text-field
              v-model="draft.cron"
              label="定时同步 Cron"
              placeholder="0 3 * * *"
              hint="默认每天凌晨 03:00 执行"
              persistent-hint
              variant="outlined"
              density="compact"
            />
          </div>
        </div>

        <div class="ndrp-card mb-3">
          <div class="ndrp-section-title mb-3">电台源与管理员凭据</div>
          <v-select
            v-model="draft.enable_sources"
            :items="sourceOptions"
            item-title="title"
            item-value="value"
            label="启用的电台源（必选，可多选）"
            multiple
            chips
            closable-chips
            variant="outlined"
            density="compact"
            class="mb-3"
          />

          <div class="ndrp-grid-2">
            <v-text-field
              v-model="draft.navidrome_username"
              label="Navidrome 管理员用户（可选）"
              placeholder="留空则沿用 MP 媒体服务器账号"
              variant="outlined"
              density="compact"
              hide-details
            />
            <v-text-field
              v-model="draft.navidrome_password"
              :type="showPwd ? 'text' : 'password'"
              label="Navidrome 密码（可选）"
              placeholder="填写上方用户名时必填"
              variant="outlined"
              density="compact"
              hide-details
              :append-inner-icon="showPwd ? 'mdi-eye-off-outline' : 'mdi-eye-outline'"
              @click:append-inner="showPwd = !showPwd"
            />
          </div>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="ndrp-footer-bar">
        <v-btn
          variant="tonal"
          color="secondary"
          prepend-icon="mdi-radio-tower"
          @click="emit('switch')"
        >
          电台看板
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
import { onMounted, reactive, ref, watch } from 'vue'

const props = defineProps({
  api: { type: Object, required: true },
  initialConfig: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['close', 'save', 'switch'])

const showPwd = ref(false)
const serverOptions = ref([])
const sourceOptions = ref([
  { title: '央广网', value: 'cnr' },
  { title: '云听', value: 'radiocn' },
  { title: '喜马拉雅', value: 'xmly' },
])

const draft = reactive({
  enabled: false,
  navidrome_server: '',
  navidrome_username: '',
  navidrome_password: '',
  cron: '0 3 * * *',
  enable_sources: [],
})

function applyInitial(cfg) {
  if (!cfg || typeof cfg !== 'object') return
  draft.enabled = Boolean(cfg.enabled ?? false)
  draft.navidrome_server = String(cfg.navidrome_server || '')
  draft.navidrome_username = String(cfg.navidrome_username || '')
  draft.navidrome_password = String(cfg.navidrome_password || '')
  draft.cron = String(cfg.cron || '0 3 * * *')
  draft.enable_sources = Array.isArray(cfg.enable_sources) ? [...cfg.enable_sources] : []
}

watch(() => props.initialConfig, applyInitial, { immediate: true, deep: true })

async function loadOptions() {
  try {
    const res = await props.api.get('plugin/NavidromeRadioPro/status')
    if (res?.success && res.data) {
      if (Array.isArray(res.data.servers)) serverOptions.value = res.data.servers
      if (Array.isArray(res.data.sources) && res.data.sources.length) {
        sourceOptions.value = res.data.sources
      }
    }
  } catch (_) {
    // 忽略加载失败，保留默认选项
  }
}

function saveConfig() {
  emit('save', {
    enabled: Boolean(draft.enabled),
    navidrome_server: String(draft.navidrome_server || '').trim(),
    navidrome_username: String(draft.navidrome_username || '').trim(),
    navidrome_password: String(draft.navidrome_password || ''),
    cron: String(draft.cron || '0 3 * * *').trim() || '0 3 * * *',
    enable_sources: Array.isArray(draft.enable_sources) ? [...draft.enable_sources] : [],
  })
}

onMounted(loadOptions)
</script>

<style scoped>
.ndrp-shell,
.ndrp-theme-provider {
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

.ndrp-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px;
  background: rgba(15, 23, 42, 0.88);
  border-bottom: 1px solid rgba(56, 189, 248, 0.18);
}

.ndrp-header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ndrp-brand-badge {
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

.ndrp-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 1.2px;
  color: #22d3ee;
}

.ndrp-header-title {
  font-size: 16px;
  font-weight: 700;
  color: #f8fafc;
}

.ndrp-main-pane {
  padding: 16px 18px;
  overflow-y: auto;
  max-height: 74vh;
}

.ndrp-card {
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 12px;
  padding: 14px 16px;
  backdrop-filter: blur(10px);
}

.ndrp-section-title {
  font-size: 14px;
  font-weight: 700;
  color: #f1f5f9;
}

.ndrp-switch-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(30, 41, 59, 0.52);
  border: 1px solid rgba(148, 163, 184, 0.12);
}

.ndrp-switch-box strong {
  display: block;
  font-size: 13px;
  color: #f1f5f9;
}

.ndrp-switch-box span {
  display: block;
  font-size: 11px;
  color: #94a3b8;
  margin-top: 2px;
}

.ndrp-grid-2 {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
}

.ndrp-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 12px 18px;
  background: rgba(15, 23, 42, 0.9);
  border-top: 1px solid rgba(56, 189, 248, 0.16);
}
</style>
