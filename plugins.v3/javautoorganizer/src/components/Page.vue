<template>
  <div class="jav-page-shell">
    <div v-if="loading" class="d-flex align-center justify-center py-12">
      <v-progress-circular indeterminate color="primary" size="28" class="me-3" />
      <span class="text-body-2 text-medium-emphasis">正在读取统计与整理记录…</span>
    </div>

    <v-alert v-else-if="loadError" type="error" variant="tonal" class="mb-4">
      {{ loadError }}
    </v-alert>

    <div v-else>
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
import { onMounted, reactive, ref } from 'vue'
import SchemaNode from './SchemaNode.vue'

const props = defineProps({
  api: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['close', 'switch'])

const loading = ref(true)
const loadError = ref('')
const pageNodes = ref([])
const dummyForm = reactive({})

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
  void fetchPage()
})
</script>

<style scoped>
.jav-page-shell {
  width: 100%;
}

.jav-page-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 14px;
  margin-top: 14px;
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
</style>
