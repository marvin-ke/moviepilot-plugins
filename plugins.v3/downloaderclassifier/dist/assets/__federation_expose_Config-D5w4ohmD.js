import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, a as _sfc_main$1 } from './_plugin-vue_export-helper-BbZLiPb8.js';

const {createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,createBlock:_createBlock,renderList:_renderList,Fragment:_Fragment,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = ["data-theme"];
const _hoisted_2 = { class: "dc-header-bar" };
const _hoisted_3 = { class: "d-flex align-center ga-2" };
const _hoisted_4 = {
  key: 0,
  class: "d-flex align-center justify-center py-12"
};
const _hoisted_5 = {
  key: 2,
  class: "dc-main-pane"
};
const _hoisted_6 = { class: "dc-footer-bar" };
const _hoisted_7 = { class: "d-flex align-center ga-3" };
const _hoisted_8 = { class: "d-flex align-center ga-3" };

const {computed,onBeforeUnmount,onMounted,reactive,ref,watch} = await importShared('vue');


const _sfc_main = {
  __name: 'Config',
  props: {
  api: { type: Object, required: true },
  initialConfig: { type: Object, default: () => ({}) },
},
  emits: ['close', 'save', 'switch'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const rootRef = ref(null);
const loading = ref(true);
const loadError = ref('');
const saving = ref(false);
const saveNotice = ref('');
const saveNoticeError = ref(false);
const formNodes = ref([]);
const form = reactive({});

const themeOverride = ref(null);
const hostTheme = ref('dark');
const theme = computed(() => themeOverride.value ?? hostTheme.value);
let themeObserver = null;
let noticeTimer = null;
let dialogContentEl = null;
let prevMaxWidth = '';
let prevWidth = '';

function detectTheme() {
  if (typeof document === 'undefined') return 'dark'
  const root = document.documentElement;
  const shellTheme = root.dataset?.mpShellTheme;
  if (shellTheme === 'light' || shellTheme === 'dark') return shellTheme
  if (document.body?.classList?.contains('v-theme--light') || root.classList?.contains('v-theme--light')) return 'light'
  if (document.body?.classList?.contains('v-theme--dark') || root.classList?.contains('v-theme--dark')) return 'dark'
  return window?.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content');
  if (!el) return
  dialogContentEl = el;
  prevMaxWidth = el.style.maxWidth;
  prevWidth = el.style.width;
  el.style.maxWidth = '1120px';
  el.style.width = 'min(1120px, 96vw)';
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth;
  dialogContentEl.style.width = prevWidth;
  dialogContentEl = null;
}

async function fetchSchema() {
  loading.value = true;
  loadError.value = '';
  try {
    const res = await props.api.get('plugin/DownloaderClassifier/form_schema');
    if (!res?.success) throw new Error(res?.message || '读取插件配置失败')
    formNodes.value = Array.isArray(res.content) ? res.content : [];
    Object.assign(form, res.defaults || {}, res.config || {}, props.initialConfig || {});
  } catch (err) {
    loadError.value = err?.message || '加载插件配置失败，请检查日志。';
  } finally {
    loading.value = false;
  }
}

watch(() => props.initialConfig, (val) => {
  if (val && typeof val === 'object') Object.assign(form, val);
}, { deep: true });

function showSaveNotice(msg, isError = false) {
  saveNotice.value = msg;
  saveNoticeError.value = isError;
  if (noticeTimer) window.clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => { saveNotice.value = ''; }, 3500);
}

async function saveConfig() {
  saving.value = true;
  try {
    const payload = { ...form };
    if (typeof props.api?.put === 'function') {
      const res = await props.api.put('plugin/DownloaderClassifier', payload);
      if (res && res.success === false) throw new Error(res.message || '保存失败')
      if ('only_once' in form) form.only_once = false;
      showSaveNotice('✓ 已保存设置');
      return
    }
    emit('save', payload);
  } catch (err) {
    showSaveNotice(err?.message || '保存失败', true);
  } finally {
    saving.value = false;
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
  void fetchSchema();
});

onBeforeUnmount(() => {
  themeObserver?.disconnect();
  if (noticeTimer) window.clearTimeout(noticeTimer);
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
    class: "dc-config-shell",
    "data-theme": theme.value
  }, [
    _createVNode(_component_v_theme_provider, {
      theme: theme.value,
      class: "dc-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_2, [
          _cache[4] || (_cache[4] = _createElementVNode("div", { class: "dc-header-brand" }, [
            _createElementVNode("div", { class: "dc-brand-badge" }, "DC"),
            _createElementVNode("div", null, [
              _createElementVNode("div", { class: "dc-eyebrow" }, "DOWNLOADER CLASSIFIER · CONFIG"),
              _createElementVNode("div", { class: "dc-header-title" }, "下载器分类与标签 - 插件配置")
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
              _cache[5] || (_cache[5] = _createElementVNode("span", { class: "text-body-2 text-medium-emphasis" }, "正在加载配置界面…", -1))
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
                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(formNodes.value, (node, idx) => {
                  return (_openBlock(), _createBlock(_sfc_main$1, {
                    key: idx,
                    node: node,
                    form: form,
                    api: props.api
                  }, null, 8, ["node", "form", "api"]))
                }), 128))
              ])),
        _createElementVNode("div", _hoisted_6, [
          _createElementVNode("div", _hoisted_7, [
            _createVNode(_component_v_btn, {
              color: "info",
              variant: "tonal",
              "prepend-icon": "mdi-database-eye-outline",
              onClick: _cache[2] || (_cache[2] = $event => (emit('switch')))
            }, {
              default: _withCtx(() => [...(_cache[6] || (_cache[6] = [
                _createTextVNode(" 查看数据 ", -1)
              ]))]),
              _: 1
            }),
            (saveNotice.value)
              ? (_openBlock(), _createElementBlock("span", {
                  key: 0,
                  class: _normalizeClass(["dc-save-notice", { 'is-error': saveNoticeError.value }])
                }, _toDisplayString(saveNotice.value), 3))
              : _createCommentVNode("", true)
          ]),
          _createElementVNode("div", _hoisted_8, [
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[3] || (_cache[3] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[7] || (_cache[7] = [
                _createTextVNode("关闭", -1)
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
              default: _withCtx(() => [...(_cache[8] || (_cache[8] = [
                _createTextVNode(" 保存 ", -1)
              ]))]),
              _: 1
            }, 8, ["loading", "disabled"])
          ])
        ])
      ]),
      _: 1
    }, 8, ["theme"])
  ], 8, _hoisted_1))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-56e26eaa"]]);

export { Config as default };
