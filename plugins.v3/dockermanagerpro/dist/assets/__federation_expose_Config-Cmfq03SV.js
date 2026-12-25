import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { u as useHostEnv } from './styles-D7G6hDZg.js';

const {unref:_unref,createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,vModelCheckbox:_vModelCheckbox,withDirectives:_withDirectives,vModelText:_vModelText,normalizeClass:_normalizeClass,withModifiers:_withModifiers,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,renderList:_renderList,Fragment:_Fragment,vModelDynamic:_vModelDynamic} = await importShared('vue');


const _hoisted_1 = ["data-theme", "data-host"];
const _hoisted_2 = { class: "app-shell" };
const _hoisted_3 = { class: "topbar" };
const _hoisted_4 = { class: "topbar-actions" };
const _hoisted_5 = { class: "content-wrap" };
const _hoisted_6 = { class: "panel" };
const _hoisted_7 = { class: "config-grid" };
const _hoisted_8 = { class: "setting-row" };
const _hoisted_9 = { class: "setting-row" };
const _hoisted_10 = { class: "setting-row" };
const _hoisted_11 = { class: "setting-row" };
const _hoisted_12 = { class: "config-field" };
const _hoisted_13 = { class: "config-field" };
const _hoisted_14 = { class: "panel" };
const _hoisted_15 = { class: "config-grid" };
const _hoisted_16 = { class: "config-field dmpro-dropdown-anchor" };
const _hoisted_17 = {
  key: 0,
  class: "dropdown-menu"
};
const _hoisted_18 = ["checked", "onChange"];
const _hoisted_19 = {
  key: 1,
  class: "dropdown-item"
};
const _hoisted_20 = { class: "config-field dmpro-dropdown-anchor" };
const _hoisted_21 = {
  key: 0,
  class: "dropdown-menu"
};
const _hoisted_22 = ["checked", "onChange"];
const _hoisted_23 = {
  key: 1,
  class: "dropdown-item"
};
const _hoisted_24 = { class: "panel" };
const _hoisted_25 = { class: "config-grid" };
const _hoisted_26 = { class: "setting-row" };
const _hoisted_27 = { class: "setting-row" };
const _hoisted_28 = { class: "setting-row" };
const _hoisted_29 = { class: "setting-row" };
const _hoisted_30 = { class: "config-field" };
const _hoisted_31 = { class: "config-field" };
const _hoisted_32 = { class: "config-field config-wide" };
const _hoisted_33 = { class: "password-control" };
const _hoisted_34 = ["type"];
const _hoisted_35 = { class: "setting-row" };
const _hoisted_36 = { class: "setting-row" };
const _hoisted_37 = { class: "settings-savebar" };
const _hoisted_38 = { style: {"display":"flex","gap":"8px"} };

const {computed,onBeforeUnmount,onMounted,ref,watch} = await importShared('vue');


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
const openMenu = ref('');
const { themeOverride, hostTheme, isShell } = useHostEnv();
const theme = computed({
  get: () => themeOverride.value ?? hostTheme.value,
  set: v => { themeOverride.value = v; },
});

const includeSummary = computed(() => {
  const list = draft.value.include_containers || [];
  if (!list.length) return '留空 = 检查全部容器'
  return `已选 ${list.length} 个（${list.slice(0, 2).join(', ')}${list.length > 2 ? ' ...' : ''}）`
});

const excludeSummary = computed(() => {
  const list = draft.value.exclude_containers || [];
  if (!list.length) return '未选择（不跳过）'
  return `已选 ${list.length} 个（${list.slice(0, 2).join(', ')}${list.length > 2 ? ' ...' : ''}）`
});

function toggleOption(field, value) {
  const arr = Array.isArray(draft.value[field]) ? [...draft.value[field]] : [];
  const idx = arr.indexOf(value);
  if (idx >= 0) arr.splice(idx, 1);
  else arr.push(value);
  draft.value[field] = arr;
}

function isSelected(field, value) {
  return Array.isArray(draft.value[field]) && draft.value[field].includes(value)
}

function onDocClick(e) {
  if (!e.target?.closest?.('.dmpro-dropdown-anchor')) {
    openMenu.value = '';
  }
}

async function loadOptions() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`);
    const data = res?.data ?? res ?? {};
    if (Array.isArray(data.container_options)) {
      containerOptions.value = data.container_options;
    }
  } catch {
    // ignore
  }
}

onMounted(() => {
  document.addEventListener('click', onDocClick);
  loadOptions();
});

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocClick);
});

function handleSave() {
  emit('save', clone(draft.value));
}

return (_ctx, _cache) => {
  return (_openBlock(), _createElementBlock("div", {
    class: "dmpro-root",
    "data-theme": theme.value,
    "data-host": _unref(isShell) ? 'app' : 'web'
  }, [
    _createElementVNode("div", _hoisted_2, [
      _createElementVNode("header", _hoisted_3, [
        _cache[25] || (_cache[25] = _createElementVNode("div", { class: "brand" }, [
          _createElementVNode("div", { class: "brand-badge" }, "DK"),
          _createElementVNode("div", null, [
            _createElementVNode("div", { class: "brand-title" }, "Docker管理Pro"),
            _createElementVNode("div", { class: "brand-sub" }, "多节点容器检测升级与镜像清理")
          ])
        ], -1)),
        _createElementVNode("div", _hoisted_4, [
          _createElementVNode("button", {
            type: "button",
            class: "btn btn-soft",
            onClick: _cache[0] || (_cache[0] = $event => (theme.value = theme.value === 'dark' ? 'light' : 'dark'))
          }, _toDisplayString(theme.value === 'dark' ? '浅色' : '深色'), 1),
          _createElementVNode("button", {
            type: "button",
            class: "btn",
            onClick: _cache[1] || (_cache[1] = $event => (emit('switch')))
          }, "状态数据"),
          _createElementVNode("button", {
            type: "button",
            class: "btn",
            onClick: _cache[2] || (_cache[2] = $event => (emit('close')))
          }, "关闭"),
          _createElementVNode("button", {
            type: "button",
            class: "btn btn-primary",
            onClick: handleSave
          }, "保存设置")
        ])
      ]),
      _createElementVNode("div", _hoisted_5, [
        _createElementVNode("section", _hoisted_6, [
          _cache[36] || (_cache[36] = _createElementVNode("div", { class: "section-heading" }, [
            _createElementVNode("div", null, [
              _createElementVNode("span", { class: "section-kicker" }, "01 · GENERAL"),
              _createElementVNode("h2", null, "基础与定时设置"),
              _createElementVNode("p", null, "本机挂载 /var/run/docker.sock；远程节点支持 副机=tcp://IP:2375（自动保护本机 MP）")
            ])
          ], -1)),
          _createElementVNode("div", _hoisted_7, [
            _createElementVNode("label", _hoisted_8, [
              _cache[26] || (_cache[26] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "启用插件"),
                _createElementVNode("small", null, "按定时计划自动检测与清理。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((draft.value.enabled) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.enabled]
              ]),
              _cache[27] || (_cache[27] = _createElementVNode("i", { class: "switch" }, null, -1))
            ]),
            _createElementVNode("label", _hoisted_9, [
              _cache[28] || (_cache[28] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "检测到更新自动升级"),
                _createElementVNode("small", null, "发现新版镜像自动重建容器并失败回滚。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((draft.value.auto_update) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.auto_update]
              ]),
              _cache[29] || (_cache[29] = _createElementVNode("i", { class: "switch" }, null, -1))
            ]),
            _createElementVNode("label", _hoisted_10, [
              _cache[30] || (_cache[30] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "任务后自动清理旧镜像"),
                _createElementVNode("small", null, "升级完成后自动清理多余旧镜像释放空间。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((draft.value.cleanup_after_update) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.cleanup_after_update]
              ]),
              _cache[31] || (_cache[31] = _createElementVNode("i", { class: "switch" }, null, -1))
            ]),
            _createElementVNode("label", _hoisted_11, [
              _cache[32] || (_cache[32] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "清理全部未使用镜像"),
                _createElementVNode("small", null, "开启后将清理所有未被容器引用的旧镜像。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((draft.value.prune_unused_all) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.prune_unused_all]
              ]),
              _cache[33] || (_cache[33] = _createElementVNode("i", { class: "switch" }, null, -1))
            ]),
            _createElementVNode("div", _hoisted_12, [
              _cache[34] || (_cache[34] = _createElementVNode("label", null, "Docker 连接地址（支持多台，逗号分隔）", -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((draft.value.socket_path) = $event)),
                type: "text",
                placeholder: "/var/run/docker.sock, 副机=tcp://192.168.1.20:2375"
              }, null, 512), [
                [_vModelText, draft.value.socket_path]
              ])
            ]),
            _createElementVNode("div", _hoisted_13, [
              _cache[35] || (_cache[35] = _createElementVNode("label", null, "定时计划（小时 / 时间 / Cron）", -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((draft.value.schedule) = $event)),
                type: "text",
                placeholder: "例如：04:00 或 1 或 0 * * * *"
              }, null, 512), [
                [_vModelText, draft.value.schedule]
              ])
            ])
          ])
        ]),
        _createElementVNode("section", _hoisted_14, [
          _cache[41] || (_cache[41] = _createElementVNode("div", { class: "section-heading" }, [
            _createElementVNode("div", null, [
              _createElementVNode("span", { class: "section-kicker" }, "02 · CONTAINERS"),
              _createElementVNode("h2", null, "容器黑白名单"),
              _createElementVNode("p", null, "单行下拉勾选，留空代表检测全部容器（支持多主机独立选择）")
            ])
          ], -1)),
          _createElementVNode("div", _hoisted_15, [
            _createElementVNode("div", _hoisted_16, [
              _createElementVNode("label", null, "容器白名单（已选 " + _toDisplayString(draft.value.include_containers?.length || 0) + " 个）", 1),
              _createElementVNode("button", {
                type: "button",
                class: "dropdown-trigger",
                onClick: _cache[9] || (_cache[9] = _withModifiers($event => (openMenu.value = openMenu.value === 'include' ? '' : 'include'), ["stop"]))
              }, [
                _createElementVNode("span", {
                  class: _normalizeClass(["dropdown-trigger-text", { 'dropdown-trigger-muted': !(draft.value.include_containers?.length) }])
                }, _toDisplayString(includeSummary.value), 3),
                _createElementVNode("span", null, _toDisplayString(openMenu.value === 'include' ? '▴' : '▾'), 1)
              ]),
              (openMenu.value === 'include')
                ? (_openBlock(), _createElementBlock("div", _hoisted_17, [
                    (draft.value.include_containers?.length)
                      ? (_openBlock(), _createElementBlock("div", {
                          key: 0,
                          class: "dropdown-item",
                          onClick: _cache[10] || (_cache[10] = $event => (draft.value.include_containers = []))
                        }, [...(_cache[37] || (_cache[37] = [
                          _createElementVNode("span", { style: {"color":"var(--error)","font-weight":"600"} }, "清空已选（恢复全部）", -1)
                        ]))]))
                      : _createCommentVNode("", true),
                    (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(containerOptions.value, (item) => {
                      return (_openBlock(), _createElementBlock("label", {
                        key: item.value,
                        class: "dropdown-item"
                      }, [
                        _createElementVNode("input", {
                          type: "checkbox",
                          checked: isSelected('include_containers', item.value),
                          onChange: $event => (toggleOption('include_containers', item.value))
                        }, null, 40, _hoisted_18),
                        _createElementVNode("span", null, _toDisplayString(item.title), 1)
                      ]))
                    }), 128)),
                    (!containerOptions.value.length)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_19, [...(_cache[38] || (_cache[38] = [
                          _createElementVNode("span", { style: {"color":"var(--muted)"} }, "暂无容器列表（请先保存连接地址）", -1)
                        ]))]))
                      : _createCommentVNode("", true)
                  ]))
                : _createCommentVNode("", true)
            ]),
            _createElementVNode("div", _hoisted_20, [
              _createElementVNode("label", null, "容器黑名单（已选 " + _toDisplayString(draft.value.exclude_containers?.length || 0) + " 个）", 1),
              _createElementVNode("button", {
                type: "button",
                class: "dropdown-trigger",
                onClick: _cache[11] || (_cache[11] = _withModifiers($event => (openMenu.value = openMenu.value === 'exclude' ? '' : 'exclude'), ["stop"]))
              }, [
                _createElementVNode("span", {
                  class: _normalizeClass(["dropdown-trigger-text", { 'dropdown-trigger-muted': !(draft.value.exclude_containers?.length) }])
                }, _toDisplayString(excludeSummary.value), 3),
                _createElementVNode("span", null, _toDisplayString(openMenu.value === 'exclude' ? '▴' : '▾'), 1)
              ]),
              (openMenu.value === 'exclude')
                ? (_openBlock(), _createElementBlock("div", _hoisted_21, [
                    (draft.value.exclude_containers?.length)
                      ? (_openBlock(), _createElementBlock("div", {
                          key: 0,
                          class: "dropdown-item",
                          onClick: _cache[12] || (_cache[12] = $event => (draft.value.exclude_containers = []))
                        }, [...(_cache[39] || (_cache[39] = [
                          _createElementVNode("span", { style: {"color":"var(--error)","font-weight":"600"} }, "清空黑名单", -1)
                        ]))]))
                      : _createCommentVNode("", true),
                    (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(containerOptions.value, (item) => {
                      return (_openBlock(), _createElementBlock("label", {
                        key: item.value,
                        class: "dropdown-item"
                      }, [
                        _createElementVNode("input", {
                          type: "checkbox",
                          checked: isSelected('exclude_containers', item.value),
                          onChange: $event => (toggleOption('exclude_containers', item.value))
                        }, null, 40, _hoisted_22),
                        _createElementVNode("span", null, _toDisplayString(item.title), 1)
                      ]))
                    }), 128)),
                    (!containerOptions.value.length)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_23, [...(_cache[40] || (_cache[40] = [
                          _createElementVNode("span", { style: {"color":"var(--muted)"} }, "暂无容器列表（请先保存连接地址）", -1)
                        ]))]))
                      : _createCommentVNode("", true)
                  ]))
                : _createCommentVNode("", true)
            ])
          ])
        ]),
        _createElementVNode("section", _hoisted_24, [
          _cache[58] || (_cache[58] = _createElementVNode("div", { class: "section-heading" }, [
            _createElementVNode("div", null, [
              _createElementVNode("span", { class: "section-kicker" }, "03 · NOTIFY & ACTIONS"),
              _createElementVNode("h2", null, "通知、代理与 TG 机器人"),
              _createElementVNode("p", null, "支持独立 Bot 或多台副机共用同一 Bot（副机开启「仅发通知」防冲突）")
            ])
          ], -1)),
          _createElementVNode("div", _hoisted_25, [
            _createElementVNode("label", _hoisted_26, [
              _cache[42] || (_cache[42] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "启用通知"),
                _createElementVNode("small", null, "发现更新或升级完成后发送汇总通知。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((draft.value.notify_enabled) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.notify_enabled]
              ]),
              _cache[43] || (_cache[43] = _createElementVNode("i", { class: "switch" }, null, -1))
            ]),
            _createElementVNode("label", _hoisted_27, [
              _cache[44] || (_cache[44] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "无更新/无清理也通知"),
                _createElementVNode("small", null, "每次定时任务结束均发送状态报告。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((draft.value.notify_on_empty) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.notify_on_empty]
              ]),
              _cache[45] || (_cache[45] = _createElementVNode("i", { class: "switch" }, null, -1))
            ]),
            _createElementVNode("label", _hoisted_28, [
              _cache[46] || (_cache[46] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "使用系统代理"),
                _createElementVNode("small", null, "使用 MoviePilot 系统设置中的代理服务器（推荐开启）。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[15] || (_cache[15] = $event => ((draft.value.use_system_proxy) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.use_system_proxy]
              ]),
              _cache[47] || (_cache[47] = _createElementVNode("i", { class: "switch" }, null, -1))
            ]),
            _createElementVNode("label", _hoisted_29, [
              _cache[48] || (_cache[48] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "TG 仅发通知（不轮询命令）"),
                _createElementVNode("small", null, "多台共用同一 Bot Token 时副机开启防冲突。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((draft.value.tg_notify_only) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.tg_notify_only]
              ]),
              _cache[49] || (_cache[49] = _createElementVNode("i", { class: "switch" }, null, -1))
            ]),
            _createElementVNode("div", _hoisted_30, [
              _cache[50] || (_cache[50] = _createElementVNode("label", null, "自定义代理（可选）", -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[17] || (_cache[17] = $event => ((draft.value.proxy) = $event)),
                type: "text",
                placeholder: "http://10.0.0.100:7890"
              }, null, 512), [
                [_vModelText, draft.value.proxy]
              ]),
              _cache[51] || (_cache[51] = _createElementVNode("small", null, "用于查询远端镜像与 TG 机器人通知；开启「使用系统代理」时忽略此项。", -1))
            ]),
            _createElementVNode("div", _hoisted_31, [
              _cache[52] || (_cache[52] = _createElementVNode("label", null, "TG Chat ID（可选）", -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[18] || (_cache[18] = $event => ((draft.value.tg_chat_id) = $event)),
                type: "text",
                placeholder: "例如：866309914"
              }, null, 512), [
                [_vModelText, draft.value.tg_chat_id]
              ])
            ]),
            _createElementVNode("div", _hoisted_32, [
              _cache[53] || (_cache[53] = _createElementVNode("label", null, "TG 机器人 Token（可选）", -1)),
              _createElementVNode("div", _hoisted_33, [
                _withDirectives(_createElementVNode("input", {
                  "onUpdate:modelValue": _cache[19] || (_cache[19] = $event => ((draft.value.tg_bot_token) = $event)),
                  type: showToken.value ? 'text' : 'password',
                  placeholder: "留空则默认走 MP 系统通知"
                }, null, 8, _hoisted_34), [
                  [_vModelDynamic, draft.value.tg_bot_token]
                ]),
                _createElementVNode("button", {
                  type: "button",
                  class: "btn btn-inline",
                  onClick: _cache[20] || (_cache[20] = $event => (showToken.value = !showToken.value))
                }, _toDisplayString(showToken.value ? '隐藏' : '显示'), 1)
              ])
            ]),
            _createElementVNode("label", _hoisted_35, [
              _cache[54] || (_cache[54] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "保存后立即检测/升级一次"),
                _createElementVNode("small", null, "保存设置后立刻后台运行一次检测。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[21] || (_cache[21] = $event => ((draft.value.run_check_now) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.run_check_now]
              ]),
              _cache[55] || (_cache[55] = _createElementVNode("i", { class: "switch" }, null, -1))
            ]),
            _createElementVNode("label", _hoisted_36, [
              _cache[56] || (_cache[56] = _createElementVNode("span", null, [
                _createElementVNode("strong", null, "保存后立即清理镜像一次"),
                _createElementVNode("small", null, "保存设置后立刻后台清理无用旧镜像。")
              ], -1)),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[22] || (_cache[22] = $event => ((draft.value.run_prune_now) = $event)),
                type: "checkbox",
                role: "switch"
              }, null, 512), [
                [_vModelCheckbox, draft.value.run_prune_now]
              ]),
              _cache[57] || (_cache[57] = _createElementVNode("i", { class: "switch" }, null, -1))
            ])
          ])
        ]),
        _createElementVNode("div", _hoisted_37, [
          _createElementVNode("button", {
            type: "button",
            class: "btn",
            onClick: _cache[23] || (_cache[23] = $event => (emit('switch')))
          }, "查看数据"),
          _createElementVNode("div", _hoisted_38, [
            _createElementVNode("button", {
              type: "button",
              class: "btn",
              onClick: _cache[24] || (_cache[24] = $event => (emit('close')))
            }, "关闭"),
            _createElementVNode("button", {
              type: "button",
              class: "btn btn-primary",
              onClick: handleSave
            }, "保存")
          ])
        ])
      ])
    ])
  ], 8, _hoisted_1))
}
}

};

export { _sfc_main as default };
