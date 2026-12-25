import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,renderList:_renderList,Fragment:_Fragment,createElementBlock:_createElementBlock,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = ["data-theme"];
const _hoisted_2 = { class: "ms-header-bar" };
const _hoisted_3 = { class: "d-flex align-center ga-2" };
const _hoisted_4 = { class: "ms-split-layout" };
const _hoisted_5 = { class: "ms-side-nav" };
const _hoisted_6 = ["onClick"];
const _hoisted_7 = { class: "ms-nav-text" };
const _hoisted_8 = { class: "ms-main-pane" };
const _hoisted_9 = { class: "ms-main-scroll" };
const _hoisted_10 = { class: "ms-section-head" };
const _hoisted_11 = { class: "d-flex align-center flex-wrap ga-2" };
const _hoisted_12 = { class: "ms-stats-strip mb-4" };
const _hoisted_13 = { class: "ms-stat-pill" };
const _hoisted_14 = { class: "ms-stat-pill" };
const _hoisted_15 = { class: "ms-stat-pill" };
const _hoisted_16 = { class: "ms-stat-pill" };
const _hoisted_17 = { class: "ms-card mb-3" };
const _hoisted_18 = { class: "ms-setting-row ms-setting-row--featured" };
const _hoisted_19 = { class: "ms-grid-2 mt-3" };
const _hoisted_20 = { class: "ms-setting-row" };
const _hoisted_21 = { class: "ms-setting-row" };
const _hoisted_22 = { class: "ms-card" };
const _hoisted_23 = { class: "ms-grid-2" };
const _hoisted_24 = {
  key: 0,
  class: "ms-grid-2 mt-4"
};
const _hoisted_25 = {
  key: 1,
  class: "mt-4"
};
const _hoisted_26 = { class: "ms-card mb-3" };
const _hoisted_27 = { class: "ms-grid-2" };
const _hoisted_28 = { class: "ms-setting-row" };
const _hoisted_29 = { class: "ms-setting-row" };
const _hoisted_30 = { class: "ms-setting-row mt-3" };
const _hoisted_31 = { class: "ms-card" };
const _hoisted_32 = { class: "ms-grid-2" };
const _hoisted_33 = { class: "ms-card ms-stack" };
const _hoisted_34 = { class: "ms-card mb-3" };
const _hoisted_35 = { class: "ms-grid-2" };
const _hoisted_36 = { class: "ms-setting-row" };
const _hoisted_37 = { class: "ms-setting-row" };
const _hoisted_38 = { class: "ms-card" };
const _hoisted_39 = { class: "ms-grid-2" };
const _hoisted_40 = { class: "ms-setting-row" };
const _hoisted_41 = { class: "ms-footer-bar" };
const _hoisted_42 = { class: "d-flex align-center ga-3" };
const _hoisted_43 = {
  key: 0,
  class: "ms-save-notice"
};
const _hoisted_44 = { class: "d-flex align-center ga-3" };

const {computed,onBeforeUnmount,onMounted,ref,watch} = await importShared('vue');



const _sfc_main = {
  __name: 'Config',
  props: {
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaServerManager' },
  sourcePluginId: { type: String, default: '' },
  nativeSubscribe: { type: Function, default: null },
},
  emits: ['save', 'close', 'switch'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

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

const navTabs = [
  { value: 'base_tab', title: '基础与调度', icon: 'mdi-tune-variant' },
  { value: 'smart_tab', title: '智能补缺', icon: 'mdi-auto-fix' },
  { value: 'scope_tab', title: '媒体库筛选', icon: 'mdi-server-network' },
  { value: 'notify_tab', title: '代理与通知', icon: 'mdi-bell-outline' },
];

const activeTab = ref('base_tab');
const rootRef = ref(null);
let dialogContentEl = null;
let prevMaxWidth = '';
let prevWidth = '';

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content');
  if (!el) return
  dialogContentEl = el;
  prevMaxWidth = el.style.maxWidth;
  prevWidth = el.style.width;
  el.style.maxWidth = 'min(1200px, 95vw)';
  el.style.width = 'min(1200px, 95vw)';
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth;
  dialogContentEl.style.width = prevWidth;
  dialogContentEl = null;
}

const clone = value => JSON.parse(JSON.stringify(value || {}));
const draft = ref(clone(props.initialConfig));
const saved = ref(false);
const showTgToken = ref(false);
const actionBusy = ref('');
const actionMsg = ref('');
const actionType = ref('info');

const stats = ref(clone(props.initialConfig?._stats || {}));
const cooldownCount = ref(Number(props.initialConfig?._cooldown_count || 0));
const cursorCount = ref(Number(props.initialConfig?._cursor_count || 0));

watch(() => props.initialConfig, value => {
  draft.value = clone(value);
  stats.value = clone(value?._stats || {});
  cooldownCount.value = Number(value?._cooldown_count || 0);
  cursorCount.value = Number(value?._cursor_count || 0);
}, { deep: true });

const serverOptions = computed(() => draft.value._server_options || []);
const libraryOptions = computed(() => draft.value._library_options || []);
const scopeValue = computed(() => draft.value.meta_refresh_scope || 'recent');
const isRecentScope = computed(() => scopeValue.value === 'recent');
const isMissingMode = computed(() => (draft.value.meta_refresh_mode || 'missing') === 'missing');

const itemTypeOptions = [
  { title: '电影 (Movie)', value: 'Movie' },
  { title: '剧集 (Series)', value: 'Series' },
  { title: '单集 (Episode)', value: 'Episode' },
];
const checkFieldOptions = [
  { title: '封面图', value: 'primary' },
  { title: '背景图', value: 'backdrop' },
  { title: '简介', value: 'overview' },
  { title: '外部ID', value: 'provider_ids' },
];

function normalizeList(val) {
  if (Array.isArray(val)) return val.map(v => String(v || '').trim()).filter(Boolean)
  return String(val || '').replace(/，/g, ',').split(',').map(v => v.trim()).filter(Boolean)
}

const scheduleModel = computed({
  get: () => {
    const cron = String(draft.value.meta_refresh_cron || '').trim();
    if (cron) return cron
    const hours = draft.value.meta_refresh_interval;
    return hours === undefined || hours === null || hours === '' ? '24' : String(hours)
  },
  set: next => {
    const text = String(next ?? '').trim();
    if (!text) {
      draft.value.meta_refresh_cron = '';
      draft.value.meta_refresh_interval = 0;
    } else if (/^\d+$/.test(text)) {
      draft.value.meta_refresh_cron = '';
      draft.value.meta_refresh_interval = parseInt(text, 10);
    } else {
      draft.value.meta_refresh_cron = text;
    }
  },
});

const metaRefreshLibrariesModel = computed({
  get: () => normalizeList(draft.value.meta_refresh_libraries),
  set: next => { draft.value.meta_refresh_libraries = normalizeList(next); },
});
const excludeLibrariesModel = computed({
  get: () => normalizeList(draft.value.exclude_libraries),
  set: next => { draft.value.exclude_libraries = normalizeList(next); },
});
const itemTypesModel = computed({
  get: () => {
    const list = normalizeList(draft.value.item_types);
    return list.length ? list : ['Movie', 'Series', 'Episode']
  },
  set: next => {
    const list = normalizeList(next);
    draft.value.item_types = list.length ? list : ['Movie', 'Series', 'Episode'];
  },
});
const checkFieldsModel = computed({
  get: () => {
    const list = normalizeList(draft.value.missing_check_fields);
    return list.length ? list : ['primary', 'overview', 'provider_ids']
  },
  set: next => {
    const list = normalizeList(next);
    draft.value.missing_check_fields = list.length ? list : ['primary', 'overview', 'provider_ids'];
  },
});

async function refreshStatus() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`);
    if (res && res.success) {
      stats.value = res.stats || {};
      cooldownCount.value = Number(res.cooldown_count || 0);
      cursorCount.value = Number(res.cursor_count || 0);
    }
  } catch {
    // 静默忽略
  }
}

async function runAction(path, label) {
  if (!props.api?.post) return
  actionBusy.value = path;
  actionMsg.value = '';
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/${path}`);
    if (res && res.success) {
      actionType.value = 'success';
      actionMsg.value = res.message || `${label}成功`;
      await refreshStatus();
    } else {
      actionType.value = 'warning';
      actionMsg.value = res?.message || `${label}失败`;
    }
  } catch (err) {
    actionType.value = 'error';
    actionMsg.value = `${label}异常：${err?.message || err}`;
  } finally {
    actionBusy.value = '';
  }
}

function cleanPayload() {
  const payload = clone(draft.value);
  Object.keys(payload).filter(key => key.startsWith('_')).forEach(key => delete payload[key]);
  return payload
}

function saveConfig() {
  emit('save', cleanPayload());
  saved.value = true;
  window.setTimeout(() => { saved.value = false; }, 1800);
}

onMounted(() => {
  hostTheme.value = detectTheme();
  if (typeof MutationObserver !== 'undefined' && typeof document !== 'undefined') {
    themeObserver = new MutationObserver(() => { hostTheme.value = detectTheme(); });
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-mp-shell-theme'] });
    if (document.body) themeObserver.observe(document.body, { attributes: true, attributeFilter: ['class'] });
  }
  expandHostDialog();
});

onBeforeUnmount(() => {
  themeObserver?.disconnect();
  restoreHostDialog();
});

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_select = _resolveComponent("v-select");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_combobox = _resolveComponent("v-combobox");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", {
    ref_key: "rootRef",
    ref: rootRef,
    class: "ms-config-shell",
    "data-theme": theme.value
  }, [
    _createVNode(_component_v_theme_provider, {
      theme: theme.value,
      class: "ms-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_2, [
          _cache[35] || (_cache[35] = _createElementVNode("div", { class: "ms-header-brand" }, [
            _createElementVNode("div", { class: "ms-brand-badge" }, "MS"),
            _createElementVNode("div", null, [
              _createElementVNode("div", { class: "ms-eyebrow" }, "MEDIA SERVER MANAGER · CONFIG"),
              _createElementVNode("div", { class: "ms-header-title" }, "元数据刷新 - 插件配置")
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
        (!draft.value.enabled)
          ? (_openBlock(), _createBlock(_component_v_alert, {
              key: 0,
              class: "mb-3",
              type: "warning",
              variant: "tonal",
              density: "compact",
              icon: "mdi-database-off-outline"
            }, {
              default: _withCtx(() => [...(_cache[36] || (_cache[36] = [
                _createTextVNode(" 插件当前未启用。你仍可编辑配置，启用后才会执行元数据刷新与入库事件监听。 ", -1)
              ]))]),
              _: 1
            }))
          : _createCommentVNode("", true),
        (actionMsg.value)
          ? (_openBlock(), _createBlock(_component_v_alert, {
              key: 1,
              class: "mb-3",
              type: actionType.value,
              variant: "tonal",
              density: "compact",
              closable: "",
              "onClick:close": _cache[2] || (_cache[2] = $event => (actionMsg.value = ''))
            }, {
              default: _withCtx(() => [
                _createTextVNode(_toDisplayString(actionMsg.value), 1)
              ]),
              _: 1
            }, 8, ["type"]))
          : _createCommentVNode("", true),
        _createElementVNode("div", _hoisted_4, [
          _createElementVNode("aside", _hoisted_5, [
            (_openBlock(), _createElementBlock(_Fragment, null, _renderList(navTabs, (tab) => {
              return _createElementVNode("button", {
                key: tab.value,
                type: "button",
                class: _normalizeClass(["ms-nav-item", { 'is-active': activeTab.value === tab.value }]),
                onClick: $event => (activeTab.value = tab.value)
              }, [
                _createVNode(_component_v_icon, {
                  icon: tab.icon,
                  size: "19",
                  class: "ms-nav-icon"
                }, null, 8, ["icon"]),
                _createElementVNode("span", _hoisted_7, _toDisplayString(tab.title), 1)
              ], 10, _hoisted_6)
            }), 64))
          ]),
          _createElementVNode("div", _hoisted_8, [
            _createElementVNode("div", _hoisted_9, [
              (activeTab.value === 'base_tab')
                ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                    _createElementVNode("div", _hoisted_10, [
                      _cache[39] || (_cache[39] = _createElementVNode("div", null, [
                        _createElementVNode("div", { class: "ms-section-title" }, "基础与调度"),
                        _createElementVNode("div", { class: "ms-section-desc" }, "控制总开关、刷新范围、刷新模式与定时计划，支持一键立即执行或清理冷却游标。")
                      ], -1)),
                      _createElementVNode("div", _hoisted_11, [
                        _createVNode(_component_v_btn, {
                          size: "small",
                          color: "primary",
                          variant: "tonal",
                          "prepend-icon": "mdi-play-circle-outline",
                          loading: actionBusy.value === 'run_now',
                          onClick: _cache[3] || (_cache[3] = $event => (runAction('run_now', '立即执行')))
                        }, {
                          default: _withCtx(() => [...(_cache[37] || (_cache[37] = [
                            _createTextVNode(" 立即执行 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["loading"]),
                        _createVNode(_component_v_btn, {
                          size: "small",
                          variant: "outlined",
                          "prepend-icon": "mdi-broom",
                          loading: actionBusy.value === 'clear_cooldown',
                          onClick: _cache[4] || (_cache[4] = $event => (runAction('clear_cooldown', '清空冷却与游标')))
                        }, {
                          default: _withCtx(() => [...(_cache[38] || (_cache[38] = [
                            _createTextVNode(" 清空冷却/游标 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["loading"])
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_12, [
                      _createElementVNode("div", _hoisted_13, [
                        _cache[40] || (_cache[40] = _createElementVNode("span", null, "累计运行", -1)),
                        _createElementVNode("strong", null, _toDisplayString(stats.value.total_runs || 0), 1)
                      ]),
                      _createElementVNode("div", _hoisted_14, [
                        _cache[41] || (_cache[41] = _createElementVNode("span", null, "累计刷新", -1)),
                        _createElementVNode("strong", null, _toDisplayString(stats.value.total_refreshed || 0), 1)
                      ]),
                      _createElementVNode("div", _hoisted_15, [
                        _cache[42] || (_cache[42] = _createElementVNode("span", null, "跳过完整/冷却", -1)),
                        _createElementVNode("strong", null, _toDisplayString(stats.value.total_skipped || 0), 1)
                      ]),
                      _createElementVNode("div", _hoisted_16, [
                        _cache[43] || (_cache[43] = _createElementVNode("span", null, "冷却缓存 / 游标", -1)),
                        _createElementVNode("strong", null, _toDisplayString(cooldownCount.value) + " / " + _toDisplayString(cursorCount.value), 1)
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_17, [
                      _createElementVNode("div", _hoisted_18, [
                        _cache[44] || (_cache[44] = _createElementVNode("div", null, [
                          _createElementVNode("strong", null, "启用插件"),
                          _createElementVNode("span", null, "开启媒体库元数据定时、入库事件与手动刷新总开关")
                        ], -1)),
                        _createVNode(_component_v_switch, {
                          modelValue: draft.value.enabled,
                          "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((draft.value.enabled) = $event)),
                          color: "primary",
                          "hide-details": ""
                        }, null, 8, ["modelValue"])
                      ]),
                      _createElementVNode("div", _hoisted_19, [
                        _createElementVNode("div", _hoisted_20, [
                          _cache[45] || (_cache[45] = _createElementVNode("div", null, [
                            _createElementVNode("strong", null, "启用定时元数据刷新"),
                            _createElementVNode("span", null, "按下方指定时间或间隔自动触发元数据补缺/刷新")
                          ], -1)),
                          _createVNode(_component_v_switch, {
                            modelValue: draft.value.meta_refresh_enabled,
                            "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((draft.value.meta_refresh_enabled) = $event)),
                            color: "primary",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _createElementVNode("div", _hoisted_21, [
                          _cache[46] || (_cache[46] = _createElementVNode("div", null, [
                            _createElementVNode("strong", null, "保存后立即执行一次"),
                            _createElementVNode("span", null, "点击底部「保存」后立即在后台执行一次")
                          ], -1)),
                          _createVNode(_component_v_switch, {
                            modelValue: draft.value.meta_refresh_run_once,
                            "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((draft.value.meta_refresh_run_once) = $event)),
                            color: "primary",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ])
                      ])
                    ]),
                    _createElementVNode("div", _hoisted_22, [
                      _createElementVNode("div", _hoisted_23, [
                        _createVNode(_component_v_select, {
                          modelValue: draft.value.meta_refresh_scope,
                          "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((draft.value.meta_refresh_scope) = $event)),
                          items: [
                      { title: '仅最新入库（按天数，不扫全库）（推荐）', value: 'recent' },
                      { title: '轻量游标巡检（大库分批补缺，不扫全库）', value: 'missing_scan' },
                      { title: '全部媒体库（触发所选库全量扫描）', value: 'library' },
                    ],
                          label: "刷新范围",
                          variant: "outlined",
                          density: "comfortable",
                          hint: "推荐「仅最新入库」或「轻量游标巡检」",
                          "persistent-hint": ""
                        }, null, 8, ["modelValue"]),
                        (isRecentScope.value)
                          ? (_openBlock(), _createBlock(_component_v_text_field, {
                              key: 0,
                              modelValue: draft.value.meta_refresh_days,
                              "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((draft.value.meta_refresh_days) = $event)),
                              modelModifiers: { number: true },
                              label: "最新入库天数",
                              type: "number",
                              min: "1",
                              variant: "outlined",
                              density: "comfortable",
                              hint: "仅刷新最近 N 天内入库条目，不扫描旧库",
                              "persistent-hint": ""
                            }, null, 8, ["modelValue"]))
                          : (_openBlock(), _createBlock(_component_v_select, {
                              key: 1,
                              modelValue: draft.value.meta_refresh_mode,
                              "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((draft.value.meta_refresh_mode) = $event)),
                              items: [
                      { title: '仅补全缺失（FullRefresh 不覆盖已有数据）（推荐）', value: 'missing' },
                      { title: '强制全量覆盖元数据与图片', value: 'full' },
                    ],
                              label: "元数据刷新模式",
                              variant: "outlined",
                              density: "comfortable",
                              hint: "推荐「仅补全缺失」，不覆盖已有封面",
                              "persistent-hint": ""
                            }, null, 8, ["modelValue"]))
                      ]),
                      (isRecentScope.value)
                        ? (_openBlock(), _createElementBlock("div", _hoisted_24, [
                            _createVNode(_component_v_select, {
                              modelValue: draft.value.meta_refresh_mode,
                              "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((draft.value.meta_refresh_mode) = $event)),
                              items: [
                      { title: '仅补全缺失（FullRefresh 不覆盖已有数据）（推荐）', value: 'missing' },
                      { title: '强制全量覆盖元数据与图片', value: 'full' },
                    ],
                              label: "元数据刷新模式",
                              variant: "outlined",
                              density: "comfortable",
                              hint: "推荐「仅补全缺失」，不覆盖已有封面",
                              "persistent-hint": ""
                            }, null, 8, ["modelValue"]),
                            _createVNode(_component_v_text_field, {
                              modelValue: scheduleModel.value,
                              "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((scheduleModel).value = $event)),
                              label: "定时计划（小时 / 时间 / Cron）",
                              placeholder: "例如：8 或 20:00 或 0 20 * * *",
                              variant: "outlined",
                              density: "comfortable",
                              clearable: "",
                              hint: "数字按小时（0 关闭）· 20:00 · 5 位 Cron",
                              "persistent-hint": ""
                            }, null, 8, ["modelValue"])
                          ]))
                        : (_openBlock(), _createElementBlock("div", _hoisted_25, [
                            _createVNode(_component_v_text_field, {
                              modelValue: scheduleModel.value,
                              "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((scheduleModel).value = $event)),
                              label: "定时计划（小时 / 时间 / Cron）",
                              placeholder: "例如：8 或 20:00 或 0 20 * * *",
                              variant: "outlined",
                              density: "comfortable",
                              clearable: "",
                              hint: "数字按小时（0 关闭）· 20:00 · 5 位 Cron",
                              "persistent-hint": ""
                            }, null, 8, ["modelValue"])
                          ]))
                    ])
                  ], 64))
                : (activeTab.value === 'smart_tab')
                  ? (_openBlock(), _createElementBlock(_Fragment, { key: 1 }, [
                      _cache[50] || (_cache[50] = _createElementVNode("div", { class: "ms-section-head" }, [
                        _createElementVNode("div", null, [
                          _createElementVNode("div", { class: "ms-section-title" }, "智能补缺与入库事件增量"),
                          _createElementVNode("div", { class: "ms-section-desc" }, "先逐条预检缺失再做父子去重，避免完整剧集误跳过缺失单集；入库事件精准匹配新入库条目。")
                        ])
                      ], -1)),
                      _createElementVNode("div", _hoisted_26, [
                        _createElementVNode("div", _hoisted_27, [
                          _createElementVNode("div", _hoisted_28, [
                            _cache[47] || (_cache[47] = _createElementVNode("div", null, [
                              _createElementVNode("strong", null, "智能缺失预检"),
                              _createElementVNode("span", null, "仅对缺少所选字段的条目发起刷新请求，已完整的直接跳过")
                            ], -1)),
                            _createVNode(_component_v_switch, {
                              modelValue: draft.value.smart_missing_check,
                              "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((draft.value.smart_missing_check) = $event)),
                              color: "primary",
                              disabled: !isMissingMode.value,
                              "hide-details": ""
                            }, null, 8, ["modelValue", "disabled"])
                          ]),
                          _createElementVNode("div", _hoisted_29, [
                            _cache[48] || (_cache[48] = _createElementVNode("div", null, [
                              _createElementVNode("strong", null, "入库事件实时增量刷新"),
                              _createElementVNode("span", null, "监听 TransferComplete 事件，延迟精准补全刚入库的条目")
                            ], -1)),
                            _createVNode(_component_v_switch, {
                              modelValue: draft.value.event_refresh_enabled,
                              "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((draft.value.event_refresh_enabled) = $event)),
                              color: "primary",
                              "hide-details": ""
                            }, null, 8, ["modelValue"])
                          ])
                        ]),
                        _createElementVNode("div", _hoisted_30, [
                          _cache[49] || (_cache[49] = _createElementVNode("div", null, [
                            _createElementVNode("strong", null, "单集占位标题自动更新"),
                            _createElementVNode("span", null, "检测到「第 5 集 / 第五集 / Episode 5 / EP05」等占位标题时，仅刷新标题与简介（不覆盖已有封面）")
                          ], -1)),
                          _createVNode(_component_v_switch, {
                            modelValue: draft.value.refresh_placeholder_title,
                            "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((draft.value.refresh_placeholder_title) = $event)),
                            color: "primary",
                            disabled: !isMissingMode.value,
                            "hide-details": ""
                          }, null, 8, ["modelValue", "disabled"])
                        ])
                      ]),
                      _createElementVNode("div", _hoisted_31, [
                        _createElementVNode("div", _hoisted_32, [
                          _createVNode(_component_v_select, {
                            modelValue: checkFieldsModel.value,
                            "onUpdate:modelValue": _cache[17] || (_cache[17] = $event => ((checkFieldsModel).value = $event)),
                            items: checkFieldOptions,
                            "item-title": "title",
                            "item-value": "value",
                            label: "缺失预检维度",
                            multiple: "",
                            chips: "",
                            "closable-chips": "",
                            variant: "outlined",
                            density: "comfortable",
                            disabled: !isMissingMode.value || !draft.value.smart_missing_check,
                            hint: "默认检查封面图、简介与外部ID",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue", "disabled"]),
                          _createVNode(_component_v_select, {
                            modelValue: itemTypesModel.value,
                            "onUpdate:modelValue": _cache[18] || (_cache[18] = $event => ((itemTypesModel).value = $event)),
                            items: itemTypeOptions,
                            "item-title": "title",
                            "item-value": "value",
                            label: "条目类型筛选",
                            multiple: "",
                            chips: "",
                            "closable-chips": "",
                            variant: "outlined",
                            density: "comfortable",
                            hint: "留空或默认全选 Movie / Series / Episode",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue"]),
                          _createVNode(_component_v_text_field, {
                            modelValue: draft.value.cooldown_days,
                            "onUpdate:modelValue": _cache[19] || (_cache[19] = $event => ((draft.value.cooldown_days) = $event)),
                            modelModifiers: { number: true },
                            label: "刷新冷却防重（天）",
                            type: "number",
                            min: "0",
                            max: "365",
                            variant: "outlined",
                            density: "comfortable",
                            hint: "刷过仍缺失的条目在冷却期内不再重复请求，0 为关闭",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue"]),
                          _createVNode(_component_v_text_field, {
                            modelValue: draft.value.event_refresh_delay,
                            "onUpdate:modelValue": _cache[20] || (_cache[20] = $event => ((draft.value.event_refresh_delay) = $event)),
                            modelModifiers: { number: true },
                            label: "入库事件延迟（秒）",
                            type: "number",
                            min: "0",
                            max: "300",
                            variant: "outlined",
                            density: "comfortable",
                            disabled: !draft.value.event_refresh_enabled,
                            hint: "等待 Emby/Jellyfin 扫入文件后再精准匹配刷新",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue", "disabled"]),
                          _createVNode(_component_v_text_field, {
                            modelValue: draft.value.max_items_per_lib,
                            "onUpdate:modelValue": _cache[21] || (_cache[21] = $event => ((draft.value.max_items_per_lib) = $event)),
                            modelModifiers: { number: true },
                            label: "单库每轮最大拉取条数",
                            type: "number",
                            min: "1",
                            max: "5000",
                            variant: "outlined",
                            density: "comfortable",
                            hint: "自动分页拉取，单库达到此上限即停止（默认 500）",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue"]),
                          _createVNode(_component_v_text_field, {
                            modelValue: draft.value.request_interval_ms,
                            "onUpdate:modelValue": _cache[22] || (_cache[22] = $event => ((draft.value.request_interval_ms) = $event)),
                            modelModifiers: { number: true },
                            label: "请求间隔节流（毫秒）",
                            type: "number",
                            min: "0",
                            max: "10000",
                            variant: "outlined",
                            density: "comfortable",
                            hint: "连续刷新条目间的等待时间，降低服务器压力（默认 200）",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue"])
                        ])
                      ])
                    ], 64))
                  : (activeTab.value === 'scope_tab')
                    ? (_openBlock(), _createElementBlock(_Fragment, { key: 2 }, [
                        _cache[51] || (_cache[51] = _createElementVNode("div", { class: "ms-section-head" }, [
                          _createElementVNode("div", null, [
                            _createElementVNode("div", { class: "ms-section-title" }, "目标服务器与媒体库筛选"),
                            _createElementVNode("div", { class: "ms-section-desc" }, "指定作用的媒体服务器、包含白名单与排除黑名单；黑名单优先级高于白名单。")
                          ])
                        ], -1)),
                        _createElementVNode("div", _hoisted_33, [
                          _createVNode(_component_v_select, {
                            modelValue: draft.value.mediaservers,
                            "onUpdate:modelValue": _cache[23] || (_cache[23] = $event => ((draft.value.mediaservers) = $event)),
                            items: serverOptions.value,
                            "item-title": "title",
                            "item-value": "value",
                            label: "目标媒体服务器",
                            placeholder: "未选择时作用于全部",
                            multiple: "",
                            chips: "",
                            "closable-chips": "",
                            clearable: "",
                            variant: "outlined",
                            density: "comfortable",
                            hint: "留空作用于全部已配置服务器",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue", "items"]),
                          _createVNode(_component_v_combobox, {
                            modelValue: metaRefreshLibrariesModel.value,
                            "onUpdate:modelValue": _cache[24] || (_cache[24] = $event => ((metaRefreshLibrariesModel).value = $event)),
                            items: libraryOptions.value,
                            label: "包含媒体库（白名单，可选）",
                            placeholder: "留空则作用于全部媒体库",
                            multiple: "",
                            chips: "",
                            "closable-chips": "",
                            clearable: "",
                            variant: "outlined",
                            density: "comfortable",
                            hint: "下拉勾选或手输回车；留空不限制",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue", "items"]),
                          _createVNode(_component_v_combobox, {
                            modelValue: excludeLibrariesModel.value,
                            "onUpdate:modelValue": _cache[25] || (_cache[25] = $event => ((excludeLibrariesModel).value = $event)),
                            items: libraryOptions.value,
                            label: "排除媒体库（黑名单，可选）",
                            placeholder: "选择或输入需要跳过的媒体库名称",
                            multiple: "",
                            chips: "",
                            "closable-chips": "",
                            clearable: "",
                            variant: "outlined",
                            density: "comfortable",
                            hint: "黑名单优先级高于白名单，匹配的媒体库将被跳过",
                            "persistent-hint": ""
                          }, null, 8, ["modelValue", "items"])
                        ])
                      ], 64))
                    : (activeTab.value === 'notify_tab')
                      ? (_openBlock(), _createElementBlock(_Fragment, { key: 3 }, [
                          _cache[56] || (_cache[56] = _createElementVNode("div", { class: "ms-section-head" }, [
                            _createElementVNode("div", null, [
                              _createElementVNode("div", { class: "ms-section-title" }, "代理与通知设置"),
                              _createElementVNode("div", { class: "ms-section-desc" }, "配置刷新完成通知、TG 机器人推送与网络代理策略。")
                            ])
                          ], -1)),
                          _createElementVNode("div", _hoisted_34, [
                            _createElementVNode("div", _hoisted_35, [
                              _createElementVNode("div", _hoisted_36, [
                                _cache[52] || (_cache[52] = _createElementVNode("div", null, [
                                  _createElementVNode("strong", null, "刷新完成发送通知"),
                                  _createElementVNode("span", null, "填写下方 TG 机器人后优先走 TG，留空默认用 MP 通知")
                                ], -1)),
                                _createVNode(_component_v_switch, {
                                  modelValue: draft.value.meta_refresh_notify,
                                  "onUpdate:modelValue": _cache[26] || (_cache[26] = $event => ((draft.value.meta_refresh_notify) = $event)),
                                  color: "primary",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _createElementVNode("div", _hoisted_37, [
                                _cache[53] || (_cache[53] = _createElementVNode("div", null, [
                                  _createElementVNode("strong", null, "空跑也发送通知"),
                                  _createElementVNode("span", null, "没有需要补全的条目时也发送一条巡检完成通知")
                                ], -1)),
                                _createVNode(_component_v_switch, {
                                  modelValue: draft.value.notify_on_empty,
                                  "onUpdate:modelValue": _cache[27] || (_cache[27] = $event => ((draft.value.notify_on_empty) = $event)),
                                  color: "primary",
                                  disabled: !draft.value.meta_refresh_notify,
                                  "hide-details": ""
                                }, null, 8, ["modelValue", "disabled"])
                              ])
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_38, [
                            _createElementVNode("div", _hoisted_39, [
                              _createVNode(_component_v_text_field, {
                                modelValue: draft.value.proxy,
                                "onUpdate:modelValue": _cache[28] || (_cache[28] = $event => ((draft.value.proxy) = $event)),
                                label: "自定义代理（可选）",
                                placeholder: "http://10.0.0.100:7890",
                                variant: "outlined",
                                density: "comfortable",
                                clearable: "",
                                hint: "用于 TG 机器人通知；开启右侧「使用系统代理」时忽略此项",
                                "persistent-hint": ""
                              }, null, 8, ["modelValue"]),
                              _createElementVNode("div", _hoisted_40, [
                                _cache[54] || (_cache[54] = _createElementVNode("div", null, [
                                  _createElementVNode("strong", null, "使用系统代理"),
                                  _createElementVNode("span", null, "使用 MoviePilot 系统设置中的代理服务器")
                                ], -1)),
                                _createVNode(_component_v_switch, {
                                  modelValue: draft.value.use_system_proxy,
                                  "onUpdate:modelValue": _cache[29] || (_cache[29] = $event => ((draft.value.use_system_proxy) = $event)),
                                  color: "primary",
                                  "hide-details": ""
                                }, null, 8, ["modelValue"])
                              ]),
                              _createVNode(_component_v_text_field, {
                                modelValue: draft.value.tg_bot_token,
                                "onUpdate:modelValue": _cache[30] || (_cache[30] = $event => ((draft.value.tg_bot_token) = $event)),
                                label: "TG 机器人 Token（可选）",
                                placeholder: "123456:ABC-DEF...",
                                type: showTgToken.value ? 'text' : 'password',
                                "append-inner-icon": showTgToken.value ? 'mdi-eye-off-outline' : 'mdi-eye-outline',
                                variant: "outlined",
                                density: "comfortable",
                                clearable: "",
                                hint: "同时填写 Token 与 Chat ID 时优先使用 TG 机器人发送；留空默认用 MP 通知",
                                "persistent-hint": "",
                                "onClick:appendInner": _cache[31] || (_cache[31] = $event => (showTgToken.value = !showTgToken.value))
                              }, null, 8, ["modelValue", "type", "append-inner-icon"]),
                              _createVNode(_component_v_text_field, {
                                modelValue: draft.value.tg_chat_id,
                                "onUpdate:modelValue": _cache[32] || (_cache[32] = $event => ((draft.value.tg_chat_id) = $event)),
                                label: "TG Chat ID（可选）",
                                placeholder: "例如：123456789 或 -100...",
                                variant: "outlined",
                                density: "comfortable",
                                clearable: "",
                                hint: "接收通知的个人或群组 Chat ID",
                                "persistent-hint": ""
                              }, null, 8, ["modelValue"])
                            ]),
                            _createVNode(_component_v_alert, {
                              type: "info",
                              variant: "tonal",
                              density: "compact",
                              class: "mt-4"
                            }, {
                              default: _withCtx(() => [...(_cache[55] || (_cache[55] = [
                                _createTextVNode(" 「仅补全缺失」使用 ", -1),
                                _createElementVNode("code", null, "FullRefresh + ReplaceAll=false", -1),
                                _createTextVNode("，真正联网补缺且不覆盖已有 NFO/封面；大库建议配合「轻量游标巡检」与「入库事件实时增量刷新」，既省请求又不会漏刷。 ", -1)
                              ]))]),
                              _: 1
                            })
                          ])
                        ], 64))
                      : _createCommentVNode("", true)
            ])
          ])
        ]),
        _createElementVNode("div", _hoisted_41, [
          _createElementVNode("div", _hoisted_42, [
            _createVNode(_component_v_btn, {
              color: "info",
              variant: "tonal",
              "prepend-icon": "mdi-database-eye-outline",
              onClick: _cache[33] || (_cache[33] = $event => (emit('switch')))
            }, {
              default: _withCtx(() => [...(_cache[57] || (_cache[57] = [
                _createTextVNode(" 查看数据 ", -1)
              ]))]),
              _: 1
            }),
            (saved.value)
              ? (_openBlock(), _createElementBlock("span", _hoisted_43, "✓ 已保存配置"))
              : _createCommentVNode("", true)
          ]),
          _createElementVNode("div", _hoisted_44, [
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[34] || (_cache[34] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[58] || (_cache[58] = [
                _createTextVNode("关闭", -1)
              ]))]),
              _: 1
            }),
            _createVNode(_component_v_btn, {
              color: "primary",
              variant: "elevated",
              "prepend-icon": "mdi-content-save-outline",
              onClick: saveConfig
            }, {
              default: _withCtx(() => [
                _createTextVNode(_toDisplayString(saved.value ? '已保存' : '保存'), 1)
              ]),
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
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-f01b4bef"]]);

export { Config as default };
