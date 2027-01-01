import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,resolveComponent:_resolveComponent,createVNode:_createVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = {
  class: "ptka-shell",
  "data-theme": "dark"
};
const _hoisted_2 = { class: "ptka-header-bar" };
const _hoisted_3 = { class: "d-flex align-center ga-2" };
const _hoisted_4 = { class: "ptka-main-pane" };
const _hoisted_5 = { class: "ptka-card mb-3" };
const _hoisted_6 = { class: "ptka-grid-2 mb-3" };
const _hoisted_7 = { class: "ptka-switch-box" };
const _hoisted_8 = { class: "ptka-switch-box" };
const _hoisted_9 = { class: "ptka-grid-3 mb-3" };
const _hoisted_10 = { class: "ptka-switch-box" };
const _hoisted_11 = { class: "ptka-card" };
const _hoisted_12 = { class: "d-flex justify-space-between align-center flex-wrap ga-2 mb-3" };
const _hoisted_13 = { class: "ptka-switch-box mb-3" };
const _hoisted_14 = { class: "ptka-grid-2 mb-3" };
const _hoisted_15 = { class: "ptka-footer-bar" };
const _hoisted_16 = { class: "d-flex align-center ga-2" };

const {reactive,ref,watch} = await importShared('vue');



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

const showToken = ref(false);
const testing = ref(false);
const toast = reactive({ type: 'success', msg: '' });

const draft = reactive({
  enabled: false,
  cron: '0 9 * * *',
  default_keepalive_days: 30,
  remind_before_days: 5,
  only_notify_when_due: true,
  auto_sync_sites: true,
  notify: true,
  tg_bot_token: '',
  tg_chat_id: '',
  tg_api_base: 'https://api.telegram.org',
});

function applyInitial(cfg) {
  if (!cfg || typeof cfg !== 'object') return
  draft.enabled = Boolean(cfg.enabled ?? false);
  draft.cron = String(cfg.cron || '0 9 * * *');
  draft.default_keepalive_days = Number(cfg.default_keepalive_days || 30);
  draft.remind_before_days = Number(cfg.remind_before_days ?? 5);
  draft.only_notify_when_due = Boolean(cfg.only_notify_when_due ?? true);
  draft.auto_sync_sites = Boolean(cfg.auto_sync_sites ?? true);
  draft.notify = Boolean(cfg.notify ?? true);
  draft.tg_bot_token = String(cfg.tg_bot_token || '');
  draft.tg_chat_id = String(cfg.tg_chat_id || '');
  draft.tg_api_base = String(cfg.tg_api_base || 'https://api.telegram.org');
}

watch(() => props.initialConfig, applyInitial, { immediate: true, deep: true });

function saveConfig() {
  emit('save', {
    enabled: Boolean(draft.enabled),
    cron: String(draft.cron || '0 9 * * *').trim() || '0 9 * * *',
    default_keepalive_days: Math.max(1, Number(draft.default_keepalive_days || 30)),
    remind_before_days: Math.max(0, Number(draft.remind_before_days ?? 5)),
    only_notify_when_due: Boolean(draft.only_notify_when_due),
    auto_sync_sites: Boolean(draft.auto_sync_sites),
    notify: Boolean(draft.notify),
    tg_bot_token: String(draft.tg_bot_token || '').trim(),
    tg_chat_id: String(draft.tg_chat_id || '').trim(),
    tg_api_base: String(draft.tg_api_base || 'https://api.telegram.org').trim(),
  });
}

async function sendTestNotify() {
  testing.value = true;
  toast.msg = '';
  try {
    const res = await props.api.post('plugin/PTKeepAlive/test_notify');
    toast.type = res?.success ? 'success' : 'error';
    toast.msg = res?.message || (res?.success ? '测试通知已发送' : '测试通知发送失败');
  } catch (err) {
    toast.type = 'error';
    toast.msg = `请求失败: ${err?.message || err}`;
  } finally {
    testing.value = false;
  }
}

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createVNode(_component_v_theme_provider, {
      theme: "dark",
      class: "ptka-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_2, [
          _cache[15] || (_cache[15] = _createElementVNode("div", { class: "ptka-header-brand" }, [
            _createElementVNode("div", { class: "ptka-brand-badge" }, "PT"),
            _createElementVNode("div", null, [
              _createElementVNode("div", { class: "ptka-eyebrow" }, "PT KEEP-ALIVE · CONFIG"),
              _createElementVNode("div", { class: "ptka-header-title" }, "PT站保活提醒 - 插件配置")
            ])
          ], -1)),
          _createElementVNode("div", _hoisted_3, [
            _createVNode(_component_v_btn, {
              icon: "mdi-close",
              size: "small",
              variant: "text",
              "aria-label": "关闭",
              onClick: _cache[0] || (_cache[0] = $event => (emit('close')))
            })
          ])
        ]),
        _createElementVNode("div", _hoisted_4, [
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
          _createElementVNode("div", _hoisted_5, [
            _cache[19] || (_cache[19] = _createElementVNode("div", { class: "ptka-section-title mb-3" }, "基础设置与保活周期", -1)),
            _createElementVNode("div", _hoisted_6, [
              _createElementVNode("div", _hoisted_7, [
                _cache[16] || (_cache[16] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "启用插件"),
                  _createElementVNode("span", null, "开启后按定时计划自动巡检 PT 站保活状态")
                ], -1)),
                _createVNode(_component_v_switch, {
                  modelValue: draft.enabled,
                  "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((draft.enabled) = $event)),
                  color: "primary",
                  "hide-details": ""
                }, null, 8, ["modelValue"])
              ]),
              _createElementVNode("div", _hoisted_8, [
                _cache[17] || (_cache[17] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "自动同步 MP 站点"),
                  _createElementVNode("span", null, "巡检或打开面板时自动导入 MoviePilot 已启用站点")
                ], -1)),
                _createVNode(_component_v_switch, {
                  modelValue: draft.auto_sync_sites,
                  "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((draft.auto_sync_sites) = $event)),
                  color: "primary",
                  "hide-details": ""
                }, null, 8, ["modelValue"])
              ])
            ]),
            _createElementVNode("div", _hoisted_9, [
              _createVNode(_component_v_text_field, {
                modelValue: draft.cron,
                "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((draft.cron) = $event)),
                label: "巡检定时 Cron",
                placeholder: "0 9 * * *",
                hint: "默认每天 09:00 检查一次",
                "persistent-hint": "",
                variant: "outlined",
                density: "compact"
              }, null, 8, ["modelValue"]),
              _createVNode(_component_v_text_field, {
                modelValue: draft.default_keepalive_days,
                "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((draft.default_keepalive_days) = $event)),
                modelModifiers: { number: true },
                type: "number",
                min: "1",
                max: "3650",
                label: "默认保活周期（天）",
                hint: "新站点默认多少天内需登录一次",
                "persistent-hint": "",
                variant: "outlined",
                density: "compact"
              }, null, 8, ["modelValue"]),
              _createVNode(_component_v_text_field, {
                modelValue: draft.remind_before_days,
                "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((draft.remind_before_days) = $event)),
                modelModifiers: { number: true },
                type: "number",
                min: "0",
                max: "365",
                label: "提前提醒天数（天）",
                hint: "距离到期还剩多少天开始提醒",
                "persistent-hint": "",
                variant: "outlined",
                density: "compact"
              }, null, 8, ["modelValue"])
            ]),
            _createElementVNode("div", _hoisted_10, [
              _cache[18] || (_cache[18] = _createElementVNode("div", null, [
                _createElementVNode("strong", null, "仅在有临期或逾期站点时推送提醒"),
                _createElementVNode("span", null, "开启后全部站点均安全时不打扰；关闭则每次巡检都推送汇总")
              ], -1)),
              _createVNode(_component_v_switch, {
                modelValue: draft.only_notify_when_due,
                "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((draft.only_notify_when_due) = $event)),
                color: "primary",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ])
          ]),
          _createElementVNode("div", _hoisted_11, [
            _createElementVNode("div", _hoisted_12, [
              _cache[21] || (_cache[21] = _createElementVNode("div", { class: "ptka-section-title" }, "提醒通知配置", -1)),
              _createVNode(_component_v_btn, {
                size: "small",
                color: "secondary",
                variant: "tonal",
                "prepend-icon": "mdi-bell-ring-outline",
                loading: testing.value,
                onClick: sendTestNotify
              }, {
                default: _withCtx(() => [...(_cache[20] || (_cache[20] = [
                  _createTextVNode(" 发送测试通知 ", -1)
                ]))]),
                _: 1
              }, 8, ["loading"])
            ]),
            _createElementVNode("div", _hoisted_13, [
              _cache[22] || (_cache[22] = _createElementVNode("div", null, [
                _createElementVNode("strong", null, "启用消息提醒"),
                _createElementVNode("span", null, "优先使用下方独立 TG Bot 推送，未填时回退 MoviePilot 系统通知")
              ], -1)),
              _createVNode(_component_v_switch, {
                modelValue: draft.notify,
                "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((draft.notify) = $event)),
                color: "primary",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _createElementVNode("div", _hoisted_14, [
              _createVNode(_component_v_text_field, {
                modelValue: draft.tg_bot_token,
                "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((draft.tg_bot_token) = $event)),
                type: showToken.value ? 'text' : 'password',
                label: "TG Bot Token（可选）",
                placeholder: "123456789:AA...",
                variant: "outlined",
                density: "compact",
                "hide-details": "",
                "append-inner-icon": showToken.value ? 'mdi-eye-off-outline' : 'mdi-eye-outline',
                "onClick:appendInner": _cache[10] || (_cache[10] = $event => (showToken.value = !showToken.value))
              }, null, 8, ["modelValue", "type", "append-inner-icon"]),
              _createVNode(_component_v_text_field, {
                modelValue: draft.tg_chat_id,
                "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((draft.tg_chat_id) = $event)),
                label: "TG Chat ID（可选）",
                placeholder: "例如 123456789 或 -100...",
                variant: "outlined",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _createVNode(_component_v_text_field, {
              modelValue: draft.tg_api_base,
              "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((draft.tg_api_base) = $event)),
              label: "TG Bot API 地址（可选）",
              placeholder: "https://api.telegram.org",
              hint: "如需反代可填写自定义地址，留空默认官方地址",
              "persistent-hint": "",
              variant: "outlined",
              density: "compact"
            }, null, 8, ["modelValue"])
          ])
        ]),
        _createElementVNode("div", _hoisted_15, [
          _createVNode(_component_v_btn, {
            variant: "tonal",
            color: "secondary",
            "prepend-icon": "mdi-view-dashboard-outline",
            onClick: _cache[13] || (_cache[13] = $event => (emit('switch')))
          }, {
            default: _withCtx(() => [...(_cache[23] || (_cache[23] = [
              _createTextVNode(" 保活看板 ", -1)
            ]))]),
            _: 1
          }),
          _createElementVNode("div", _hoisted_16, [
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[14] || (_cache[14] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[24] || (_cache[24] = [
                _createTextVNode("取消", -1)
              ]))]),
              _: 1
            }),
            _createVNode(_component_v_btn, {
              color: "primary",
              variant: "elevated",
              "prepend-icon": "mdi-content-save-outline",
              onClick: saveConfig
            }, {
              default: _withCtx(() => [...(_cache[25] || (_cache[25] = [
                _createTextVNode(" 保存配置 ", -1)
              ]))]),
              _: 1
            })
          ])
        ])
      ]),
      _: 1
    })
  ]))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-257e850b"]]);

export { Config as default };
