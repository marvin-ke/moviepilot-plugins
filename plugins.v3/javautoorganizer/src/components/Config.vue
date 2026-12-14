<template>
  <div ref="rootRef" class="jav-config-shell">
    <!-- 顶部标题栏 -->
    <div class="jav-header-bar">
      <div class="jav-header-title">
        <v-icon icon="mdi-movie-open-cog-outline" size="20" color="primary" />
        <span>番号刮削与整理 - 插件配置</span>
      </div>
      <div class="d-flex align-center ga-2">
        <v-btn
          size="small"
          color="info"
          variant="tonal"
          prepend-icon="mdi-database-eye-outline"
          @click="emit('switch')"
        >
          查看数据
        </v-btn>
        <v-btn
          icon="mdi-close"
          size="small"
          variant="text"
          aria-label="关闭"
          @click="emit('close')"
        />
      </div>
    </div>

    <div v-if="loading" class="d-flex align-center justify-center py-12">
      <v-progress-circular indeterminate color="primary" size="28" class="me-3" />
      <span class="text-body-2 text-medium-emphasis">正在加载配置界面…</span>
    </div>

    <v-alert v-else-if="loadError" type="error" variant="tonal" class="mb-4">
      {{ loadError }}
    </v-alert>

    <div v-else class="jav-split-layout">
      <!-- 左侧窄竖向菜单 -->
      <aside class="jav-side-nav">
        <button
          v-for="tab in navTabs"
          :key="tab.value"
          type="button"
          class="jav-nav-item"
          :class="{ 'is-active': activeTab === tab.value }"
          @click="activeTab = tab.value"
        >
          <v-icon :icon="tab.icon" size="18" class="jav-nav-icon" />
          <span class="jav-nav-text">{{ tab.title }}</span>
        </button>
      </aside>

      <!-- 右侧内容区（保持原有宽敞宽度） -->
      <div class="jav-main-pane">
        <div class="jav-main-scroll">
          <template v-for="(node, idx) in activeNodes" :key="`${activeTab}-${idx}`">
            <SchemaNode :node="node" :form="form" />
          </template>
        </div>
      </div>
    </div>

    <!-- 底部操作栏 -->
    <div class="jav-footer-bar">
      <v-btn
        color="info"
        variant="tonal"
        prepend-icon="mdi-database-eye-outline"
        @click="emit('switch')"
      >
        查看数据
      </v-btn>

      <div class="d-flex align-center ga-3">
        <v-btn variant="text" @click="emit('close')">
          取消
        </v-btn>
        <v-btn
          color="primary"
          variant="elevated"
          prepend-icon="mdi-content-save"
          :loading="saving"
          :disabled="loading || Boolean(loadError)"
          @click="saveConfig"
        >
          保存
        </v-btn>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import SchemaNode from './SchemaNode.vue'

const props = defineProps({
  api: {
    type: Object,
    required: true,
  },
  initialConfig: {
    type: Object,
    default: () => ({}),
  },
})

const emit = defineEmits(['save', 'close', 'switch'])

const rootRef = ref(null)
const loading = ref(true)
const saving = ref(false)
const loadError = ref('')
const navTabs = ref([])
const tabsMap = ref({})
const activeTab = ref('base_tab')
const form = reactive({})

let dialogContentEl = null
let prevMaxWidth = ''
let prevWidth = ''

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content')
  if (!el) return
  dialogContentEl = el
  prevMaxWidth = el.style.maxWidth
  prevWidth = el.style.width
  el.style.maxWidth = '1100px'
  el.style.width = 'min(1100px, 96vw)'
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth
  dialogContentEl.style.width = prevWidth
  dialogContentEl = null
}

function applyMergedConfig(defaults = {}, serverConfig = {}, initial = {}) {
  const merged = {
    ...(defaults || {}),
    ...(serverConfig || {}),
    ...(initial || {}),
  }
  for (const key of Object.keys(form)) {
    delete form[key]
  }
  Object.assign(form, merged)
}

async function fetchSchema() {
  loading.value = true
  loadError.value = ''
  try {
    const res = await props.api.get('plugin/JavAutoOrganizer/form_schema')
    if (!res?.success) {
      throw new Error(res?.message || '读取表单结构失败')
    }
    navTabs.value = Array.isArray(res.nav_tabs) ? res.nav_tabs : []
    tabsMap.value = res.tabs || {}
    if (navTabs.value.length && !tabsMap.value[activeTab.value]) {
      activeTab.value = navTabs.value[0].value
    }
    applyMergedConfig(res.defaults, res.config, props.initialConfig)
  } catch (err) {
    loadError.value = err?.message || '加载插件配置失败，请检查日志。'
  } finally {
    loading.value = false
  }
}

const activeNodes = computed(() => tabsMap.value[activeTab.value] || [])

watch(
  () => props.initialConfig,
  (val) => {
    if (val && typeof val === 'object') {
      Object.assign(form, val)
    }
  },
  { deep: true },
)

function saveConfig() {
  saving.value = true
  try {
    const payload = { ...form }
    emit('save', payload)
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  expandHostDialog()
  void fetchSchema()
})

onBeforeUnmount(() => {
  restoreHostDialog()
})
</script>

<style scoped>
.jav-config-shell {
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px 20px 14px;
  box-sizing: border-box;
}

.jav-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 12px;
  margin-bottom: 12px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.jav-header-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: rgb(var(--v-theme-on-surface));
}

.jav-split-layout {
  display: flex;
  gap: 14px;
  align-items: stretch;
  min-height: 480px;
}

.jav-side-nav {
  width: 158px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  background: rgba(var(--v-theme-surface-variant), 0.16);
  max-height: 66vh;
  overflow-y: auto;
}

.jav-nav-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 9px 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: rgba(var(--v-theme-on-surface), 0.78);
  font-size: 13px;
  font-weight: 500;
  line-height: 1.25;
  text-align: left;
  cursor: pointer;
  transition: background-color 0.16s ease, color 0.16s ease;
  white-space: nowrap;
}

.jav-nav-item:hover {
  background: rgba(var(--v-theme-primary), 0.08);
  color: rgb(var(--v-theme-on-surface));
}

.jav-nav-item.is-active {
  background: rgba(var(--v-theme-primary), 0.16);
  color: rgb(var(--v-theme-primary));
  font-weight: 600;
}

.jav-nav-icon {
  flex-shrink: 0;
  opacity: 0.9;
}

.jav-nav-text {
  overflow: hidden;
  text-overflow: ellipsis;
}

.jav-main-pane {
  flex: 1;
  min-width: 0;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  background: rgba(var(--v-theme-surface), 0.65);
  padding: 16px;
  max-height: 66vh;
  overflow-y: auto;
}

.jav-main-scroll {
  width: 100%;
}

.jav-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 12px;
  margin-top: 12px;
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

@media (max-width: 760px) {
  .jav-config-shell {
    padding: 12px;
  }

  .jav-split-layout {
    flex-direction: column;
  }

  .jav-side-nav {
    width: 100%;
    flex-direction: row;
    overflow-x: auto;
    max-height: none;
  }

  .jav-nav-item {
    width: auto;
  }

  .jav-main-pane {
    max-height: none;
  }
}
</style>
