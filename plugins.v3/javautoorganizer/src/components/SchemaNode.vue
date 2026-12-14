<template>
  <component
    :is="resolvedComponent"
    v-bind="boundProps"
    v-on="modelEvents"
  >
    <template v-if="node.text && !isTooltipComponent">{{ node.text }}</template>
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
import {
  VAlert,
  VBtn,
  VCard,
  VCardText,
  VCardTitle,
  VChip,
  VCol,
  VCombobox,
  VDivider,
  VExpansionPanel,
  VExpansionPanelText,
  VExpansionPanelTitle,
  VExpansionPanels,
  VForm,
  VIcon,
  VImg,
  VProgressLinear,
  VRow,
  VSelect,
  VSwitch,
  VTable,
  VTab,
  VTabs,
  VTextarea,
  VTextField,
  VTooltip,
  VWindow,
  VWindowItem,
} from 'vuetify/components'

const COMPONENT_MAP = {
  VAlert,
  VBtn,
  VCard,
  VCardText,
  VCardTitle,
  VChip,
  VCol,
  VCombobox,
  VDivider,
  VExpansionPanel,
  VExpansionPanelText,
  VExpansionPanelTitle,
  VExpansionPanels,
  VForm,
  VIcon,
  VImg,
  VProgressLinear,
  VRow,
  VSelect,
  VSwitch,
  VTable,
  VTab,
  VTabs,
  VTextarea,
  VTextField,
  VTooltip,
  VWindow,
  VWindowItem,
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

const resolvedComponent = computed(() => {
  const name = compName.value
  if (COMPONENT_MAP[name]) return COMPONENT_MAP[name]
  if (name === 'VPathField') {
    const hostComp = resolveDynamicComponent('VPathField')
    if (hostComp && typeof hostComp !== 'string') return hostComp
    return VTextField
  }
  return name
})

const modelKey = computed(() => props.node?.props?.model || '')

const boundProps = computed(() => {
  const raw = { ...(props.node?.props || {}) }
  delete raw.model

  if (compName.value === 'VPathField') {
    const hostComp = resolveDynamicComponent('VPathField')
    if (!hostComp || typeof hostComp === 'string') {
      if (!raw.prependInnerIcon && !raw.appendInnerIcon) {
        raw.prependInnerIcon = 'mdi-folder-outline'
      }
    }
  }

  if (isTooltipComponent.value && props.node?.text && raw.text === undefined) {
    raw.text = props.node.text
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
