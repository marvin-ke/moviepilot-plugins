import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,resolveComponent:_resolveComponent,createVNode:_createVNode,createTextVNode:_createTextVNode,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,toDisplayString:_toDisplayString,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = { class: "p115-header-bar" };
const _hoisted_2 = { class: "d-flex align-center ga-2" };
const _hoisted_3 = { class: "p115-main-pane" };
const _hoisted_4 = { class: "p115-card mb-3" };
const _hoisted_5 = { class: "p115-auth-row" };
const _hoisted_6 = { class: "p115-switch-box" };
const _hoisted_7 = { class: "p115-qr-box" };
const _hoisted_8 = { class: "mt-4" };
const _hoisted_9 = { class: "p115-card mb-3" };
const _hoisted_10 = { class: "p115-switch-box mb-3" };
const _hoisted_11 = { class: "p115-footer-bar" };
const _hoisted_12 = { class: "d-flex ga-3" };
const _hoisted_13 = { class: "d-flex justify-space-between align-center mb-1" };
const _hoisted_14 = { class: "text-caption text-medium-emphasis mb-4" };
const _hoisted_15 = { class: "d-flex justify-center mb-4" };
const _hoisted_16 = {
  class: "bg-white pa-3 rounded-lg elevation-2",
  style: {"width":"236px","height":"236px","display":"flex","align-items":"center","justify-content":"center"}
};
const _hoisted_17 = ["src"];

const {onBeforeUnmount,onMounted,ref,watch} = await importShared('vue');



const _sfc_main = {
  __name: 'Config',
  props: {
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'P115DiskPro2' },
  sourcePluginId: { type: String, default: '' },
  nativeSubscribe: { type: Function, default: null },
},
  emits: ['save', 'close', 'switch'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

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
  el.style.maxWidth = 'min(1040px, 95vw)';
  el.style.width = 'min(1040px, 95vw)';
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth;
  dialogContentEl.style.width = prevWidth;
  dialogContentEl = null;
}

const clone = v => JSON.parse(JSON.stringify(v || {}));
const draft = ref({
  enabled: false,
  cookie: '',
  qr_app: '115ipad',
  timeout_enabled: true,
  timeout_default_connect: 30,
  timeout_default_pool: 15,
  timeout_default_read: 60,
  timeout_default_write: 60,
  timeout_slow_connect: 30,
  timeout_slow_pool: 15,
  timeout_slow_read: 300,
  timeout_slow_write: 300,
  ...clone(props.initialConfig),
});
if (!draft.value.qr_app || draft.value.qr_app === 'web') {
  draft.value.qr_app = props.initialConfig?.qr_app || '115ipad';
}

watch(() => props.initialConfig, val => {
  draft.value = {
    ...draft.value,
    ...clone(val),
  };
}, { deep: true });

const appOptions = [
  { title: '115_苹果平板端 (115ipad)', value: '115ipad' },
  { title: '115_苹果端 (115ios)', value: '115ios' },
  { title: '115_安卓端 (115android)', value: '115android' },
  { title: '115生活_苹果端 (ios)', value: 'ios' },
  { title: '115生活_安卓端 (android)', value: 'android' },
  { title: '115生活_安卓电视端 (tv)', value: 'tv' },
  { title: '115生活_微信小程序端 (wechatmini)', value: 'wechatmini' },
  { title: '115生活_支付宝小程序 (alipaymini)', value: 'alipaymini' },
  { title: '网页端 (web)', value: 'web' },
  { title: '安卓端 (qandroid)', value: 'qandroid' },
  { title: '鸿蒙端 (harmony)', value: 'harmony' },
];

const qrDialog = ref(false);
const qrBusy = ref(false);
const qrImg = ref('');
const qrStatus = ref('idle');
const qrMsg = ref('请扫码...');
let pollTimer = null;

function stopPoll() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

onMounted(() => expandHostDialog());
onBeforeUnmount(() => {
  stopPoll();
  restoreHostDialog();
});

async function startQrLogin() {
  if (!props.api?.post || qrBusy.value) return
  stopPoll();
  qrBusy.value = true;
  qrImg.value = '';
  qrStatus.value = 'loading';
  qrMsg.value = '正在获取二维码...';
  qrDialog.value = true;
  try {
    const app = draft.value.qr_app || '115ipad';
    const res = await props.api.post(`plugin/${props.pluginId}/qr_start?app=${encodeURIComponent(app)}`);
    if (res && res.success && res.img_b64) {
      qrImg.value = res.img_b64;
      qrStatus.value = res.status || 'waiting';
      qrMsg.value = res.message || '请扫码...';
      pollTimer = setInterval(pollQrStatus, 2000);
    } else {
      qrStatus.value = 'error';
      qrMsg.value = (res && res.message) || '获取二维码失败';
    }
  } catch (err) {
    qrStatus.value = 'error';
    qrMsg.value = `请求失败: ${err?.message || err}`;
  } finally {
    qrBusy.value = false;
  }
}

async function pollQrStatus() {
  if (!qrDialog.value || !props.api?.get) {
    stopPoll();
    return
  }
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/qr_status`);
    if (!res) return
    qrStatus.value = res.status || 'waiting';
    qrMsg.value = res.message || '请扫码...';
    if (res.status === 'success') {
      stopPoll();
      if (res.cookie) {
        draft.value.cookie = res.cookie;
        draft.value.enabled = true;
      }
      setTimeout(() => {
        qrDialog.value = false;
      }, 900);
    } else if (res.status === 'error') {
      stopPoll();
    }
  } catch {
    // ignore transient poll errors
  }
}

function closeQrDialog() {
  stopPoll();
  qrDialog.value = false;
}

function handleSave() {
  emit('save', clone(draft.value));
}

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_select = _resolveComponent("v-select");
  const _component_v_textarea = _resolveComponent("v-textarea");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_col = _resolveComponent("v-col");
  const _component_v_row = _resolveComponent("v-row");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_progress_circular = _resolveComponent("v-progress-circular");
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_card = _resolveComponent("v-card");
  const _component_v_dialog = _resolveComponent("v-dialog");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", {
    ref_key: "rootRef",
    ref: rootRef,
    class: "p115-config-shell",
    "data-theme": "dark"
  }, [
    _createVNode(_component_v_theme_provider, {
      theme: "dark",
      class: "p115-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_1, [
          _cache[17] || (_cache[17] = _createElementVNode("div", { class: "p115-header-brand" }, [
            _createElementVNode("div", { class: "p115-brand-badge" }, "115"),
            _createElementVNode("div", null, [
              _createElementVNode("div", { class: "p115-eyebrow" }, "115 CLOUD DISK PRO 2 · CONFIG"),
              _createElementVNode("div", { class: "p115-header-title" }, "115网盘Pro2 - 插件配置")
            ])
          ], -1)),
          _createElementVNode("div", _hoisted_2, [
            _createVNode(_component_v_btn, {
              icon: "mdi-close",
              size: "small",
              variant: "text",
              "aria-label": "关闭",
              onClick: _cache[0] || (_cache[0] = $event => (emit('close')))
            })
          ])
        ]),
        _createElementVNode("div", _hoisted_3, [
          _createElementVNode("div", _hoisted_4, [
            _cache[20] || (_cache[20] = _createElementVNode("div", { class: "p115-section-title mb-3" }, "账号授权与扫码登录", -1)),
            _createElementVNode("div", _hoisted_5, [
              _createElementVNode("div", _hoisted_6, [
                _cache[18] || (_cache[18] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "启用插件"),
                  _createElementVNode("span", null, "开启 115网盘Pro2 独立存储模块")
                ], -1)),
                _createVNode(_component_v_switch, {
                  modelValue: draft.value.enabled,
                  "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((draft.value.enabled) = $event)),
                  color: "primary",
                  "hide-details": ""
                }, null, 8, ["modelValue"])
              ]),
              _createElementVNode("div", _hoisted_7, [
                _createVNode(_component_v_select, {
                  modelValue: draft.value.qr_app,
                  "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((draft.value.qr_app) = $event)),
                  items: appOptions,
                  "item-title": "title",
                  "item-value": "value",
                  label: "扫码登录终端",
                  variant: "outlined",
                  density: "compact",
                  "hide-details": "",
                  class: "flex-grow-1"
                }, null, 8, ["modelValue"]),
                _createVNode(_component_v_btn, {
                  color: "primary",
                  variant: "elevated",
                  "prepend-icon": "mdi-qrcode-scan",
                  loading: qrBusy.value,
                  onClick: startQrLogin
                }, {
                  default: _withCtx(() => [...(_cache[19] || (_cache[19] = [
                    _createTextVNode(" 扫码 ", -1)
                  ]))]),
                  _: 1
                }, 8, ["loading"])
              ])
            ]),
            _createElementVNode("div", _hoisted_8, [
              _createVNode(_component_v_textarea, {
                modelValue: draft.value.cookie,
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((draft.value.cookie) = $event)),
                label: "115 Cookie",
                rows: "2",
                "auto-grow": "",
                clearable: "",
                variant: "outlined",
                hint: "可直接粘贴 Cookie，或上方选择终端后点「扫码」，扫码确认会自动填入并保存",
                "persistent-hint": ""
              }, null, 8, ["modelValue"])
            ])
          ]),
          _createElementVNode("div", _hoisted_9, [
            _createElementVNode("div", _hoisted_10, [
              _cache[21] || (_cache[21] = _createElementVNode("div", null, [
                _createElementVNode("strong", null, "启用超时控制"),
                _createElementVNode("span", null, "自定义普通接口与慢操作（秒传/上传/批量）的网络超时时间")
              ], -1)),
              _createVNode(_component_v_switch, {
                modelValue: draft.value.timeout_enabled,
                "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((draft.value.timeout_enabled) = $event)),
                color: "primary",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            (draft.value.timeout_enabled)
              ? (_openBlock(), _createBlock(_component_v_row, {
                  key: 0,
                  dense: ""
                }, {
                  default: _withCtx(() => [
                    _createVNode(_component_v_col, {
                      cols: "6",
                      md: "3"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_v_text_field, {
                          modelValue: draft.value.timeout_default_connect,
                          "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((draft.value.timeout_default_connect) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          label: "普通-连接超时(秒)",
                          variant: "outlined",
                          density: "compact"
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_v_col, {
                      cols: "6",
                      md: "3"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_v_text_field, {
                          modelValue: draft.value.timeout_default_pool,
                          "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((draft.value.timeout_default_pool) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          label: "普通-连接池超时(秒)",
                          variant: "outlined",
                          density: "compact"
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_v_col, {
                      cols: "6",
                      md: "3"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_v_text_field, {
                          modelValue: draft.value.timeout_default_read,
                          "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((draft.value.timeout_default_read) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          label: "普通-读取超时(秒)",
                          variant: "outlined",
                          density: "compact"
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_v_col, {
                      cols: "6",
                      md: "3"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_v_text_field, {
                          modelValue: draft.value.timeout_default_write,
                          "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((draft.value.timeout_default_write) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          label: "普通-写入超时(秒)",
                          variant: "outlined",
                          density: "compact"
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_v_col, {
                      cols: "6",
                      md: "3"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_v_text_field, {
                          modelValue: draft.value.timeout_slow_connect,
                          "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((draft.value.timeout_slow_connect) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          label: "慢操作-连接超时(秒)",
                          variant: "outlined",
                          density: "compact"
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_v_col, {
                      cols: "6",
                      md: "3"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_v_text_field, {
                          modelValue: draft.value.timeout_slow_pool,
                          "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((draft.value.timeout_slow_pool) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          label: "慢操作-连接池超时(秒)",
                          variant: "outlined",
                          density: "compact"
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_v_col, {
                      cols: "6",
                      md: "3"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_v_text_field, {
                          modelValue: draft.value.timeout_slow_read,
                          "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((draft.value.timeout_slow_read) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          label: "慢操作-读取超时(秒)",
                          variant: "outlined",
                          density: "compact"
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    }),
                    _createVNode(_component_v_col, {
                      cols: "6",
                      md: "3"
                    }, {
                      default: _withCtx(() => [
                        _createVNode(_component_v_text_field, {
                          modelValue: draft.value.timeout_slow_write,
                          "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((draft.value.timeout_slow_write) = $event)),
                          modelModifiers: { number: true },
                          type: "number",
                          label: "慢操作-写入超时(秒)",
                          variant: "outlined",
                          density: "compact"
                        }, null, 8, ["modelValue"])
                      ]),
                      _: 1
                    })
                  ]),
                  _: 1
                }))
              : _createCommentVNode("", true)
          ]),
          _createVNode(_component_v_alert, {
            type: "info",
            variant: "tonal",
            density: "compact"
          }, {
            default: _withCtx(() => [...(_cache[22] || (_cache[22] = [
              _createElementVNode("div", null, "• 所有操作均为 Cookie 接口调用，请确保 Cookie 有效", -1),
              _createElementVNode("div", null, "• 支持多账号隔离：如需第二个 115 账号可与「115网盘Pro」同时安装", -1)
            ]))]),
            _: 1
          })
        ]),
        _createElementVNode("div", _hoisted_11, [
          _createVNode(_component_v_btn, {
            color: "info",
            variant: "tonal",
            "prepend-icon": "mdi-database-eye-outline",
            onClick: _cache[13] || (_cache[13] = $event => (emit('switch')))
          }, {
            default: _withCtx(() => [...(_cache[23] || (_cache[23] = [
              _createTextVNode(" 查看数据 ", -1)
            ]))]),
            _: 1
          }),
          _createElementVNode("div", _hoisted_12, [
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[14] || (_cache[14] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[24] || (_cache[24] = [
                _createTextVNode("关闭", -1)
              ]))]),
              _: 1
            }),
            _createVNode(_component_v_btn, {
              color: "primary",
              variant: "elevated",
              "prepend-icon": "mdi-content-save",
              onClick: handleSave
            }, {
              default: _withCtx(() => [...(_cache[25] || (_cache[25] = [
                _createTextVNode(" 保存 ", -1)
              ]))]),
              _: 1
            })
          ])
        ]),
        _createVNode(_component_v_dialog, {
          modelValue: qrDialog.value,
          "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((qrDialog).value = $event)),
          "max-width": "380",
          persistent: ""
        }, {
          default: _withCtx(() => [
            _createVNode(_component_v_card, { class: "pa-5 text-center rounded-xl p115-qr-dialog" }, {
              default: _withCtx(() => [
                _createElementVNode("div", _hoisted_13, [
                  _cache[26] || (_cache[26] = _createElementVNode("div", { class: "text-h6 font-weight-bold flex-grow-1 text-center pl-6" }, " 请用【115生活 App】扫码 ", -1)),
                  _createVNode(_component_v_btn, {
                    icon: "mdi-close",
                    variant: "text",
                    size: "small",
                    onClick: closeQrDialog
                  })
                ]),
                _createElementVNode("div", _hoisted_14, " Cookie 类型以所选终端为准（" + _toDisplayString(draft.value.qr_app) + "） ", 1),
                _createElementVNode("div", _hoisted_15, [
                  _createElementVNode("div", _hoisted_16, [
                    (qrStatus.value === 'loading')
                      ? (_openBlock(), _createBlock(_component_v_progress_circular, {
                          key: 0,
                          indeterminate: "",
                          color: "primary"
                        }))
                      : (qrImg.value)
                        ? (_openBlock(), _createElementBlock("img", {
                            key: 1,
                            src: qrImg.value,
                            alt: "115 QR",
                            style: {"width":"212px","height":"212px","display":"block"}
                          }, null, 8, _hoisted_17))
                        : (_openBlock(), _createBlock(_component_v_icon, {
                            key: 2,
                            icon: "mdi-alert-circle-outline",
                            color: "error",
                            size: "48"
                          }))
                  ])
                ]),
                _createVNode(_component_v_btn, {
                  block: "",
                  size: "large",
                  color: qrStatus.value === 'success' ? 'success' : (qrStatus.value === 'error' ? 'error' : 'primary'),
                  variant: "elevated",
                  onClick: _cache[15] || (_cache[15] = $event => (qrStatus.value === 'error' ? startQrLogin() : null))
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(qrMsg.value), 1)
                  ]),
                  _: 1
                }, 8, ["color"])
              ]),
              _: 1
            })
          ]),
          _: 1
        }, 8, ["modelValue"])
      ]),
      _: 1
    })
  ], 512))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-c26372ff"]]);

export { Config as default };
