import { importShared } from './__federation_fn_import-JrT3xvdd.js';

const _export_sfc = (sfc, props) => {
  const target = sfc.__vccOpts || sfc;
  for (const [key, val] of props) {
    target[key] = val;
  }
  return target;
};

const {createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,toDisplayString:_toDisplayString,createElementVNode:_createElementVNode,openBlock:_openBlock,createBlock:_createBlock} = await importShared('vue');


const _hoisted_1 = { class: "d-flex align-start ga-2" };
const _hoisted_2 = { class: "d-flex justify-space-between align-center mt-4" };
const _hoisted_3 = { class: "d-flex ga-2" };

const {onMounted,ref,watch} = await importShared('vue');



const _sfc_main = {
  __name: 'Config',
  props: {
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'DockerManagerPro' },
},
  emits: ['save', 'close', 'switch'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const clone = v => JSON.parse(JSON.stringify(v || {}));
const draft = ref({
  enabled: false,
  socket_path: '/var/run/docker.sock',
  schedule: '04:00',
  auto_update: false,
  cleanup_after_update: true,
  prune_unused_all: false,
  include_containers: [],
  exclude_containers: ['qbittorrent', 'redis', 'moviepilot'],
  notify_enabled: true,
  notify_on_empty: false,
  proxy: '',
  use_system_proxy: false,
  tg_bot_token: '',
  tg_chat_id: '',
  tg_notify_only: false,
  run_check_now: false,
  run_prune_now: false,
  ...clone(props.initialConfig),
});

watch(() => props.initialConfig, val => {
  draft.value = {
    ...draft.value,
    ...clone(val),
  };
}, { deep: true });

const containerOptions = ref([]);
const showToken = ref(false);

async function loadOptions() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`);
    const data = res?.data ?? res ?? {};
    if (Array.isArray(data.container_options)) {
      containerOptions.value = data.container_options;
    }
  } catch {
    // ignore if status endpoint unavailable
  }
}

onMounted(() => loadOptions());

function handleSave() {
  emit('save', clone(draft.value));
}

return (_ctx, _cache) => {
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_col = _resolveComponent("v-col");
  const _component_v_row = _resolveComponent("v-row");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_combobox = _resolveComponent("v-combobox");
  const _component_v_divider = _resolveComponent("v-divider");
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_card = _resolveComponent("v-card");

  return (_openBlock(), _createBlock(_component_v_card, {
    variant: "flat",
    class: "pa-4 dm-config-card"
  }, {
    default: _withCtx(() => [
      _createVNode(_component_v_alert, {
        type: "info",
        variant: "tonal",
        density: "compact",
        class: "mb-4"
      }, {
        default: _withCtx(() => [...(_cache[20] || (_cache[20] = [
          _createTextVNode(" 前提：本机请在飞牛 Docker 挂载 /var/run/docker.sock:/var/run/docker.sock；远程飞牛可填 副机=tcp://IP:2375（逗号分隔多台）。插件会自动保护本机 moviepilot 自身不触发自我更新，远程 tcp:// 节点可正常升级。 ", -1)
        ]))]),
        _: 1
      }),
      _createVNode(_component_v_row, {
        dense: "",
        class: "mb-2"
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
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.auto_update,
                "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((draft.value.auto_update) = $event)),
                label: "检测到更新自动升级",
                color: "primary",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.cleanup_after_update,
                "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((draft.value.cleanup_after_update) = $event)),
                label: "任务后自动清理旧镜像",
                color: "primary",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_row, {
        dense: "",
        class: "mb-1"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, {
            cols: "12",
            md: "6"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_text_field, {
                modelValue: draft.value.socket_path,
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((draft.value.socket_path) = $event)),
                label: "Docker 连接地址（支持多台，逗号分隔）",
                placeholder: "/var/run/docker.sock, 副机=tcp://192.168.1.20:2375",
                variant: "outlined",
                density: "compact"
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "6"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_text_field, {
                modelValue: draft.value.schedule,
                "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((draft.value.schedule) = $event)),
                label: "定时计划（小时 / 时间 / Cron）",
                placeholder: "例如：04:00 或 1 或 0 * * * *",
                variant: "outlined",
                density: "compact"
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_row, {
        dense: "",
        class: "mb-1"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, {
            cols: "12",
            md: "6"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_combobox, {
                modelValue: draft.value.include_containers,
                "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((draft.value.include_containers) = $event)),
                items: containerOptions.value,
                "item-title": "title",
                "item-value": "value",
                "return-object": false,
                label: `容器白名单（已选 ${draft.value.include_containers?.length || 0} 个，留空=全部）`,
                placeholder: "留空则检查全部容器",
                multiple: "",
                clearable: "",
                variant: "outlined",
                density: "compact",
                class: "dm-singleline-select"
              }, null, 8, ["modelValue", "items", "label"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "6"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_combobox, {
                modelValue: draft.value.exclude_containers,
                "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((draft.value.exclude_containers) = $event)),
                items: containerOptions.value,
                "item-title": "title",
                "item-value": "value",
                "return-object": false,
                label: `容器黑名单（已选 ${draft.value.exclude_containers?.length || 0} 个，跳过不升级）`,
                placeholder: "例如：qbittorrent, redis, moviepilot",
                multiple: "",
                clearable: "",
                variant: "outlined",
                density: "compact",
                class: "dm-singleline-select"
              }, null, 8, ["modelValue", "items", "label"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_row, {
        dense: "",
        class: "mb-2"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.prune_unused_all,
                "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((draft.value.prune_unused_all) = $event)),
                label: "清理全部未使用镜像（默认仅悬空）",
                color: "warning",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.run_check_now,
                "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((draft.value.run_check_now) = $event)),
                label: "保存后立即检测/升级一次",
                color: "primary",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.run_prune_now,
                "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((draft.value.run_prune_now) = $event)),
                label: "保存后立即清理镜像一次",
                color: "primary",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_divider, { class: "my-2" }),
      _createVNode(_component_v_row, {
        dense: "",
        class: "mb-2"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.notify_enabled,
                "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((draft.value.notify_enabled) = $event)),
                label: "启用通知",
                color: "primary",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.notify_on_empty,
                "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((draft.value.notify_on_empty) = $event)),
                label: "无更新/无清理也通知",
                color: "primary",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.use_system_proxy,
                "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((draft.value.use_system_proxy) = $event)),
                label: "使用系统代理",
                color: "primary",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_row, {
        dense: "",
        class: "mb-1"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_text_field, {
                modelValue: draft.value.proxy,
                "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((draft.value.proxy) = $event)),
                label: "自定义代理（可选）",
                placeholder: "http://10.0.0.100:7890",
                variant: "outlined",
                density: "compact"
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createElementVNode("div", _hoisted_1, [
                _createVNode(_component_v_text_field, {
                  modelValue: draft.value.tg_bot_token,
                  "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((draft.value.tg_bot_token) = $event)),
                  label: "TG 机器人 Token（可选）",
                  type: showToken.value ? 'text' : 'password',
                  variant: "outlined",
                  density: "compact",
                  class: "flex-grow-1"
                }, null, 8, ["modelValue", "type"]),
                _createVNode(_component_v_btn, {
                  variant: "outlined",
                  size: "small",
                  height: "40",
                  onClick: _cache[15] || (_cache[15] = $event => (showToken.value = !showToken.value))
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(showToken.value ? '隐藏' : '显示'), 1)
                  ]),
                  _: 1
                })
              ])
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "12",
            md: "4"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_text_field, {
                modelValue: draft.value.tg_chat_id,
                "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((draft.value.tg_chat_id) = $event)),
                label: "TG Chat ID（可选）",
                variant: "outlined",
                density: "compact"
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_row, {
        dense: "",
        class: "mb-2"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, {
            cols: "12",
            md: "8"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_switch, {
                modelValue: draft.value.tg_notify_only,
                "onUpdate:modelValue": _cache[17] || (_cache[17] = $event => ((draft.value.tg_notify_only) = $event)),
                label: "TG 仅发通知（不轮询命令，多机共用同一 Bot 时副机开启）",
                color: "primary",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createElementVNode("div", _hoisted_2, [
        _createVNode(_component_v_btn, {
          color: "info",
          variant: "tonal",
          "prepend-icon": "mdi-database-eye",
          onClick: _cache[18] || (_cache[18] = $event => (emit('switch')))
        }, {
          default: _withCtx(() => [...(_cache[21] || (_cache[21] = [
            _createTextVNode(" 查看数据 ", -1)
          ]))]),
          _: 1
        }),
        _createElementVNode("div", _hoisted_3, [
          _createVNode(_component_v_btn, {
            variant: "text",
            onClick: _cache[19] || (_cache[19] = $event => (emit('close')))
          }, {
            default: _withCtx(() => [...(_cache[22] || (_cache[22] = [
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
            default: _withCtx(() => [...(_cache[23] || (_cache[23] = [
              _createTextVNode(" 保存 ", -1)
            ]))]),
            _: 1
          })
        ])
      ])
    ]),
    _: 1
  }))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-b2afa036"]]);

export { Config as default };
