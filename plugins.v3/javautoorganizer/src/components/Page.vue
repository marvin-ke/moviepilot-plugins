<template>
  <div ref="rootRef" class="jav-page-shell">
    <!-- 顶部标题栏：固定显示标题与「设置 / 刷新 / 关闭」 -->
    <div class="jav-page-header">
      <div class="jav-page-title">
        <v-icon icon="mdi-chart-box-outline" size="20" color="primary" />
        <span>番号刮削与整理 - 运行数据</span>
      </div>
      <div class="d-flex align-center ga-2">
        <v-btn
          size="small"
          variant="tonal"
          prepend-icon="mdi-refresh"
          :loading="loading"
          @click="fetchPage"
        >
          刷新
        </v-btn>
        <v-btn
          size="small"
          color="primary"
          variant="tonal"
          prepend-icon="mdi-cog-outline"
          @click="emit('switch')"
        >
          设置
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
      <span class="text-body-2 text-medium-emphasis">正在读取统计与整理记录…</span>
    </div>

    <v-alert v-else-if="loadError" type="error" variant="tonal" class="mb-4">
      {{ loadError }}
    </v-alert>

    <div v-else class="jav-page-body">
      <template v-for="(node, idx) in pageNodes" :key="idx">
        <SchemaNode :node="node" :form="dummyForm" />
      </template>
    </div>

    <div class="jav-page-footer">
      <v-btn
        variant="tonal"
        prepend-icon="mdi-refresh"
        :loading="loading"
        @click="fetchPage"
      >
        刷新
      </v-btn>
      <div class="d-flex align-center ga-3">
        <v-btn
          color="primary"
          variant="tonal"
          prepend-icon="mdi-cog-outline"
          @click="emit('switch')"
        >
          设置
        </v-btn>
        <v-btn variant="text" @click="emit('close')">
          关闭
        </v-btn>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import SchemaNode from './SchemaNode.vue'

const props = defineProps({
  api: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['close', 'switch'])

const rootRef = ref(null)
const loading = ref(true)
const loadError = ref('')
const pageNodes = ref([])
const dummyForm = reactive({})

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

async function fetchPage() {
  loading.value = true
  loadError.value = ''
  try {
    const res = await props.api.get('plugin/JavAutoOrganizer/page_schema')
    if (!res?.success) {
      throw new Error(res?.message || '读取统计页面失败')
    }
    pageNodes.value = Array.isArray(res.content) ? res.content : []
  } catch (err) {
    loadError.value = err?.message || '加载数据页面失败，请检查日志。'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  expandHostDialog()
  void fetchPage()
})

onBeforeUnmount(() => {
  restoreHostDialog()
})
</script>

<style scoped>
.jav-page-shell {
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 16px 20px 14px;
  box-sizing: border-box;
}

.jav-page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 12px;
  margin-bottom: 12px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.jav-page-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: rgb(var(--v-theme-on-surface));
}

.jav-page-body {
  height: min(660px, 68vh);
  overflow-y: auto;
  padding-right: 4px;
}

.jav-page-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 12px;
  margin-top: 12px;
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
</style>
