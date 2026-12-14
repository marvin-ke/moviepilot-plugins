import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, a as _sfc_main$1 } from './_plugin-vue_export-helper-BOwvKhTJ.js';

const {resolveComponent:_resolveComponent,createVNode:_createVNode,createElementVNode:_createElementVNode,createTextVNode:_createTextVNode,withCtx:_withCtx,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,toDisplayString:_toDisplayString,createBlock:_createBlock,renderList:_renderList,Fragment:_Fragment,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = { class: "jav-header-bar" };
const _hoisted_2 = { class: "jav-header-title" };
const _hoisted_3 = { class: "d-flex align-center ga-2" };
const _hoisted_4 = {
  key: 0,
  class: "d-flex align-center justify-center py-12"
};
const _hoisted_5 = {
  key: 2,
  class: "jav-split-layout"
};
const _hoisted_6 = { class: "jav-side-nav" };
const _hoisted_7 = ["onClick"];
const _hoisted_8 = { class: "jav-nav-text" };
const _hoisted_9 = { class: "jav-main-pane" };
const _hoisted_10 = { class: "jav-main-scroll" };
const _hoisted_11 = { class: "jav-footer-bar" };
const _hoisted_12 = { class: "d-flex align-center ga-3" };

const {computed,onBeforeUnmount,onMounted,reactive,ref,watch} = await importShared('vue');


const _sfc_main = {
  __name: 'Config',
  props: {
  api: {
    type: Object,
    required: true,
  },
  initialConfig: {
    type: Object,
    default: () => ({}),
  },
},
  emits: ['save', 'close', 'switch'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const rootRef = ref(null);
const loading = ref(true);
const saving = ref(false);
const loadError = ref('');
const navTabs = ref([]);
const tabsMap = ref({});
const activeTab = ref('base_tab');
const form = reactive({});

let dialogContentEl = null;
let prevMaxWidth = '';
let prevWidth = '';

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content');
  if (!el) return
  dialogContentEl = el;
  prevMaxWidth = el.style.maxWidth;
  prevWidth = el.style.width;
  el.style.maxWidth = '1100px';
  el.style.width = 'min(1100px, 96vw)';
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth;
  dialogContentEl.style.width = prevWidth;
  dialogContentEl = null;
}

function applyMergedConfig(defaults = {}, serverConfig = {}, initial = {}) {
  const merged = {
    ...(defaults || {}),
    ...(serverConfig || {}),
    ...(initial || {}),
  };
  for (const key of Object.keys(form)) {
    delete form[key];
  }
  Object.assign(form, merged);
}

async function fetchSchema() {
  loading.value = true;
  loadError.value = '';
  try {
    const res = await props.api.get('plugin/JavAutoOrganizer/form_schema');
    if (!res?.success) {
      throw new Error(res?.message || '读取表单结构失败')
    }
    navTabs.value = Array.isArray(res.nav_tabs) ? res.nav_tabs : [];
    tabsMap.value = res.tabs || {};
    if (navTabs.value.length && !tabsMap.value[activeTab.value]) {
      activeTab.value = navTabs.value[0].value;
    }
    applyMergedConfig(res.defaults, res.config, props.initialConfig);
  } catch (err) {
    loadError.value = err?.message || '加载插件配置失败，请检查日志。';
  } finally {
    loading.value = false;
  }
}

const activeNodes = computed(() => tabsMap.value[activeTab.value] || []);

watch(
  () => props.initialConfig,
  (val) => {
    if (val && typeof val === 'object') {
      Object.assign(form, val);
    }
  },
  { deep: true },
);

function saveConfig() {
  saving.value = true;
  try {
    const payload = { ...form };
    emit('save', payload);
  } finally {
    saving.value = false;
  }
}

onMounted(() => {
  expandHostDialog();
  void fetchSchema();
});

onBeforeUnmount(() => {
  restoreHostDialog();
});

return (_ctx, _cache) => {
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_progress_circular = _resolveComponent("v-progress-circular");
  const _component_v_alert = _resolveComponent("v-alert");

  return (_openBlock(), _createElementBlock("div", {
    ref_key: "rootRef",
    ref: rootRef,
    class: "jav-config-shell"
  }, [
    _createElementVNode("div", _hoisted_1, [
      _createElementVNode("div", _hoisted_2, [
        _createVNode(_component_v_icon, {
          icon: "mdi-movie-open-cog-outline",
          size: "20",
          color: "primary"
        }),
        _cache[4] || (_cache[4] = _createElementVNode("span", null, "番号刮削与整理 - 插件配置", -1))
      ]),
      _createElementVNode("div", _hoisted_3, [
        _createVNode(_component_v_btn, {
          size: "small",
          color: "info",
          variant: "tonal",
          "prepend-icon": "mdi-database-eye-outline",
          onClick: _cache[0] || (_cache[0] = $event => (emit('switch')))
        }, {
          default: _withCtx(() => [...(_cache[5] || (_cache[5] = [
            _createTextVNode(" 查看数据 ", -1)
          ]))]),
          _: 1
        }),
        _createVNode(_component_v_btn, {
          icon: "mdi-close",
          size: "small",
          variant: "text",
          "aria-label": "关闭",
          onClick: _cache[1] || (_cache[1] = $event => (emit('close')))
        })
      ])
    ]),
    (loading.value)
      ? (_openBlock(), _createElementBlock("div", _hoisted_4, [
          _createVNode(_component_v_progress_circular, {
            indeterminate: "",
            color: "primary",
            size: "28",
            class: "me-3"
          }),
          _cache[6] || (_cache[6] = _createElementVNode("span", { class: "text-body-2 text-medium-emphasis" }, "正在加载配置界面…", -1))
        ]))
      : (loadError.value)
        ? (_openBlock(), _createBlock(_component_v_alert, {
            key: 1,
            type: "error",
            variant: "tonal",
            class: "mb-4"
          }, {
            default: _withCtx(() => [
              _createTextVNode(_toDisplayString(loadError.value), 1)
            ]),
            _: 1
          }))
        : (_openBlock(), _createElementBlock("div", _hoisted_5, [
            _createElementVNode("aside", _hoisted_6, [
              (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(navTabs.value, (tab) => {
                return (_openBlock(), _createElementBlock("button", {
                  key: tab.value,
                  type: "button",
                  class: _normalizeClass(["jav-nav-item", { 'is-active': activeTab.value === tab.value }]),
                  onClick: $event => (activeTab.value = tab.value)
                }, [
                  _createVNode(_component_v_icon, {
                    icon: tab.icon,
                    size: "18",
                    class: "jav-nav-icon"
                  }, null, 8, ["icon"]),
                  _createElementVNode("span", _hoisted_8, _toDisplayString(tab.title), 1)
                ], 10, _hoisted_7))
              }), 128))
            ]),
            _createElementVNode("div", _hoisted_9, [
              _createElementVNode("div", _hoisted_10, [
                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(activeNodes.value, (node, idx) => {
                  return (_openBlock(), _createBlock(_sfc_main$1, {
                    key: `${activeTab.value}-${idx}`,
                    node: node,
                    form: form
                  }, null, 8, ["node", "form"]))
                }), 128))
              ])
            ])
          ])),
    _createElementVNode("div", _hoisted_11, [
      _createVNode(_component_v_btn, {
        color: "info",
        variant: "tonal",
        "prepend-icon": "mdi-database-eye-outline",
        onClick: _cache[2] || (_cache[2] = $event => (emit('switch')))
      }, {
        default: _withCtx(() => [...(_cache[7] || (_cache[7] = [
          _createTextVNode(" 查看数据 ", -1)
        ]))]),
        _: 1
      }),
      _createElementVNode("div", _hoisted_12, [
        _createVNode(_component_v_btn, {
          variant: "text",
          onClick: _cache[3] || (_cache[3] = $event => (emit('close')))
        }, {
          default: _withCtx(() => [...(_cache[8] || (_cache[8] = [
            _createTextVNode(" 取消 ", -1)
          ]))]),
          _: 1
        }),
        _createVNode(_component_v_btn, {
          color: "primary",
          variant: "elevated",
          "prepend-icon": "mdi-content-save",
          loading: saving.value,
          disabled: loading.value || Boolean(loadError.value),
          onClick: saveConfig
        }, {
          default: _withCtx(() => [...(_cache[9] || (_cache[9] = [
            _createTextVNode(" 保存 ", -1)
          ]))]),
          _: 1
        }, 8, ["loading", "disabled"])
      ])
    ])
  ], 512))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-459dde50"]]);

export { Config as default };
