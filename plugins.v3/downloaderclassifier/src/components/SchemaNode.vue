<template>
  <component
    :is="resolvedComponent"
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
</template>

<script setup>
import { computed } from 'vue'
import {
  VAlert,
  VBtn,
  VCard,
  VCardSubtitle,
  VCardText,
  VCardTitle,
  VChip,
  VCol,
  VCombobox,
  VDivider,
  VExpansionPanel,
  VExpansionPanels,
  VExpansionPanelText,
  VForm,
  VIcon,
  VProgressCircular,
  VRow,
  VSelect,
  VSwitch,
  VTab,
  VTable,
  VTabs,
  VTabsWindow,
  VTabsWindowItem,
  VTextarea,
  VTextField,
  VTooltip,
} from 'vuetify/components'

const COMPONENT_MAP = {
  VAlert,
  VBtn,
  VCard,
  VCardSubtitle,
  VCardText,
  VCardTitle,
  VChip,
  VCol,
  VCombobox,
  VDivider,
  VExpansionPanel,
  VExpansionPanels,
  VExpansionPanelText,
  VForm,
  VIcon,
  VProgressCircular,
  VRow,
  VSelect,
  VSwitch,
  VTab,
  VTable,
  VTabs,
  VTabsWindow,
  VTabsWindowItem,
  VTextarea,
  VTextField,
  VTooltip,
}

const props = defineProps({
  node: { type: Object, required: true },
  form: { type: Object, required: true },
  api: { type: Object, default: null },
})

const resolvedComponent = computed(() => {
  const name = props.node?.component
  return COMPONENT_MAP[name] || name || 'div'
})

const modelKey = computed(() => props.node?.props?.model || '')

const boundProps = computed(() => {
  const raw = { ...(props.node?.props || {}) }
  if (modelKey.value) {
    delete raw.model
    raw.modelValue = props.form[modelKey.value]
  }
  return raw
})

const modelEvents = computed(() => {
  if (!modelKey.value) return {}
  return {
    'update:modelValue': (val) => {
      props.form[modelKey.value] = val
    },
  }
})

const resolvedText = computed(() => props.node?.text ?? '')
</script>
