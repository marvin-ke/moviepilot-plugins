import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, a as _sfc_main$1 } from './SchemaNode-DyazszGh.js';

const {createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,createBlock:_createBlock,renderList:_renderList,Fragment:_Fragment,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = ["data-theme"];
const _hoisted_2 = { class: "jav-header-bar" };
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
const _hoisted_13 = { class: "d-flex align-center ga-3" };

const {computed,onBeforeUnmount,onMounted,reactive,ref,watch} = await importShared('vue');

const TAB_STORAGE_KEY = 'jav_organizer_active_tab';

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

const ONE_SHOT_KEYS = [
  'local_watch_run_once',
  'cloud115_run_once',
  'cloud115_stop_now',
  'manual_rescrape_run_once',
  'manual_rescrape_stop_now',
  'manual_rescrape_resume_now',
  'manual_rescrape_retry_uploads',
  'dedup_run_once',
  'dedup_old_year_run_once',
  'batch_retranslate_run_once',
  'batch_retranslate_reset_checkpoint',
  'mteam_run_once',
  'tg_bot_test_run_once',
  'dict_pack_sync_now',
];

function readSavedTab() {
  try {
    return localStorage.getItem(TAB_STORAGE_KEY) || 'base_tab'
  } catch {
    return 'base_tab'
  }
}

const rootRef = ref(null);
const loading = ref(true);
const saving = ref(false);
const loadError = ref('');
const saveNotice = ref('');
const saveNoticeError = ref(false);
const navTabs = ref([]);
const tabsMap = ref({});
const activeTab = ref(readSavedTab());
const form = reactive({});
let noticeTimer = null;

let dialogContentEl = null;
let prevMaxWidth = '';
let prevWidth = '';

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
    const savedTab = readSavedTab();
    if (savedTab && tabsMap.value[savedTab]) {
      activeTab.value = savedTab;
    } else if (navTabs.value.length && !tabsMap.value[activeTab.value]) {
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

watch(activeTab, (val) => {
  try {
    if (val) localStorage.setItem(TAB_STORAGE_KEY, val);
  } catch {
    // ignore
  }
});

function showSaveNotice(msg, isError = false) {
  saveNotice.value = msg;
  saveNoticeError.value = isError;
  if (noticeTimer) window.clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => {
    saveNotice.value = '';
  }, 3500);
}

async function saveConfig() {
  saving.value = true;
  try {
    const payload = { ...form };
    if (typeof props.api?.put === 'function') {
      const hadUpload = Boolean(payload.batch_offline_upload_b64);
      const prevAction = payload.batch_offline_action;
      const res = await props.api.put('plugin/JavAutoOrganizer', payload);
      if (res && res.success === false) {
        throw new Error(res.message || '保存失败')
      }
      for (const k of ONE_SHOT_KEYS) {
        if (k in form) form[k] = false;
      }
      if ((prevAction === 'start' || prevAction === 'import') && 'batch_offline_links' in form) {
        form.batch_offline_links = '';
      }
      if ('batch_offline_action' in form) form.batch_offline_action = 'none';
      if ('clean_junk_action' in form) form.clean_junk_action = 'none';
      if ('batch_offline_upload_b64' in form) form.batch_offline_upload_b64 = '';
      if ('batch_offline_upload_name' in form) form.batch_offline_upload_name = '';
      if ('_bo_upload_tip' in form) form._bo_upload_tip = '';
      if (hadUpload) await fetchSchema();
      showSaveNotice('✓ 已保存设置（留在当前页面）');
      return
    }
    emit('save', payload);
  } catch (err) {
    showSaveNotice(err?.message || '保存失败，请检查日志', true);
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
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", {
    ref_key: "rootRef",
    ref: rootRef,
    class: "jav-config-shell",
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
              _createElementVNode("div", { class: "jav-eyebrow" }, "JAV AUTO ORGANIZER · CONFIG"),
              _createElementVNode("div", { class: "jav-header-title" }, "番号刮削与整理 - 插件配置")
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
                        size: "19",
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
                        form: form,
                        api: props.api
                      }, null, 8, ["node", "form", "api"]))
                    }), 128))
                  ])
                ])
              ])),
        _createElementVNode("div", _hoisted_11, [
          _createElementVNode("div", _hoisted_12, [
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
                  class: _normalizeClass(["jav-save-notice", { 'is-error': saveNoticeError.value }])
                }, _toDisplayString(saveNotice.value), 3))
              : _createCommentVNode("", true)
          ]),
          _createElementVNode("div", _hoisted_13, [
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[3] || (_cache[3] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[7] || (_cache[7] = [
                _createTextVNode(" 关闭 ", -1)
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
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-116eab6f"]]);

export { Config as default };
