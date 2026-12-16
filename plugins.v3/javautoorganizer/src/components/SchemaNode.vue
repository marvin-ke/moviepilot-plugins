<template>
  <span
    v-if="isHelpIcon"
    class="jav-help-badge"
    aria-label="说明"
  >?</span>
  <component
    :is="resolvedComponent"
    v-else
    v-bind="boundProps"
    v-on="modelEvents"
  >
    <template v-if="resolvedText">{{ resolvedText }}</template>
    <template v-if="Array.isArray(node.content)">
      <SchemaNode
        v-for="(child, idx) in node.content"
        :key="idx"
        :node="child"
        :form="form"
        :api="api"
      />
    </template>
  </component>
  <CloudDirPicker
    v-if="isCloudDirField && api"
    v-model="dirPickerOpen"
    :api="api"
    :storage="modelKey === 'batch_offline_file' ? 'local' : String(form.cloud115_storage || form.target_storage || '')"
    :initial-path="String(form[modelKey] || '/')"
    :title="String(node?.props?.label || '选择网盘目录')"
    :allow-local="modelKey === 'manual_rescrape_dir' || modelKey === 'dup_move_dir' || modelKey === 'batch_offline_file'"
    :include-files="modelKey === 'batch_offline_file'"
    @select="onDirSelected"
  />
</template>

<script setup>
import { computed, ref, resolveDynamicComponent } from 'vue'
import { VTextField } from 'vuetify/components'
import CloudDirPicker from './CloudDirPicker.vue'

const HTML_TAGS = new Set(['div', 'span', 'p', 'a', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'ul', 'li', 'strong', 'small', 'code', 'br', 'hr', 'img'])
const CLOUD_DIR_MODELS = new Set([
  'target_115_root',
  'dup_move_dir',
  'cloud115_watch_dirs',
  'batch_offline_target_dir',
  'batch_offline_file',
  'clean_junk_dir',
  'manual_rescrape_dir',
])

function evalTemplate(value, model) {
  if (typeof value !== 'string' || !value.includes('{{')) return value
  const trimmed = value.trim()
  if (trimmed.startsWith('{{') && trimmed.endsWith('}}') && trimmed.indexOf('{{', 2) === -1) {
    const expr = trimmed.slice(2, -2).trim()
    try {
      const fn = new Function('model', `return (${expr})`)
      const out = fn(model)
      return out === undefined ? '' : out
    } catch {
      return value
    }
  }
  return value.replace(/\{\{([\s\S]+?)\}\}/g, (match, expr) => {
    try {
      const fn = new Function('model', `return (${expr})`)
      const out = fn(model)
      return out === undefined || out === null ? '' : String(out)
    } catch {
      return match
    }
  })
}

const props = defineProps({
  node: {
    type: Object,
    required: true,
  },
  form: {
    type: Object,
    default: () => ({}),
  },
  api: {
    type: Object,
    default: null,
  },
})

const dirPickerOpen = ref(false)
const compName = computed(() => String(props.node?.component || 'div'))
const isTooltipComponent = computed(() => compName.value === 'VTooltip')
const isHelpIcon = computed(
  () => compName.value === 'VIcon' && props.node?.props?.icon === 'mdi-help-circle-outline',
)
const resolvedText = computed(() => evalTemplate(props.node?.text, props.form))
const modelKey = computed(() => props.node?.props?.model || '')
const isCloudDirField = computed(() => Boolean(props.api && CLOUD_DIR_MODELS.has(modelKey.value)))

const resolvedComponent = computed(() => {
  const name = compName.value
  if (HTML_TAGS.has(name)) return name
  const hostComp = resolveDynamicComponent(name)
  if (hostComp && typeof hostComp !== 'string') return hostComp
  if (name === 'VPathField') return VTextField
  return name
})

const boundProps = computed(() => {
  const raw = { ...(props.node?.props || {}) }
  delete raw.model

  for (const [k, v] of Object.entries(raw)) {
    if (k === 'onClick' && typeof v === 'string' && v.trim()) {
      const expr = v.trim()
      raw.onClick = () => {
        try {
          const fn = new Function('model', `const _cb = (${expr}); return typeof _cb === 'function' ? _cb() : undefined;`)
          fn(props.form)
        } catch {
          // ignore
        }
      }
      continue
    }
    if (k === 'onUpdate:modelValue' && typeof v === 'string' && v.trim()) {
      const expr = v.trim()
      raw['onUpdate:modelValue'] = (val) => {
        try {
          const fn = new Function('model', 'val', `const _cb = (${expr}); return typeof _cb === 'function' ? _cb(val) : undefined;`)
          fn(props.form, val)
        } catch {
          // ignore
        }
      }
      continue
    }
    if (typeof v === 'string' && v.includes('{{')) {
      raw[k] = evalTemplate(v, props.form)
    }
  }

  if (compName.value === 'VSwitch') {
    raw.color = '#3b82f6'
  }

  if (compName.value === 'VImg') {
    if (raw.aspectRatio === '2/3') raw.aspectRatio = 2 / 3
    if (!raw.width) raw.width = '100%'
    if (!raw.minHeight) raw.minHeight = 120
  }

  if (compName.value === 'VPathField') {
    const hostComp = resolveDynamicComponent('VPathField')
    if (!hostComp || typeof hostComp === 'string') {
      if (!raw.prependInnerIcon && !raw.appendInnerIcon) {
        raw.prependInnerIcon = 'mdi-folder-outline'
      }
    }
  }

  if (isCloudDirField.value && !raw.appendInnerIcon) {
    raw.appendInnerIcon = 'mdi-folder-search-outline'
  }

  if (compName.value === 'VSelect' || compName.value === 'VCombobox') {
    raw.menuProps = { zIndex: 9999, ...(raw.menuProps || {}) }
  }

  if (isTooltipComponent.value) {
    if (raw.zIndex === undefined) raw.zIndex = 9999
    raw.contentClass = 'jav-help-tooltip'
    delete raw.text
  }

  if (modelKey.value) {
    raw.modelValue = props.form[modelKey.value]
  }
  return raw
})

const modelEvents = computed(() => {
  const events = {}
  const key = modelKey.value
  if (key) {
    events['update:modelValue'] = (val) => {
      props.form[key] = val
    }
  }
  if (isCloudDirField.value) {
    events['click:appendInner'] = (e) => {
      e?.stopPropagation?.()
      dirPickerOpen.value = true
    }
  }
  return events
})

function onDirSelected(path) {
  const key = modelKey.value
  if (!key) return
  props.form[key] = path
}
</script>

<style>
.jav-help-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 17px;
  height: 17px;
  border-radius: 50%;
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
  color: #60a5fa;
  background: rgba(96, 165, 250, 0.14);
  border: 1px solid rgba(96, 165, 250, 0.35);
  cursor: help;
}

.jav-help-tooltip {
  background: #0f172a !important;
  color: #f8fafc !important;
  border: 1px solid rgba(96, 165, 250, 0.35) !important;
  border-radius: 10px !important;
  padding: 9px 12px !important;
  font-size: 12.5px !important;
  font-weight: 400 !important;
  line-height: 1.5 !important;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.45) !important;
}
</style>
