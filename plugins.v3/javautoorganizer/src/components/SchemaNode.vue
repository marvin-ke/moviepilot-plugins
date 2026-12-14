<template>
  <component
    :is="resolvedComponent"
    v-bind="boundProps"
    v-on="modelEvents"
  >
    <template v-if="resolvedText && !isTooltipComponent">{{ resolvedText }}</template>
    <template v-if="Array.isArray(node.content)">
      <SchemaNode
        v-for="(child, idx) in node.content"
        :key="idx"
        :node="child"
        :form="form"
      />
    </template>
  </component>
</template>

<script setup>
import { computed, resolveDynamicComponent } from 'vue'
import { VTextField } from 'vuetify/components'

const HTML_TAGS = new Set(['div', 'span', 'p', 'a', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'ul', 'li', 'strong', 'small', 'code', 'br', 'hr', 'img'])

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
})

const compName = computed(() => String(props.node?.component || 'div'))
const isTooltipComponent = computed(() => compName.value === 'VTooltip')
const resolvedText = computed(() => evalTemplate(props.node?.text, props.form))

const resolvedComponent = computed(() => {
  const name = compName.value
  if (HTML_TAGS.has(name)) return name
  const hostComp = resolveDynamicComponent(name)
  if (hostComp && typeof hostComp !== 'string') return hostComp
  if (name === 'VPathField') return VTextField
  return name
})

const modelKey = computed(() => props.node?.props?.model || '')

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
    if (typeof v === 'string' && v.includes('{{')) {
      raw[k] = evalTemplate(v, props.form)
    }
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

  if (compName.value === 'VSelect' || compName.value === 'VCombobox') {
    raw.menuProps = { zIndex: 9999, ...(raw.menuProps || {}) }
  }

  if (isTooltipComponent.value) {
    if (raw.zIndex === undefined) raw.zIndex = 9999
    if (resolvedText.value && raw.text === undefined) {
      raw.text = resolvedText.value
    }
  }

  if (modelKey.value) {
    raw.modelValue = props.form[modelKey.value]
  }
  return raw
})

const modelEvents = computed(() => {
  const key = modelKey.value
  if (!key) return {}
  return {
    'update:modelValue': (val) => {
      props.form[key] = val
    },
  }
})
</script>
