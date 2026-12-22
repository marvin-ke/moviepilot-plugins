import { importShared } from './__federation_fn_import-JrT3xvdd.js';

const {toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementVNode:_createElementVNode,createVNode:_createVNode,createElementBlock:_createElementBlock,renderList:_renderList,Fragment:_Fragment} = await importShared('vue');


const _hoisted_1 = { class: "pa-3" };
const _hoisted_2 = { class: "d-flex justify-space-between align-center mb-2" };
const _hoisted_3 = { class: "text-body-2 mb-1" };
const _hoisted_4 = { class: "text-body-2 mb-2" };
const _hoisted_5 = { key: 0 };
const _hoisted_6 = { class: "text-body-2 mb-1" };
const _hoisted_7 = {
  key: 1,
  class: "text-body-2 text-warning"
};
const _hoisted_8 = { class: "d-flex justify-space-between align-center mb-2" };
const _hoisted_9 = { class: "text-body-2 mb-3" };
const _hoisted_10 = { class: "d-flex align-center ga-2 mb-3" };
const _hoisted_11 = { class: "d-flex flex-wrap ga-2" };
const _hoisted_12 = { key: 0 };
const _hoisted_13 = {
  colspan: "3",
  class: "text-center text-warning"
};
const _hoisted_14 = { key: 1 };
const _hoisted_15 = { style: {"max-width":"360px","overflow":"hidden","text-overflow":"ellipsis","white-space":"nowrap"} };
const _hoisted_16 = { class: "d-flex justify-space-between align-center mb-1" };
const _hoisted_17 = { class: "text-caption text-medium-emphasis mb-4" };
const _hoisted_18 = { class: "d-flex justify-center mb-4" };
const _hoisted_19 = {
  class: "bg-white pa-3 rounded-lg elevation-2",
  style: {"width":"236px","height":"236px","display":"flex","align-items":"center","justify-content":"center"}
};
const _hoisted_20 = ["src"];

const {onBeforeUnmount,onMounted,ref} = await importShared('vue');



const _sfc_main = {
  __name: 'Page',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'P115DiskPro2' },
},
  emits: ['action', 'switch', 'close'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const loading = ref(false);
const clearing = ref(false);
const statusData = ref({
  online: false,
  disk_name: '115网盘Pro2',
  uid: '-',
  user_name: '-',
  vip_text: '未知',
  total_text: '-',
  avail_text: '-',
  used_text: '-',
  used_pct: 0,
  account_err: '',
  dir_cache_cnt: 0,
  offline_total: 0,
  offline_running: 0,
  offline_done: 0,
  offline_failed: 0,
  offline_tasks: [],
  offline_err: '',
});

const selectedApp = ref('115ipad');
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
];

const qrDialog = ref(false);
const qrBusy = ref(false);
const qrImg = ref('');
const qrStatus = ref('idle');
const qrMsg = ref('请扫码...');
const toastMsg = ref('');
let pollTimer = null;

function stopPoll() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

onBeforeUnmount(() => stopPoll());

async function fetchStatus() {
  if (!props.api?.get) return
  loading.value = true;
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`);
    if (res && res.success) {
      statusData.value = res;
    }
  } finally {
    loading.value = false;
  }
}

async function clearCache() {
  if (!props.api?.post || clearing.value) return
  clearing.value = true;
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/clear_cache`);
    toastMsg.value = res?.message || '缓存已清理';
    await fetchStatus();
  } finally {
    clearing.value = false;
  }
}

async function startQrLogin() {
  if (!props.api?.post || qrBusy.value) return
  stopPoll();
  qrBusy.value = true;
  qrImg.value = '';
  qrStatus.value = 'loading';
  qrMsg.value = '正在获取二维码...';
  qrDialog.value = true;
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/qr_start?app=${encodeURIComponent(selectedApp.value)}`);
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
      await fetchStatus();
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

onMounted(() => {
  fetchStatus();
});

return (_ctx, _cache) => {
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_chip = _resolveComponent("v-chip");
  const _component_v_progress_linear = _resolveComponent("v-progress-linear");
  const _component_v_card = _resolveComponent("v-card");
  const _component_v_col = _resolveComponent("v-col");
  const _component_v_select = _resolveComponent("v-select");
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_row = _resolveComponent("v-row");
  const _component_v_card_title = _resolveComponent("v-card-title");
  const _component_v_table = _resolveComponent("v-table");
  const _component_v_progress_circular = _resolveComponent("v-progress-circular");
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_dialog = _resolveComponent("v-dialog");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    (toastMsg.value)
      ? (_openBlock(), _createBlock(_component_v_alert, {
          key: 0,
          type: "success",
          variant: "tonal",
          density: "compact",
          closable: "",
          class: "mb-3",
          "onClick:close": _cache[0] || (_cache[0] = $event => (toastMsg.value = ''))
        }, {
          default: _withCtx(() => [
            _createTextVNode(_toDisplayString(toastMsg.value), 1)
          ]),
          _: 1
        }))
      : _createCommentVNode("", true),
    _createVNode(_component_v_row, { dense: "" }, {
      default: _withCtx(() => [
        _createVNode(_component_v_col, {
          cols: "12",
          md: "6"
        }, {
          default: _withCtx(() => [
            _createVNode(_component_v_card, {
              variant: "outlined",
              class: "pa-4 h-100"
            }, {
              default: _withCtx(() => [
                _createElementVNode("div", _hoisted_2, [
                  _cache[6] || (_cache[6] = _createElementVNode("div", { class: "text-subtitle-1 font-weight-bold" }, "115 账户信息", -1)),
                  _createVNode(_component_v_chip, {
                    size: "small",
                    color: statusData.value.online ? 'success' : 'warning',
                    variant: "tonal"
                  }, {
                    default: _withCtx(() => [
                      _createTextVNode(_toDisplayString(statusData.value.online ? '在线' : '未就绪'), 1)
                    ]),
                    _: 1
                  }, 8, ["color"])
                ]),
                _createElementVNode("div", _hoisted_3, " 存储模块：" + _toDisplayString(statusData.value.disk_name) + " | 用户：" + _toDisplayString(statusData.value.user_name) + "（UID: " + _toDisplayString(statusData.value.uid) + "） ", 1),
                _createElementVNode("div", _hoisted_4, " 会员状态：" + _toDisplayString(statusData.value.vip_text) + " | 目录节点缓存：" + _toDisplayString(statusData.value.dir_cache_cnt) + " 条 ", 1),
                (statusData.value.total_bytes !== null)
                  ? (_openBlock(), _createElementBlock("div", _hoisted_5, [
                      _createElementVNode("div", _hoisted_6, " 空间使用：" + _toDisplayString(statusData.value.used_text) + " / " + _toDisplayString(statusData.value.total_text) + "（剩余 " + _toDisplayString(statusData.value.avail_text) + "，" + _toDisplayString(statusData.value.used_pct) + "%） ", 1),
                      _createVNode(_component_v_progress_linear, {
                        "model-value": statusData.value.used_pct,
                        color: "primary",
                        height: "8",
                        rounded: ""
                      }, null, 8, ["model-value"])
                    ]))
                  : (_openBlock(), _createElementBlock("div", _hoisted_7, _toDisplayString(statusData.value.account_err || '未能获取空间容量'), 1))
              ]),
              _: 1
            })
          ]),
          _: 1
        }),
        _createVNode(_component_v_col, {
          cols: "12",
          md: "6"
        }, {
          default: _withCtx(() => [
            _createVNode(_component_v_card, {
              variant: "outlined",
              class: "pa-4 h-100"
            }, {
              default: _withCtx(() => [
                _createElementVNode("div", _hoisted_8, [
                  _cache[7] || (_cache[7] = _createElementVNode("div", { class: "text-subtitle-1 font-weight-bold" }, "任务与缓存状态", -1)),
                  _createVNode(_component_v_chip, {
                    size: "small",
                    color: "info",
                    variant: "tonal"
                  }, {
                    default: _withCtx(() => [
                      _createTextVNode(" 进行中 " + _toDisplayString(statusData.value.offline_running) + " / 总计 " + _toDisplayString(statusData.value.offline_total), 1)
                    ]),
                    _: 1
                  })
                ]),
                _createElementVNode("div", _hoisted_9, " 离线任务统计：总计 " + _toDisplayString(statusData.value.offline_total) + " | 进行中 " + _toDisplayString(statusData.value.offline_running) + " | 已完成 " + _toDisplayString(statusData.value.offline_done) + " | 失败 " + _toDisplayString(statusData.value.offline_failed), 1),
                _createElementVNode("div", _hoisted_10, [
                  _createVNode(_component_v_select, {
                    modelValue: selectedApp.value,
                    "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((selectedApp).value = $event)),
                    items: appOptions,
                    "item-title": "title",
                    "item-value": "value",
                    density: "compact",
                    variant: "outlined",
                    "hide-details": "",
                    class: "flex-grow-1"
                  }, null, 8, ["modelValue"]),
                  _createVNode(_component_v_btn, {
                    color: "primary",
                    variant: "elevated",
                    loading: qrBusy.value,
                    onClick: startQrLogin
                  }, {
                    default: _withCtx(() => [...(_cache[8] || (_cache[8] = [
                      _createTextVNode(" 扫码 ", -1)
                    ]))]),
                    _: 1
                  }, 8, ["loading"])
                ]),
                _createElementVNode("div", _hoisted_11, [
                  _createVNode(_component_v_btn, {
                    color: "primary",
                    variant: "tonal",
                    size: "small",
                    "prepend-icon": "mdi-delete-sweep",
                    loading: clearing.value,
                    onClick: clearCache
                  }, {
                    default: _withCtx(() => [...(_cache[9] || (_cache[9] = [
                      _createTextVNode(" 清理缓存 ", -1)
                    ]))]),
                    _: 1
                  }, 8, ["loading"]),
                  _createVNode(_component_v_btn, {
                    variant: "tonal",
                    size: "small",
                    "prepend-icon": "mdi-refresh",
                    loading: loading.value,
                    onClick: fetchStatus
                  }, {
                    default: _withCtx(() => [...(_cache[10] || (_cache[10] = [
                      _createTextVNode(" 刷新状态 ", -1)
                    ]))]),
                    _: 1
                  }, 8, ["loading"]),
                  _createVNode(_component_v_btn, {
                    color: "secondary",
                    variant: "tonal",
                    size: "small",
                    "prepend-icon": "mdi-cog",
                    onClick: _cache[2] || (_cache[2] = $event => (emit('switch')))
                  }, {
                    default: _withCtx(() => [...(_cache[11] || (_cache[11] = [
                      _createTextVNode(" 插件设置 ", -1)
                    ]))]),
                    _: 1
                  })
                ])
              ]),
              _: 1
            })
          ]),
          _: 1
        })
      ]),
      _: 1
    }),
    _createVNode(_component_v_card, {
      variant: "outlined",
      class: "mt-3"
    }, {
      default: _withCtx(() => [
        _createVNode(_component_v_card_title, { class: "text-subtitle-1" }, {
          default: _withCtx(() => [...(_cache[12] || (_cache[12] = [
            _createTextVNode("115 离线任务列表（最近 8 条）", -1)
          ]))]),
          _: 1
        }),
        _createVNode(_component_v_table, { density: "compact" }, {
          default: _withCtx(() => [
            _cache[14] || (_cache[14] = _createElementVNode("thead", null, [
              _createElementVNode("tr", null, [
                _createElementVNode("th", null, "任务名称"),
                _createElementVNode("th", null, "大小"),
                _createElementVNode("th", null, "状态")
              ])
            ], -1)),
            _createElementVNode("tbody", null, [
              (statusData.value.offline_err)
                ? (_openBlock(), _createElementBlock("tr", _hoisted_12, [
                    _createElementVNode("td", _hoisted_13, _toDisplayString(statusData.value.offline_err), 1)
                  ]))
                : (!statusData.value.offline_tasks?.length)
                  ? (_openBlock(), _createElementBlock("tr", _hoisted_14, [...(_cache[13] || (_cache[13] = [
                      _createElementVNode("td", {
                        colspan: "3",
                        class: "text-center text-medium-emphasis"
                      }, "暂无 115 离线任务", -1)
                    ]))]))
                  : _createCommentVNode("", true),
              (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(statusData.value.offline_tasks, (item, idx) => {
                return (_openBlock(), _createElementBlock("tr", { key: idx }, [
                  _createElementVNode("td", _hoisted_15, _toDisplayString(item.name), 1),
                  _createElementVNode("td", null, _toDisplayString(item.size), 1),
                  _createElementVNode("td", null, [
                    _createVNode(_component_v_chip, {
                      size: "x-small",
                      color: item.color,
                      variant: "tonal"
                    }, {
                      default: _withCtx(() => [
                        _createTextVNode(_toDisplayString(item.label), 1)
                      ]),
                      _: 2
                    }, 1032, ["color"])
                  ])
                ]))
              }), 128))
            ])
          ]),
          _: 1
        })
      ]),
      _: 1
    }),
    _createVNode(_component_v_dialog, {
      modelValue: qrDialog.value,
      "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((qrDialog).value = $event)),
      "max-width": "380",
      persistent: ""
    }, {
      default: _withCtx(() => [
        _createVNode(_component_v_card, { class: "pa-5 text-center rounded-xl" }, {
          default: _withCtx(() => [
            _createElementVNode("div", _hoisted_16, [
              _cache[15] || (_cache[15] = _createElementVNode("div", { class: "text-h6 font-weight-bold flex-grow-1 text-center pl-6" }, " 请用【115生活 App】扫码 ", -1)),
              _createVNode(_component_v_btn, {
                icon: "mdi-close",
                variant: "text",
                size: "small",
                onClick: _cache[3] || (_cache[3] = $event => {stopPoll(); qrDialog.value = false;})
              })
            ]),
            _createElementVNode("div", _hoisted_17, " Cookie 类型以所选终端为准（" + _toDisplayString(selectedApp.value) + "） ", 1),
            _createElementVNode("div", _hoisted_18, [
              _createElementVNode("div", _hoisted_19, [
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
                      }, null, 8, _hoisted_20))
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
              onClick: _cache[4] || (_cache[4] = $event => (qrStatus.value === 'error' ? startQrLogin() : null))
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
  ]))
}
}

};

export { _sfc_main as default };
