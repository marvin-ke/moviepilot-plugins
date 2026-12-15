<template>
  <Teleport to="body">
    <div v-if="modelValue" class="jav-dir-backdrop" @click.self="close">
      <div class="jav-dir-dialog" role="dialog" aria-modal="true" :aria-label="title || '选择网盘目录'">
        <div class="jav-dir-header">
          <div class="jav-dir-title">
            <v-icon icon="mdi-folder-network-outline" size="20" color="primary" />
            <span>{{ title || '选择网盘目录' }}</span>
            <span v-if="activeStorage" class="jav-dir-badge">{{ activeStorage }}</span>
          </div>
          <div class="d-flex align-center ga-2">
            <div v-if="allowLocal" class="jav-storage-switch">
              <button
                type="button"
                class="jav-storage-btn"
                :class="{ 'is-active': selectedStorage !== 'local' }"
                @click="switchStorage(props.storage || '')"
              >
                115网盘
              </button>
              <button
                type="button"
                class="jav-storage-btn"
                :class="{ 'is-active': selectedStorage === 'local' }"
                @click="switchStorage('local')"
              >
                本地存储
              </button>
            </div>
            <v-btn icon="mdi-close" size="small" variant="text" @click="close" />
          </div>
        </div>

        <!-- 面包屑 + 搜索 -->
        <div class="jav-dir-toolbar">
          <div class="jav-dir-crumbs">
            <button
              type="button"
              class="jav-crumb"
              :class="{ 'is-current': currentPath === '/' }"
              @click="navigateTo('/')"
            >
              <v-icon icon="mdi-home-outline" size="15" />
              <span>根目录</span>
            </button>
            <template v-for="(seg, idx) in breadcrumbs" :key="seg.path">
              <span class="jav-crumb-sep">/</span>
              <button
                type="button"
                class="jav-crumb"
                :class="{ 'is-current': idx === breadcrumbs.length - 1 }"
                @click="navigateTo(seg.path)"
              >
                {{ seg.name }}
              </button>
            </template>
          </div>
          <input
            v-model="keyword"
            type="text"
            class="jav-dir-search"
            placeholder="筛选当前目录..."
          />
        </div>

        <!-- 目录列表 -->
        <div class="jav-dir-list">
          <div v-if="loading" class="jav-dir-empty">
            <v-progress-circular indeterminate color="primary" size="22" class="me-2" />
            <span>正在读取 {{ currentPath }} ...</span>
          </div>
          <div v-else-if="errorMsg" class="jav-dir-empty text-error">
            {{ errorMsg }}
          </div>
          <div v-else-if="!filteredDirs.length && !filteredFiles.length" class="jav-dir-empty">
            {{ dirs.length || files.length ? '没有匹配筛选关键词的内容' : '此目录下暂无子文件夹' }}
          </div>
          <div v-else class="jav-dir-items">
            <div
              v-for="dir in filteredDirs"
              :key="dir.path"
              class="jav-dir-row"
            >
              <button
                type="button"
                class="jav-dir-enter"
                @click="navigateTo(dir.path)"
              >
                <v-icon icon="mdi-folder" size="18" color="amber" class="flex-shrink-0" />
                <span class="jav-dir-name">{{ dir.name }}</span>
                <v-icon icon="mdi-chevron-right" size="16" class="jav-dir-arrow" />
              </button>
              <v-btn
                v-if="!includeFiles"
                size="x-small"
                color="primary"
                variant="tonal"
                @click="selectPath(dir.path)"
              >
                选择
              </v-btn>
            </div>
            <div
              v-for="file in filteredFiles"
              :key="file.path"
              class="jav-dir-row"
            >
              <button
                type="button"
                class="jav-dir-enter"
                @click="selectPath(file.path)"
              >
                <v-icon
                  :icon="file.name.toLowerCase().endsWith('.zip') ? 'mdi-zip-box-outline' : 'mdi-file-document-outline'"
                  size="18"
                  color="info"
                  class="flex-shrink-0"
                />
                <span class="jav-dir-name">{{ file.name }}</span>
              </button>
              <v-btn
                size="x-small"
                color="primary"
                variant="tonal"
                @click="selectPath(file.path)"
              >
                选择文件
              </v-btn>
            </div>
          </div>
        </div>

        <!-- 底部操作 -->
        <div class="jav-dir-footer">
          <div class="jav-dir-curpath" :title="currentPath">
            当前：<code>{{ currentPath }}</code>
          </div>
          <div class="d-flex align-center ga-2">
            <v-btn size="small" variant="text" @click="close">取消</v-btn>
            <v-btn
              size="small"
              color="primary"
              variant="elevated"
              prepend-icon="mdi-check"
              @click="selectPath(currentPath)"
            >
              选择当前目录
            </v-btn>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  api: {
    type: Object,
    required: true,
  },
  storage: {
    type: String,
    default: '',
  },
  initialPath: {
    type: String,
    default: '/',
  },
  title: {
    type: String,
    default: '',
  },
  allowLocal: {
    type: Boolean,
    default: false,
  },
  includeFiles: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:modelValue', 'select'])

const currentPath = ref('/')
const activeStorage = ref('')
const selectedStorage = ref('')
const dirs = ref([])
const files = ref([])
const loading = ref(false)
const errorMsg = ref('')
const keyword = ref('')

const breadcrumbs = computed(() => {
  if (!currentPath.value || currentPath.value === '/') return []
  const parts = currentPath.value.split('/').filter(Boolean)
  const res = []
  let acc = ''
  for (const part of parts) {
    acc += '/' + part
    res.push({ name: part, path: acc })
  }
  return res
})

const filteredDirs = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return dirs.value
  return dirs.value.filter((d) => d.name.toLowerCase().includes(kw))
})

const filteredFiles = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return files.value
  return files.value.filter((f) => f.name.toLowerCase().includes(kw))
})

async function navigateTo(path) {
  const target = '/' + String(path || '/').replace(/^\/+|\/+$/g, '')
  const normalized = target === '/' ? '/' : target
  currentPath.value = normalized
  keyword.value = ''
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await props.api.get('plugin/JavAutoOrganizer/list_115_dirs', {
      params: {
        path: normalized,
        storage: selectedStorage.value || '',
        include_files: props.includeFiles ? 1 : 0,
      },
    })
    if (!res?.success) {
      throw new Error(res?.message || '读取目录失败')
    }
    if (res.storage) activeStorage.value = res.storage
    const list = Array.isArray(res.data) ? res.data : []
    dirs.value = list.map((p) => {
      const clean = '/' + String(p || '').replace(/^\/+|\/+$/g, '')
      const segs = clean.split('/').filter(Boolean)
      return {
        path: clean,
        name: segs[segs.length - 1] || clean,
      }
    })
    const flist = Array.isArray(res.files) ? res.files : []
    files.value = flist.map((p) => {
      const clean = '/' + String(p || '').replace(/^\/+|\/+$/g, '')
      const segs = clean.split('/').filter(Boolean)
      return {
        path: clean,
        name: segs[segs.length - 1] || clean,
      }
    })
  } catch (err) {
    dirs.value = []
    files.value = []
    errorMsg.value = err?.message || '无法读取网盘目录，请检查 115 存储配置或登录状态'
  } finally {
    loading.value = false
  }
}

function selectPath(path) {
  emit('select', path)
  emit('update:modelValue', false)
}

function close() {
  emit('update:modelValue', false)
}

function switchStorage(nextStorage) {
  selectedStorage.value = nextStorage || ''
  void navigateTo('/')
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      selectedStorage.value = props.storage && props.storage !== 'local' ? props.storage : ''
      const init = String(props.initialPath || '/').split(/[\n,]/)[0].trim()
      const startPath = init.startsWith('/') && !init.includes('{') ? init : '/'
      void navigateTo(startPath)
    }
  },
)
</script>

<style scoped>
.jav-dir-backdrop {
  position: fixed;
  inset: 0;
  z-index: 10050;
  background: rgba(5, 7, 14, 0.72);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}

.jav-dir-dialog {
  width: min(620px, 94vw);
  max-height: 78vh;
  background: #1a1b26;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 14px;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  color: #e2e8f0;
}

.jav-dir-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.jav-dir-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
}

.jav-dir-badge {
  font-size: 11px;
  font-weight: 500;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(139, 92, 246, 0.18);
  color: #c4b5fd;
}

.jav-storage-switch {
  display: inline-flex;
  background: rgba(255, 255, 255, 0.06);
  border-radius: 8px;
  padding: 2px;
  gap: 2px;
}

.jav-storage-btn {
  border: 0;
  border-radius: 6px;
  padding: 4px 10px;
  font-size: 12px;
  font-weight: 500;
  color: #94a3b8;
  background: transparent;
  cursor: pointer;
}

.jav-storage-btn.is-active {
  background: rgba(139, 92, 246, 0.3);
  color: #ede9fe;
}

.jav-dir-toolbar {
  padding: 10px 16px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: rgba(255, 255, 255, 0.02);
}

.jav-dir-crumbs {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  font-size: 13px;
}

.jav-crumb {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 7px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #94a3b8;
  cursor: pointer;
}

.jav-crumb:hover {
  background: rgba(255, 255, 255, 0.07);
  color: #f1f5f9;
}

.jav-crumb.is-current {
  color: #a78bfa;
  font-weight: 600;
}

.jav-crumb-sep {
  color: #475569;
}

.jav-dir-search {
  width: 100%;
  padding: 7px 10px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(15, 23, 42, 0.65);
  color: #f1f5f9;
  font-size: 13px;
  outline: none;
}

.jav-dir-search:focus {
  border-color: #8b5cf6;
}

.jav-dir-list {
  flex: 1;
  min-height: 240px;
  max-height: 46vh;
  overflow-y: auto;
  padding: 8px 12px;
}

.jav-dir-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 180px;
  font-size: 13px;
  color: #94a3b8;
}

.jav-dir-items {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.jav-dir-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 6px;
  border-radius: 8px;
  transition: background-color 0.14s ease;
}

.jav-dir-row:hover {
  background: rgba(255, 255, 255, 0.05);
}

.jav-dir-enter {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 4px;
  border: 0;
  background: transparent;
  color: #e2e8f0;
  font-size: 14px;
  text-align: left;
  cursor: pointer;
}

.jav-dir-name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.jav-dir-arrow {
  color: #64748b;
}

.jav-dir-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  background: rgba(255, 255, 255, 0.02);
}

.jav-dir-curpath {
  flex: 1;
  min-width: 0;
  font-size: 12px;
  color: #94a3b8;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.jav-dir-curpath code {
  color: #cbd5e1;
}
</style>
