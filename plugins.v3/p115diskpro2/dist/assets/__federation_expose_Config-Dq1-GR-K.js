import { importShared } from './__federation_fn_import-JrT3xvdd.js';

const {resolveComponent:_resolveComponent,createVNode:_createVNode,withCtx:_withCtx,createTextVNode:_createTextVNode,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = { class: "d-flex justify-space-between align-center mt-4" };
const _hoisted_2 = { class: "d-flex ga-2" };
const _hoisted_3 = { class: "d-flex justify-space-between align-center mb-1" };
const _hoisted_4 = { class: "text-caption text-medium-emphasis mb-4" };
const _hoisted_5 = { class: "d-flex justify-center mb-4" };
const _hoisted_6 = {
  class: "bg-white pa-3 rounded-lg elevation-2",
  style: {"width":"236px","height":"236px","display":"flex","align-items":"center","justify-content":"center"}
};
const _hoisted_7 = ["src"];

const {onBeforeUnmount,ref,watch} = await importShared('vue');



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

onBeforeUnmount(() => stopPoll());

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
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_col = _resolveComponent("v-col");
  const _component_v_select = _resolveComponent("v-select");
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_row = _resolveComponent("v-row");
  const _component_v_textarea = _resolveComponent("v-textarea");
  const _component_v_divider = _resolveComponent("v-divider");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_progress_circular = _resolveComponent("v-progress-circular");
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_card = _resolveComponent("v-card");
  const _component_v_dialog = _resolveComponent("v-dialog");

  return (_openBlock(), _createBlock(_component_v_card, {
    flat: "",
    class: "pa-4"
  }, {
    default: _withCtx(() => [
      _createVNode(_component_v_row, {
        dense: "",
        align: "center"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.enabled,
                "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((draft.value.enabled) = $event)),
                label: "启用插件",
                color: "primary",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "8",
            class: "d-flex align-center ga-2"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_select, {
                modelValue: draft.value.qr_app,
                "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((draft.value.qr_app) = $event)),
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
                size: "large",
                loading: qrBusy.value,
                onClick: startQrLogin
              }, {
                default: _withCtx(() => [...(_cache[16] || (_cache[16] = [
                  _createTextVNode(" 扫码 ", -1)
                ]))]),
                _: 1
              }, 8, ["loading"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_row, {
        dense: "",
        class: "mt-3"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, { cols: "12" }, {
            default: _withCtx(() => [
              _createVNode(_component_v_textarea, {
                modelValue: draft.value.cookie,
                "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((draft.value.cookie) = $event)),
                label: "115 Cookie",
                rows: "2",
                "auto-grow": "",
                clearable: "",
                variant: "outlined",
                hint: "可直接粘贴 Cookie，或上方选择终端后点「扫码」，扫码确认会自动填入并保存",
                "persistent-hint": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_divider, { class: "my-4" }),
      _createVNode(_component_v_row, {
        dense: "",
        align: "center"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, { cols: "12" }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.timeout_enabled,
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((draft.value.timeout_enabled) = $event)),
                label: "启用超时控制",
                color: "primary",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      (draft.value.timeout_enabled)
        ? (_openBlock(), _createBlock(_component_v_row, {
            key: 0,
            dense: "",
            class: "mt-2"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_col, {
                cols: "6",
                md: "3"
              }, {
                default: _withCtx(() => [
                  _createVNode(_component_v_text_field, {
                    modelValue: draft.value.timeout_default_connect,
                    "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((draft.value.timeout_default_connect) = $event)),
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
                    "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((draft.value.timeout_default_pool) = $event)),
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
                    "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((draft.value.timeout_default_read) = $event)),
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
                    "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((draft.value.timeout_default_write) = $event)),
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
                    "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((draft.value.timeout_slow_connect) = $event)),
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
                    "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((draft.value.timeout_slow_pool) = $event)),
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
                    "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((draft.value.timeout_slow_read) = $event)),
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
                    "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((draft.value.timeout_slow_write) = $event)),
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
        : _createCommentVNode("", true),
      _createVNode(_component_v_alert, {
        type: "warning",
        variant: "tonal",
        density: "compact",
        class: "mt-2"
      }, {
        default: _withCtx(() => [...(_cache[17] || (_cache[17] = [
          _createElementVNode("div", null, "• 所有操作均为 Cookie 接口调用，请确保 Cookie 有效", -1),
          _createElementVNode("div", null, "• 支持多账号隔离：如需第二个 115 账号可同时安装「115网盘Pro2」", -1)
        ]))]),
        _: 1
      }),
      _createElementVNode("div", _hoisted_1, [
        _createVNode(_component_v_btn, {
          color: "info",
          variant: "tonal",
          "prepend-icon": "mdi-database-eye",
          onClick: _cache[12] || (_cache[12] = $event => (emit('switch')))
        }, {
          default: _withCtx(() => [...(_cache[18] || (_cache[18] = [
            _createTextVNode(" 查看数据 ", -1)
          ]))]),
          _: 1
        }),
        _createElementVNode("div", _hoisted_2, [
          _createVNode(_component_v_btn, {
            variant: "text",
            onClick: _cache[13] || (_cache[13] = $event => (emit('close')))
          }, {
            default: _withCtx(() => [...(_cache[19] || (_cache[19] = [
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
            default: _withCtx(() => [...(_cache[20] || (_cache[20] = [
              _createTextVNode(" 保存 ", -1)
            ]))]),
            _: 1
          })
        ])
      ]),
      _createVNode(_component_v_dialog, {
        modelValue: qrDialog.value,
        "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((qrDialog).value = $event)),
        "max-width": "380",
        persistent: ""
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_card, { class: "pa-5 text-center rounded-xl" }, {
            default: _withCtx(() => [
              _createElementVNode("div", _hoisted_3, [
                _cache[21] || (_cache[21] = _createElementVNode("div", { class: "text-h6 font-weight-bold flex-grow-1 text-center pl-6" }, " 请用【115生活 App】扫码 ", -1)),
                _createVNode(_component_v_btn, {
                  icon: "mdi-close",
                  variant: "text",
                  size: "small",
                  onClick: closeQrDialog
                })
              ]),
              _createElementVNode("div", _hoisted_4, " Cookie 类型以所选终端为准（" + _toDisplayString(draft.value.qr_app) + "） ", 1),
              _createElementVNode("div", _hoisted_5, [
                _createElementVNode("div", _hoisted_6, [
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
                        }, null, 8, _hoisted_7))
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
                onClick: _cache[14] || (_cache[14] = $event => (qrStatus.value === 'error' ? startQrLogin() : null))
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
  }))
}
}

};

export { _sfc_main as default };
