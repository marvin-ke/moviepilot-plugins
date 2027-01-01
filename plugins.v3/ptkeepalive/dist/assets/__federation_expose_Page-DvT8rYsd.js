import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createVNode:_createVNode,createElementBlock:_createElementBlock,renderList:_renderList,Fragment:_Fragment,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = {
  class: "ptka-shell",
  "data-theme": "dark"
};
const _hoisted_2 = { class: "ptka-header-bar" };
const _hoisted_3 = { class: "ptka-header-brand" };
const _hoisted_4 = { class: "ptka-header-title" };
const _hoisted_5 = { class: "d-flex align-center ga-1" };
const _hoisted_6 = { class: "ptka-main-pane" };
const _hoisted_7 = { class: "ptka-card mb-3" };
const _hoisted_8 = { class: "ptka-stats-row mb-3" };
const _hoisted_9 = { class: "ptka-stat-item" };
const _hoisted_10 = { class: "ptka-stat-value" };
const _hoisted_11 = { class: "ptka-stat-item is-error" };
const _hoisted_12 = { class: "ptka-stat-value" };
const _hoisted_13 = { class: "ptka-stat-item is-warning" };
const _hoisted_14 = { class: "ptka-stat-label" };
const _hoisted_15 = { class: "ptka-stat-value" };
const _hoisted_16 = { class: "ptka-stat-item is-success" };
const _hoisted_17 = { class: "ptka-stat-value" };
const _hoisted_18 = { class: "d-flex align-center justify-space-between flex-wrap ga-2" };
const _hoisted_19 = { class: "ptka-meta-text" };
const _hoisted_20 = { class: "d-flex align-center flex-wrap ga-2" };
const _hoisted_21 = {
  key: 1,
  class: "ptka-card mb-3"
};
const _hoisted_22 = { class: "ptka-grid-4 mb-3" };
const _hoisted_23 = { class: "d-flex justify-end ga-2" };
const _hoisted_24 = {
  key: 2,
  class: "ptka-card text-center py-8"
};
const _hoisted_25 = {
  key: 3,
  class: "ptka-site-list"
};
const _hoisted_26 = { class: "ptka-site-main" };
const _hoisted_27 = { class: "ptka-site-info" };
const _hoisted_28 = { class: "d-flex align-center flex-wrap ga-2 mb-1" };
const _hoisted_29 = { class: "ptka-site-name" };
const _hoisted_30 = { class: "ptka-meta-text" };
const _hoisted_31 = ["href"];
const _hoisted_32 = { key: 1 };
const _hoisted_33 = { key: 2 };
const _hoisted_34 = { class: "ptka-site-actions" };
const _hoisted_35 = {
  key: 0,
  class: "ptka-edit-box mt-3"
};
const _hoisted_36 = { class: "ptka-grid-4 mb-2" };
const _hoisted_37 = { class: "d-flex align-center justify-space-between px-2" };
const _hoisted_38 = { class: "d-flex justify-end ga-2" };

const {onMounted,reactive,ref} = await importShared('vue');



const _sfc_main = {
  __name: 'Page',
  props: {
  api: { type: Object, required: true },
},
  emits: ['close', 'switch'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const loading = ref(false);
const busyAction = ref('');
const showAddForm = ref(false);
const editingKey = ref('');
const lastCheck = ref('');

const toast = reactive({ type: 'success', msg: '' });
const config = reactive({
  default_keepalive_days: 30,
  remind_before_days: 5,
});
const stats = reactive({
  total: 0,
  overdue: 0,
  warning: 0,
  safe: 0,
  disabled: 0,
});
const sites = ref([]);

const todayStr = () => new Date().toISOString().slice(0, 10);

const newSite = reactive({
  name: '',
  url: '',
  keepalive_days: 30,
  last_login_date: todayStr(),
});

const editDraft = reactive({
  keepalive_days: 30,
  last_login_date: todayStr(),
  enabled: true,
  note: '',
});

function applyPayload(data) {
  if (!data) return
  Object.assign(config, data.config || {});
  Object.assign(stats, data.stats || {});
  sites.value = Array.isArray(data.sites) ? data.sites : [];
  lastCheck.value = data.last_check || '';
  newSite.keepalive_days = config.default_keepalive_days || 30;
}

function showToast(ok, msg) {
  toast.type = ok ? 'success' : 'error';
  toast.msg = msg || '';
}

async function loadStatus() {
  loading.value = true;
  try {
    const res = await props.api.get('plugin/PTKeepAlive/status');
    if (res?.success) applyPayload(res.data);
  } catch (err) {
    showToast(false, `加载失败: ${err?.message || err}`);
  } finally {
    loading.value = false;
  }
}

async function syncMpSites() {
  busyAction.value = 'sync';
  try {
    const res = await props.api.post('plugin/PTKeepAlive/sync_sites');
    if (res?.success) applyPayload(res.data);
    showToast(Boolean(res?.success), res?.message || '同步完成');
  } finally {
    busyAction.value = '';
  }
}

async function runCheckNow() {
  busyAction.value = 'check';
  try {
    const res = await props.api.post('plugin/PTKeepAlive/check_now');
    if (res?.success) applyPayload(res.data);
    showToast(Boolean(res?.success), res?.message || '检查完成');
  } finally {
    busyAction.value = '';
  }
}

async function checkinOne(key) {
  busyAction.value = `checkin:${key}`;
  try {
    const res = await props.api.post('plugin/PTKeepAlive/checkin', { key });
    if (res?.success) applyPayload(res.data);
    showToast(Boolean(res?.success), res?.message);
  } finally {
    busyAction.value = '';
  }
}

async function checkinAll() {
  busyAction.value = 'checkin_all';
  try {
    const res = await props.api.post('plugin/PTKeepAlive/checkin', { all: true });
    if (res?.success) applyPayload(res.data);
    showToast(Boolean(res?.success), res?.message);
  } finally {
    busyAction.value = '';
  }
}

async function addCustomSite() {
  if (!newSite.name.trim()) {
    showToast(false, '请填写站点名称');
    return
  }
  busyAction.value = 'add';
  try {
    const res = await props.api.post('plugin/PTKeepAlive/add_site', { ...newSite });
    if (res?.success) {
      applyPayload(res.data);
      newSite.name = '';
      newSite.url = '';
      newSite.last_login_date = todayStr();
      showAddForm.value = false;
    }
    showToast(Boolean(res?.success), res?.message);
  } finally {
    busyAction.value = '';
  }
}

function toggleEdit(site) {
  if (editingKey.value === site.key) {
    editingKey.value = '';
    return
  }
  editingKey.value = site.key;
  editDraft.keepalive_days = site.keepalive_days;
  editDraft.last_login_date = site.last_login_date;
  editDraft.enabled = Boolean(site.enabled);
  editDraft.note = site.note || '';
}

async function saveEdit(key) {
  busyAction.value = `save:${key}`;
  try {
    const res = await props.api.post('plugin/PTKeepAlive/update_site', {
      key,
      ...editDraft,
    });
    if (res?.success) {
      applyPayload(res.data);
      editingKey.value = '';
    }
    showToast(Boolean(res?.success), res?.message);
  } finally {
    busyAction.value = '';
  }
}

async function deleteSite(site) {
  busyAction.value = `del:${site.key}`;
  try {
    const res = await props.api.post('plugin/PTKeepAlive/delete_site', { key: site.key });
    if (res?.success) applyPayload(res.data);
    showToast(Boolean(res?.success), res?.message);
  } finally {
    busyAction.value = '';
  }
}

function statusColor(status) {
  if (status === 'overdue') return 'error'
  if (status === 'warning') return 'warning'
  if (status === 'safe') return 'success'
  return 'grey'
}

function statusBadgeText(site) {
  if (site.status === 'disabled') return '已停用'
  if (site.days_remaining < 0) return `已逾期 ${Math.abs(site.days_remaining)} 天`
  if (site.days_remaining === 0) return '今日到期'
  return `还剩 ${site.days_remaining} 天`
}

onMounted(loadStatus);

return (_ctx, _cache) => {
  const _component_v_chip = _resolveComponent("v-chip");
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_progress_linear = _resolveComponent("v-progress-linear");
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createVNode(_component_v_theme_provider, {
      theme: "dark",
      class: "ptka-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_2, [
          _createElementVNode("div", _hoisted_3, [
            _cache[17] || (_cache[17] = _createElementVNode("div", { class: "ptka-brand-badge" }, "PT", -1)),
            _createElementVNode("div", null, [
              _cache[16] || (_cache[16] = _createElementVNode("div", { class: "ptka-eyebrow" }, "PT KEEP-ALIVE · DASHBOARD", -1)),
              _createElementVNode("div", _hoisted_4, [
                _cache[15] || (_cache[15] = _createTextVNode(" PT站保活提醒 ", -1)),
                (stats.overdue > 0)
                  ? (_openBlock(), _createBlock(_component_v_chip, {
                      key: 0,
                      size: "x-small",
                      color: "error",
                      variant: "tonal",
                      class: "ms-2"
                    }, {
                      default: _withCtx(() => [
                        _createTextVNode(_toDisplayString(stats.overdue) + " 逾期 ", 1)
                      ]),
                      _: 1
                    }))
                  : _createCommentVNode("", true),
                (stats.warning > 0)
                  ? (_openBlock(), _createBlock(_component_v_chip, {
                      key: 1,
                      size: "x-small",
                      color: "warning",
                      variant: "tonal",
                      class: "ms-1"
                    }, {
                      default: _withCtx(() => [
                        _createTextVNode(_toDisplayString(stats.warning) + " 临期 ", 1)
                      ]),
                      _: 1
                    }))
                  : _createCommentVNode("", true),
                (stats.overdue === 0 && stats.warning === 0)
                  ? (_openBlock(), _createBlock(_component_v_chip, {
                      key: 2,
                      size: "x-small",
                      color: "success",
                      variant: "tonal",
                      class: "ms-2"
                    }, {
                      default: _withCtx(() => [...(_cache[14] || (_cache[14] = [
                        _createTextVNode(" 全部安全 ", -1)
                      ]))]),
                      _: 1
                    }))
                  : _createCommentVNode("", true)
              ])
            ])
          ]),
          _createElementVNode("div", _hoisted_5, [
            _createVNode(_component_v_btn, {
              icon: "mdi-refresh",
              size: "small",
              variant: "text",
              loading: loading.value,
              "aria-label": "刷新",
              onClick: loadStatus
            }, null, 8, ["loading"]),
            _createVNode(_component_v_btn, {
              icon: "mdi-close",
              size: "small",
              variant: "text",
              "aria-label": "关闭",
              onClick: _cache[0] || (_cache[0] = $event => (emit('close')))
            })
          ])
        ]),
        _createElementVNode("div", _hoisted_6, [
          (toast.msg)
            ? (_openBlock(), _createBlock(_component_v_alert, {
                key: 0,
                type: toast.type,
                variant: "tonal",
                density: "compact",
                closable: "",
                class: "mb-3",
                "onClick:close": _cache[1] || (_cache[1] = $event => (toast.msg = ''))
              }, {
                default: _withCtx(() => [
                  _createTextVNode(_toDisplayString(toast.msg), 1)
                ]),
                _: 1
              }, 8, ["type"]))
            : _createCommentVNode("", true),
          _createElementVNode("div", _hoisted_7, [
            _createElementVNode("div", _hoisted_8, [
              _createElementVNode("div", _hoisted_9, [
                _cache[18] || (_cache[18] = _createElementVNode("span", { class: "ptka-stat-label" }, "监控站点", -1)),
                _createElementVNode("strong", _hoisted_10, _toDisplayString(stats.total), 1)
              ]),
              _createElementVNode("div", _hoisted_11, [
                _cache[19] || (_cache[19] = _createElementVNode("span", { class: "ptka-stat-label" }, "已逾期 / 今日到期", -1)),
                _createElementVNode("strong", _hoisted_12, _toDisplayString(stats.overdue), 1)
              ]),
              _createElementVNode("div", _hoisted_13, [
                _createElementVNode("span", _hoisted_14, "临期提醒（≤" + _toDisplayString(config.remind_before_days) + "天）", 1),
                _createElementVNode("strong", _hoisted_15, _toDisplayString(stats.warning), 1)
              ]),
              _createElementVNode("div", _hoisted_16, [
                _cache[20] || (_cache[20] = _createElementVNode("span", { class: "ptka-stat-label" }, "安全", -1)),
                _createElementVNode("strong", _hoisted_17, _toDisplayString(stats.safe), 1)
              ])
            ]),
            _createElementVNode("div", _hoisted_18, [
              _createElementVNode("div", _hoisted_19, " 最近巡检：" + _toDisplayString(lastCheck.value || '尚未巡检') + " · 默认周期 " + _toDisplayString(config.default_keepalive_days) + " 天 ", 1),
              _createElementVNode("div", _hoisted_20, [
                _createVNode(_component_v_btn, {
                  size: "small",
                  color: "primary",
                  variant: "elevated",
                  "prepend-icon": "mdi-bell-check-outline",
                  loading: busyAction.value === 'check',
                  onClick: runCheckNow
                }, {
                  default: _withCtx(() => [...(_cache[21] || (_cache[21] = [
                    _createTextVNode(" 立即检查提醒 ", -1)
                  ]))]),
                  _: 1
                }, 8, ["loading"]),
                _createVNode(_component_v_btn, {
                  size: "small",
                  color: "info",
                  variant: "tonal",
                  "prepend-icon": "mdi-sync",
                  loading: busyAction.value === 'sync',
                  onClick: syncMpSites
                }, {
                  default: _withCtx(() => [...(_cache[22] || (_cache[22] = [
                    _createTextVNode(" 同步 MP 站点 ", -1)
                  ]))]),
                  _: 1
                }, 8, ["loading"]),
                _createVNode(_component_v_btn, {
                  size: "small",
                  color: "success",
                  variant: "tonal",
                  "prepend-icon": "mdi-check-all",
                  loading: busyAction.value === 'checkin_all',
                  onClick: checkinAll
                }, {
                  default: _withCtx(() => [...(_cache[23] || (_cache[23] = [
                    _createTextVNode(" 全部已登录 ", -1)
                  ]))]),
                  _: 1
                }, 8, ["loading"]),
                _createVNode(_component_v_btn, {
                  size: "small",
                  color: "secondary",
                  variant: "tonal",
                  "prepend-icon": "mdi-plus",
                  onClick: _cache[2] || (_cache[2] = $event => (showAddForm.value = !showAddForm.value))
                }, {
                  default: _withCtx(() => [...(_cache[24] || (_cache[24] = [
                    _createTextVNode(" 添加站点 ", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_btn, {
                  size: "small",
                  variant: "outlined",
                  "prepend-icon": "mdi-cog-outline",
                  onClick: _cache[3] || (_cache[3] = $event => (emit('switch')))
                }, {
                  default: _withCtx(() => [...(_cache[25] || (_cache[25] = [
                    _createTextVNode(" 插件设置 ", -1)
                  ]))]),
                  _: 1
                })
              ])
            ])
          ]),
          (showAddForm.value)
            ? (_openBlock(), _createElementBlock("div", _hoisted_21, [
                _cache[28] || (_cache[28] = _createElementVNode("div", { class: "ptka-section-title mb-3" }, "添加自定义 PT 站点", -1)),
                _createElementVNode("div", _hoisted_22, [
                  _createVNode(_component_v_text_field, {
                    modelValue: newSite.name,
                    "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((newSite.name) = $event)),
                    label: "站点名称",
                    placeholder: "例如：HDHome",
                    variant: "outlined",
                    density: "compact",
                    "hide-details": ""
                  }, null, 8, ["modelValue"]),
                  _createVNode(_component_v_text_field, {
                    modelValue: newSite.url,
                    "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((newSite.url) = $event)),
                    label: "站点网址",
                    placeholder: "https://...",
                    variant: "outlined",
                    density: "compact",
                    "hide-details": ""
                  }, null, 8, ["modelValue"]),
                  _createVNode(_component_v_text_field, {
                    modelValue: newSite.keepalive_days,
                    "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((newSite.keepalive_days) = $event)),
                    modelModifiers: { number: true },
                    type: "number",
                    min: "1",
                    max: "3650",
                    label: "保活周期（天）",
                    variant: "outlined",
                    density: "compact",
                    "hide-details": ""
                  }, null, 8, ["modelValue"]),
                  _createVNode(_component_v_text_field, {
                    modelValue: newSite.last_login_date,
                    "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((newSite.last_login_date) = $event)),
                    type: "date",
                    label: "上次登录日期",
                    variant: "outlined",
                    density: "compact",
                    "hide-details": ""
                  }, null, 8, ["modelValue"])
                ]),
                _createElementVNode("div", _hoisted_23, [
                  _createVNode(_component_v_btn, {
                    size: "small",
                    variant: "text",
                    onClick: _cache[8] || (_cache[8] = $event => (showAddForm.value = false))
                  }, {
                    default: _withCtx(() => [...(_cache[26] || (_cache[26] = [
                      _createTextVNode("取消", -1)
                    ]))]),
                    _: 1
                  }),
                  _createVNode(_component_v_btn, {
                    size: "small",
                    color: "primary",
                    variant: "elevated",
                    loading: busyAction.value === 'add',
                    onClick: addCustomSite
                  }, {
                    default: _withCtx(() => [...(_cache[27] || (_cache[27] = [
                      _createTextVNode(" 确认添加 ", -1)
                    ]))]),
                    _: 1
                  }, 8, ["loading"])
                ])
              ]))
            : _createCommentVNode("", true),
          (sites.value.length === 0)
            ? (_openBlock(), _createElementBlock("div", _hoisted_24, [...(_cache[29] || (_cache[29] = [
                _createElementVNode("div", { class: "text-body-1 mb-2" }, "暂无监控站点", -1),
                _createElementVNode("div", { class: "ptka-meta-text mb-3" }, "点击上方「同步 MP 站点」一键导入，或「添加站点」手动录入。", -1)
              ]))]))
            : (_openBlock(), _createElementBlock("div", _hoisted_25, [
                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(sites.value, (site) => {
                  return (_openBlock(), _createElementBlock("div", {
                    key: site.key,
                    class: _normalizeClass(["ptka-site-card", `status-${site.status}`])
                  }, [
                    _createElementVNode("div", _hoisted_26, [
                      _createElementVNode("div", _hoisted_27, [
                        _createElementVNode("div", _hoisted_28, [
                          _createElementVNode("span", _hoisted_29, _toDisplayString(site.name), 1),
                          _createVNode(_component_v_chip, {
                            size: "x-small",
                            variant: "outlined",
                            color: "info"
                          }, {
                            default: _withCtx(() => [
                              _createTextVNode(_toDisplayString(site.source === 'mp' ? 'MP' : '自定义'), 1)
                            ]),
                            _: 2
                          }, 1024),
                          _createVNode(_component_v_chip, {
                            size: "x-small",
                            color: statusColor(site.status),
                            variant: "tonal"
                          }, {
                            default: _withCtx(() => [
                              _createTextVNode(_toDisplayString(statusBadgeText(site)), 1)
                            ]),
                            _: 2
                          }, 1032, ["color"])
                        ]),
                        _createElementVNode("div", _hoisted_30, [
                          (site.url)
                            ? (_openBlock(), _createElementBlock("a", {
                                key: 0,
                                href: site.url,
                                target: "_blank",
                                rel: "noopener noreferrer",
                                class: "ptka-link"
                              }, _toDisplayString(site.domain || site.url), 9, _hoisted_31))
                            : (_openBlock(), _createElementBlock("span", _hoisted_32, _toDisplayString(site.domain || '未填写网址'), 1)),
                          _createTextVNode(" · 上次登录：" + _toDisplayString(site.last_login_date) + " · 已过 " + _toDisplayString(site.days_elapsed) + " / " + _toDisplayString(site.keepalive_days) + " 天 ", 1),
                          (site.note)
                            ? (_openBlock(), _createElementBlock("span", _hoisted_33, " · " + _toDisplayString(site.note), 1))
                            : _createCommentVNode("", true)
                        ])
                      ]),
                      _createElementVNode("div", _hoisted_34, [
                        _createVNode(_component_v_btn, {
                          size: "small",
                          color: "success",
                          variant: "tonal",
                          "prepend-icon": "mdi-check",
                          loading: busyAction.value === `checkin:${site.key}`,
                          onClick: $event => (checkinOne(site.key))
                        }, {
                          default: _withCtx(() => [...(_cache[30] || (_cache[30] = [
                            _createTextVNode(" 刚登录 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["loading", "onClick"]),
                        _createVNode(_component_v_btn, {
                          size: "small",
                          variant: "text",
                          icon: "mdi-pencil-outline",
                          "aria-label": "编辑",
                          onClick: $event => (toggleEdit(site))
                        }, null, 8, ["onClick"]),
                        _createVNode(_component_v_btn, {
                          size: "small",
                          variant: "text",
                          color: "error",
                          icon: "mdi-delete-outline",
                          "aria-label": "删除",
                          onClick: $event => (deleteSite(site))
                        }, null, 8, ["onClick"])
                      ])
                    ]),
                    _createVNode(_component_v_progress_linear, {
                      "model-value": site.progress,
                      color: statusColor(site.status),
                      height: "5",
                      rounded: "",
                      class: "mt-2"
                    }, null, 8, ["model-value", "color"]),
                    (editingKey.value === site.key)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_35, [
                          _createElementVNode("div", _hoisted_36, [
                            _createVNode(_component_v_text_field, {
                              modelValue: editDraft.keepalive_days,
                              "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((editDraft.keepalive_days) = $event)),
                              modelModifiers: { number: true },
                              type: "number",
                              min: "1",
                              max: "3650",
                              label: "保活周期（天）",
                              variant: "outlined",
                              density: "compact",
                              "hide-details": ""
                            }, null, 8, ["modelValue"]),
                            _createVNode(_component_v_text_field, {
                              modelValue: editDraft.last_login_date,
                              "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((editDraft.last_login_date) = $event)),
                              type: "date",
                              label: "上次登录日期",
                              variant: "outlined",
                              density: "compact",
                              "hide-details": ""
                            }, null, 8, ["modelValue"]),
                            _createVNode(_component_v_text_field, {
                              modelValue: editDraft.note,
                              "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((editDraft.note) = $event)),
                              label: "备注",
                              placeholder: "如：需网页登录",
                              variant: "outlined",
                              density: "compact",
                              "hide-details": ""
                            }, null, 8, ["modelValue"]),
                            _createElementVNode("div", _hoisted_37, [
                              _cache[31] || (_cache[31] = _createElementVNode("span", { class: "text-caption" }, "参与保活监控", -1)),
                              _createVNode(_component_v_switch, {
                                modelValue: editDraft.enabled,
                                "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((editDraft.enabled) = $event)),
                                color: "primary",
                                "hide-details": "",
                                density: "compact"
                              }, null, 8, ["modelValue"])
                            ])
                          ]),
                          _createElementVNode("div", _hoisted_38, [
                            _createVNode(_component_v_btn, {
                              size: "x-small",
                              variant: "text",
                              onClick: _cache[13] || (_cache[13] = $event => (editingKey.value = ''))
                            }, {
                              default: _withCtx(() => [...(_cache[32] || (_cache[32] = [
                                _createTextVNode("取消", -1)
                              ]))]),
                              _: 1
                            }),
                            _createVNode(_component_v_btn, {
                              size: "x-small",
                              color: "primary",
                              variant: "elevated",
                              loading: busyAction.value === `save:${site.key}`,
                              onClick: $event => (saveEdit(site.key))
                            }, {
                              default: _withCtx(() => [...(_cache[33] || (_cache[33] = [
                                _createTextVNode(" 保存修改 ", -1)
                              ]))]),
                              _: 1
                            }, 8, ["loading", "onClick"])
                          ])
                        ]))
                      : _createCommentVNode("", true)
                  ], 2))
                }), 128))
              ]))
        ])
      ]),
      _: 1
    })
  ]))
}
}

};
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-f6398274"]]);

export { Page as default };
