import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, a as _sfc_main$1 } from './SchemaNode-DyazszGh.js';

const {createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,createBlock:_createBlock,renderList:_renderList,Fragment:_Fragment} = await importShared('vue');


const _hoisted_1 = ["data-theme"];
const _hoisted_2 = { class: "jav-page-header" };
const _hoisted_3 = { class: "d-flex align-center ga-2" };
const _hoisted_4 = {
  key: 0,
  class: "d-flex align-center justify-center py-12"
};
const _hoisted_5 = {
  key: 2,
  class: "jav-page-body"
};
const _hoisted_6 = { class: "jav-page-footer" };
const _hoisted_7 = { class: "d-flex align-center ga-3" };

const {computed,onBeforeUnmount,onMounted,reactive,ref} = await importShared('vue');


const _sfc_main = {
  __name: 'Page',
  props: {
  api: {
    type: Object,
    required: true,
  },
},
  emits: ['close', 'switch'],
  setup(__props, { emit: __emit }) {

const themeOverride = ref(null);
const hostTheme = ref('dark');
const theme = computed(() => themeOverride.value ?? hostTheme.value);
let themeObserver = null;

function detectTheme() {
  if (typeof document === 'undefined') return 'dark'
  const root = document.documentElement;
  const shellTheme = root.dataset?.mpShellTheme;
  if (shellTheme === 'light' || shellTheme === 'dark') return shellTheme
  if (document.body?.classList?.contains('v-theme--light') || root.classList?.contains('v-theme--light')) return 'light'
  if (document.body?.classList?.contains('v-theme--dark') || root.classList?.contains('v-theme--dark')) return 'dark'
  return window?.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

const props = __props;

const emit = __emit;

const rootRef = ref(null);
const loading = ref(true);
const loadError = ref('');
const pageNodes = ref([]);
const dummyForm = reactive({});

let dialogContentEl = null;
let prevMaxWidth = '';
let prevWidth = '';

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content');
  if (!el) return
  dialogContentEl = el;
  prevMaxWidth = el.style.maxWidth;
  prevWidth = el.style.width;
  el.style.maxWidth = 'min(1440px, 95vw)';
  el.style.width = 'min(1440px, 95vw)';
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth;
  dialogContentEl.style.width = prevWidth;
  dialogContentEl = null;
}

async function fetchPage() {
  loading.value = true;
  loadError.value = '';
  try {
    const res = await props.api.get('plugin/JavAutoOrganizer/page_schema');
    if (!res?.success) {
      throw new Error(res?.message || '读取统计页面失败')
    }
    pageNodes.value = Array.isArray(res.content) ? res.content : [];
  } catch (err) {
    loadError.value = err?.message || '加载数据页面失败，请检查日志。';
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  hostTheme.value = detectTheme();
  if (typeof MutationObserver !== 'undefined' && typeof document !== 'undefined') {
    themeObserver = new MutationObserver(() => { hostTheme.value = detectTheme(); });
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-mp-shell-theme'] });
    if (document.body) themeObserver.observe(document.body, { attributes: true, attributeFilter: ['class'] });
  }
  expandHostDialog();
  void fetchPage();
});

onBeforeUnmount(() => {
  themeObserver?.disconnect();
  restoreHostDialog();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_progress_circular = _resolveComponent("v-progress-circular");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", {
    ref_key: "rootRef",
    ref: rootRef,
    class: "jav-page-shell",
    "data-theme": theme.value
  }, [
    _createVNode(_component_v_theme_provider, {
      theme: theme.value,
      class: "jav-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_2, [
          _cache[4] || (_cache[4] = _createElementVNode("div", { class: "jav-header-brand" }, [
            _createElementVNode("div", { class: "jav-brand-badge" }, "JAV"),
            _createElementVNode("div", null, [
              _createElementVNode("div", { class: "jav-eyebrow" }, "JAV AUTO ORGANIZER · STATUS"),
              _createElementVNode("div", { class: "jav-page-title" }, "番号刮削与整理 - 运行数据")
            ])
          ], -1)),
          _createElementVNode("div", _hoisted_3, [
            _createVNode(_component_v_btn, {
              size: "small",
              variant: "tonal",
              color: "primary",
              onClick: _cache[0] || (_cache[0] = $event => (themeOverride.value = theme.value === 'dark' ? 'light' : 'dark'))
            }, {
              default: _withCtx(() => [
                _createTextVNode(_toDisplayString(theme.value === 'dark' ? '浅色' : '深色'), 1)
              ]),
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
              _cache[5] || (_cache[5] = _createElementVNode("span", { class: "text-body-2 text-medium-emphasis" }, "正在读取统计与整理记录…", -1))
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
                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(pageNodes.value, (node, idx) => {
                  return (_openBlock(), _createBlock(_sfc_main$1, {
                    key: idx,
                    node: node,
                    form: dummyForm,
                    api: props.api
                  }, null, 8, ["node", "form", "api"]))
                }), 128))
              ])),
        _createElementVNode("div", _hoisted_6, [
          _createVNode(_component_v_btn, {
            color: "info",
            variant: "tonal",
            "prepend-icon": "mdi-refresh",
            loading: loading.value,
            onClick: fetchPage
          }, {
            default: _withCtx(() => [...(_cache[6] || (_cache[6] = [
              _createTextVNode(" 刷新 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]),
          _createElementVNode("div", _hoisted_7, [
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[2] || (_cache[2] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[7] || (_cache[7] = [
                _createTextVNode(" 关闭 ", -1)
              ]))]),
              _: 1
            }),
            _createVNode(_component_v_btn, {
              color: "primary",
              variant: "elevated",
              "prepend-icon": "mdi-cog-outline",
              onClick: _cache[3] || (_cache[3] = $event => (emit('switch')))
            }, {
              default: _withCtx(() => [...(_cache[8] || (_cache[8] = [
                _createTextVNode(" 设置 ", -1)
              ]))]),
              _: 1
            })
          ])
        ])
      ]),
      _: 1
    }, 8, ["theme"])
  ], 8, _hoisted_1))
}
}

};
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-7a501eaa"]]);

export { Page as default };
