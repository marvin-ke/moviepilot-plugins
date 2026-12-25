import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementBlock:_createElementBlock,renderList:_renderList,Fragment:_Fragment,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = ["data-theme"];
const _hoisted_2 = { class: "ms-page-header" };
const _hoisted_3 = { class: "ms-header-brand" };
const _hoisted_4 = { class: "ms-page-title" };
const _hoisted_5 = { class: "d-flex align-center ga-2" };
const _hoisted_6 = { class: "ms-page-body" };
const _hoisted_7 = { class: "ms-toolbar mb-3" };
const _hoisted_8 = { class: "ms-subnote" };
const _hoisted_9 = { class: "d-flex align-center flex-wrap ga-2" };
const _hoisted_10 = { class: "ms-stats-grid mb-4" };
const _hoisted_11 = { class: "ms-stat-card" };
const _hoisted_12 = { class: "ms-stat-card" };
const _hoisted_13 = { class: "ms-stat-card" };
const _hoisted_14 = { class: "ms-stat-card" };
const _hoisted_15 = { class: "ms-history-card" };
const _hoisted_16 = { class: "ms-history-title" };
const _hoisted_17 = {
  key: 0,
  class: "ms-empty-state"
};
const _hoisted_18 = {
  key: 1,
  class: "ms-history-list"
};
const _hoisted_19 = { class: "ms-history-item__top" };
const _hoisted_20 = { class: "ms-history-item__meta" };
const _hoisted_21 = { class: "ms-history-time" };
const _hoisted_22 = { class: "ms-history-tag" };
const _hoisted_23 = { class: "ms-history-summary" };
const _hoisted_24 = {
  key: 0,
  class: "ms-history-chips-wrap"
};
const _hoisted_25 = { class: "ms-page-footer" };
const _hoisted_26 = { class: "d-flex align-center ga-3" };

const {computed,onBeforeUnmount,onMounted,ref} = await importShared('vue');



const _sfc_main = {
  __name: 'Page',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaServerManager' },
},
  emits: ['action', 'switch', 'close'],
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
  el.style.maxWidth = 'min(1280px, 95vw)';
  el.style.width = 'min(1280px, 95vw)';
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth;
  dialogContentEl.style.width = prevWidth;
  dialogContentEl = null;
}

const loading = ref(false);
const running = ref(false);
const actionBusy = ref('');
const actionMsg = ref('');
const actionType = ref('info');
const stats = ref({});
const history = ref([]);
const cooldownCount = ref(0);
const cursorCount = ref(0);
const expandedItems = ref({});

function toggleExpand(key) {
  expandedItems.value[key] = !expandedItems.value[key];
}

function statusColor(status) {
  if (status === 'success') return 'success'
  if (status === 'partial') return 'warning'
  if (status === 'failed') return 'error'
  return 'default'
}

function statusLabel(status) {
  if (status === 'success') return '成功'
  if (status === 'partial') return '部分失败'
  if (status === 'failed') return '失败'
  return '跳过'
}

async function fetchStatus() {
  if (!props.api?.get) return
  loading.value = true;
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`);
    if (res && res.success) {
      running.value = Boolean(res.running);
      stats.value = res.stats || {};
      history.value = Array.isArray(res.history) ? res.history : [];
      cooldownCount.value = Number(res.cooldown_count || 0);
      cursorCount.value = Number(res.cursor_count || 0);
    }
  } catch (err) {
    actionType.value = 'error';
    actionMsg.value = `读取数据失败：${err?.message || err}`;
  } finally {
    loading.value = false;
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
      await fetchStatus();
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

onMounted(() => {
  hostTheme.value = detectTheme();
  if (typeof MutationObserver !== 'undefined' && typeof document !== 'undefined') {
    themeObserver = new MutationObserver(() => { hostTheme.value = detectTheme(); });
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-mp-shell-theme'] });
    if (document.body) themeObserver.observe(document.body, { attributes: true, attributeFilter: ['class'] });
  }
  expandHostDialog();
  void fetchStatus();
});

onBeforeUnmount(() => {
  themeObserver?.disconnect();
  restoreHostDialog();
});

return (_ctx, _cache) => {
  const _component_v_chip = _resolveComponent("v-chip");
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", {
    ref_key: "rootRef",
    ref: rootRef,
    class: "ms-page-shell",
    "data-theme": theme.value
  }, [
    _createVNode(_component_v_theme_provider, {
      theme: theme.value,
      class: "ms-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_2, [
          _createElementVNode("div", _hoisted_3, [
            _cache[10] || (_cache[10] = _createElementVNode("div", { class: "ms-brand-badge" }, "MS", -1)),
            _createElementVNode("div", null, [
              _cache[9] || (_cache[9] = _createElementVNode("div", { class: "ms-eyebrow" }, "MEDIA SERVER MANAGER · STATUS", -1)),
              _createElementVNode("div", _hoisted_4, [
                _cache[8] || (_cache[8] = _createTextVNode(" 元数据刷新 - 运行数据 ", -1)),
                _createVNode(_component_v_chip, {
                  size: "x-small",
                  color: running.value ? 'info' : 'success',
                  variant: "tonal",
                  class: "ms-2"
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(running.value ? '运行中' : '空闲'), 1)
                  ]),
                  _: 1
                }, 8, ["color"])
              ])
            ])
          ]),
          _createElementVNode("div", _hoisted_5, [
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
        _createElementVNode("div", _hoisted_6, [
          _createElementVNode("div", _hoisted_7, [
            _createElementVNode("span", _hoisted_8, " 最近运行时间：" + _toDisplayString(stats.value.last_run_at || '暂无记录') + " · 最多保留最近 30 次执行记录与每次更新明细 ", 1),
            _createElementVNode("div", _hoisted_9, [
              _createVNode(_component_v_btn, {
                size: "small",
                color: "primary",
                variant: "tonal",
                "prepend-icon": "mdi-play-circle-outline",
                loading: actionBusy.value === 'run_now',
                onClick: _cache[2] || (_cache[2] = $event => (runAction('run_now', '立即执行')))
              }, {
                default: _withCtx(() => [...(_cache[11] || (_cache[11] = [
                  _createTextVNode(" 立即执行 ", -1)
                ]))]),
                _: 1
              }, 8, ["loading"]),
              _createVNode(_component_v_btn, {
                size: "small",
                variant: "outlined",
                "prepend-icon": "mdi-broom",
                loading: actionBusy.value === 'clear_cooldown',
                onClick: _cache[3] || (_cache[3] = $event => (runAction('clear_cooldown', '清空冷却/游标')))
              }, {
                default: _withCtx(() => [...(_cache[12] || (_cache[12] = [
                  _createTextVNode(" 清空冷却/游标 ", -1)
                ]))]),
                _: 1
              }, 8, ["loading"]),
              _createVNode(_component_v_btn, {
                size: "small",
                variant: "text",
                "prepend-icon": "mdi-delete-outline",
                loading: actionBusy.value === 'clear_history',
                onClick: _cache[4] || (_cache[4] = $event => (runAction('clear_history', '清空历史')))
              }, {
                default: _withCtx(() => [...(_cache[13] || (_cache[13] = [
                  _createTextVNode(" 清空历史 ", -1)
                ]))]),
                _: 1
              }, 8, ["loading"])
            ])
          ]),
          (actionMsg.value)
            ? (_openBlock(), _createBlock(_component_v_alert, {
                key: 0,
                class: "mb-3",
                type: actionType.value,
                variant: "tonal",
                density: "compact",
                closable: "",
                "onClick:close": _cache[5] || (_cache[5] = $event => (actionMsg.value = ''))
              }, {
                default: _withCtx(() => [
                  _createTextVNode(_toDisplayString(actionMsg.value), 1)
                ]),
                _: 1
              }, 8, ["type"]))
            : _createCommentVNode("", true),
          _createElementVNode("div", _hoisted_10, [
            _createElementVNode("div", _hoisted_11, [
              _cache[14] || (_cache[14] = _createElementVNode("span", null, "累计运行", -1)),
              _createElementVNode("strong", null, _toDisplayString(stats.value.total_runs || 0), 1)
            ]),
            _createElementVNode("div", _hoisted_12, [
              _cache[15] || (_cache[15] = _createElementVNode("span", null, "累计刷新", -1)),
              _createElementVNode("strong", null, _toDisplayString(stats.value.total_refreshed || 0), 1)
            ]),
            _createElementVNode("div", _hoisted_13, [
              _cache[16] || (_cache[16] = _createElementVNode("span", null, "跳过完整 / 冷却", -1)),
              _createElementVNode("strong", null, _toDisplayString(stats.value.total_skipped || 0), 1)
            ]),
            _createElementVNode("div", _hoisted_14, [
              _cache[17] || (_cache[17] = _createElementVNode("span", null, "冷却缓存 / 游标", -1)),
              _createElementVNode("strong", null, _toDisplayString(cooldownCount.value) + " / " + _toDisplayString(cursorCount.value), 1)
            ])
          ]),
          _createElementVNode("div", _hoisted_15, [
            _createElementVNode("div", _hoisted_16, [
              _createVNode(_component_v_icon, {
                icon: "mdi-history",
                size: "18",
                color: "primary",
                class: "me-2"
              }),
              _createTextVNode(" 历史更新记录（" + _toDisplayString(history.value.length) + " 条） ", 1)
            ]),
            (!history.value.length)
              ? (_openBlock(), _createElementBlock("div", _hoisted_17, " 暂无刷新历史记录，可点击上方「立即执行」或等待定时 / 入库事件触发。 "))
              : (_openBlock(), _createElementBlock("div", _hoisted_18, [
                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(history.value, (item, idx) => {
                    return (_openBlock(), _createElementBlock("div", {
                      key: `${item.time}-${idx}`,
                      class: "ms-history-item"
                    }, [
                      _createElementVNode("div", _hoisted_19, [
                        _createElementVNode("div", _hoisted_20, [
                          _createVNode(_component_v_chip, {
                            size: "x-small",
                            color: statusColor(item.status),
                            variant: "tonal"
                          }, {
                            default: _withCtx(() => [
                              _createTextVNode(_toDisplayString(statusLabel(item.status)), 1)
                            ]),
                            _: 2
                          }, 1032, ["color"]),
                          _createElementVNode("span", _hoisted_21, _toDisplayString(item.time), 1),
                          _createElementVNode("span", _hoisted_22, _toDisplayString(item.trigger) + " · " + _toDisplayString(item.mode), 1)
                        ]),
                        _createElementVNode("div", _hoisted_23, _toDisplayString(item.summary) + "（" + _toDisplayString(item.duration_s ?? '-') + "s） ", 1)
                      ]),
                      (Array.isArray(item.items) && item.items.length)
                        ? (_openBlock(), _createElementBlock("div", _hoisted_24, [
                            _createElementVNode("div", {
                              class: _normalizeClass(["ms-history-chips", { 'is-collapsed': item.items.length > 5 && !expandedItems.value[`${item.time}-${idx}`] }])
                            }, [
                              (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(item.items, (label, li) => {
                                return (_openBlock(), _createBlock(_component_v_chip, {
                                  key: `${idx}-${li}`,
                                  size: "x-small",
                                  variant: "outlined"
                                }, {
                                  default: _withCtx(() => [
                                    _createTextVNode(_toDisplayString(label), 1)
                                  ]),
                                  _: 2
                                }, 1024))
                              }), 128))
                            ], 2),
                            (item.items.length > 5)
                              ? (_openBlock(), _createBlock(_component_v_chip, {
                                  key: 0,
                                  size: "x-small",
                                  color: "primary",
                                  variant: "tonal",
                                  class: "ms-expand-chip",
                                  onClick: $event => (toggleExpand(`${item.time}-${idx}`))
                                }, {
                                  default: _withCtx(() => [
                                    _createTextVNode(_toDisplayString(expandedItems.value[`${item.time}-${idx}`] ? '收起' : `展开全部 (${item.items.length})`), 1)
                                  ]),
                                  _: 2
                                }, 1032, ["onClick"]))
                              : _createCommentVNode("", true)
                          ]))
                        : _createCommentVNode("", true)
                    ]))
                  }), 128))
                ]))
          ])
        ]),
        _createElementVNode("div", _hoisted_25, [
          _createVNode(_component_v_btn, {
            color: "info",
            variant: "tonal",
            "prepend-icon": "mdi-refresh",
            loading: loading.value,
            onClick: fetchStatus
          }, {
            default: _withCtx(() => [...(_cache[18] || (_cache[18] = [
              _createTextVNode(" 刷新 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]),
          _createElementVNode("div", _hoisted_26, [
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[6] || (_cache[6] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[19] || (_cache[19] = [
                _createTextVNode("关闭", -1)
              ]))]),
              _: 1
            }),
            _createVNode(_component_v_btn, {
              color: "primary",
              variant: "elevated",
              "prepend-icon": "mdi-cog-outline",
              onClick: _cache[7] || (_cache[7] = $event => (emit('switch')))
            }, {
              default: _withCtx(() => [...(_cache[20] || (_cache[20] = [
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
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-5e8410b3"]]);

export { Page as default };
