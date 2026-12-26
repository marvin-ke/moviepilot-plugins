import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,resolveComponent:_resolveComponent,createVNode:_createVNode,createTextVNode:_createTextVNode,withCtx:_withCtx,openBlock:_openBlock,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = {
  class: "ndrp-shell",
  "data-theme": "dark"
};
const _hoisted_2 = { class: "ndrp-header-bar" };
const _hoisted_3 = { class: "d-flex align-center ga-2" };
const _hoisted_4 = { class: "ndrp-main-pane" };
const _hoisted_5 = { class: "ndrp-card mb-3" };
const _hoisted_6 = { class: "ndrp-switch-box mb-3" };
const _hoisted_7 = { class: "ndrp-grid-2" };
const _hoisted_8 = { class: "ndrp-card mb-3" };
const _hoisted_9 = { class: "ndrp-grid-2" };
const _hoisted_10 = { class: "ndrp-footer-bar" };
const _hoisted_11 = { class: "d-flex align-center ga-2" };

const {onMounted,reactive,ref,watch} = await importShared('vue');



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

const showPwd = ref(false);
const serverOptions = ref([]);
const sourceOptions = ref([
  { title: '央广网', value: 'cnr' },
  { title: '云听', value: 'radiocn' },
  { title: '喜马拉雅', value: 'xmly' },
]);

const draft = reactive({
  enabled: false,
  navidrome_server: '',
  navidrome_username: '',
  navidrome_password: '',
  cron: '0 3 * * *',
  enable_sources: [],
});

function applyInitial(cfg) {
  if (!cfg || typeof cfg !== 'object') return
  draft.enabled = Boolean(cfg.enabled ?? false);
  draft.navidrome_server = String(cfg.navidrome_server || '');
  draft.navidrome_username = String(cfg.navidrome_username || '');
  draft.navidrome_password = String(cfg.navidrome_password || '');
  draft.cron = String(cfg.cron || '0 3 * * *');
  draft.enable_sources = Array.isArray(cfg.enable_sources) ? [...cfg.enable_sources] : [];
}

watch(() => props.initialConfig, applyInitial, { immediate: true, deep: true });

async function loadOptions() {
  try {
    const res = await props.api.get('plugin/NavidromeRadioPro/status');
    if (res?.success && res.data) {
      if (Array.isArray(res.data.servers)) serverOptions.value = res.data.servers;
      if (Array.isArray(res.data.sources) && res.data.sources.length) {
        sourceOptions.value = res.data.sources;
      }
    }
  } catch (_) {
    // 忽略加载失败，保留默认选项
  }
}

function saveConfig() {
  emit('save', {
    enabled: Boolean(draft.enabled),
    navidrome_server: String(draft.navidrome_server || '').trim(),
    navidrome_username: String(draft.navidrome_username || '').trim(),
    navidrome_password: String(draft.navidrome_password || ''),
    cron: String(draft.cron || '0 3 * * *').trim() || '0 3 * * *',
    enable_sources: Array.isArray(draft.enable_sources) ? [...draft.enable_sources] : [],
  });
}

onMounted(loadOptions);

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_select = _resolveComponent("v-select");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createVNode(_component_v_theme_provider, {
      theme: "dark",
      class: "ndrp-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_2, [
          _cache[10] || (_cache[10] = _createElementVNode("div", { class: "ndrp-header-brand" }, [
            _createElementVNode("div", { class: "ndrp-brand-badge" }, "FM"),
            _createElementVNode("div", null, [
              _createElementVNode("div", { class: "ndrp-eyebrow" }, "NAVIDROME RADIO PRO · CONFIG"),
              _createElementVNode("div", { class: "ndrp-header-title" }, "Navidrome电台源Pro - 插件配置")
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
          _createElementVNode("div", _hoisted_5, [
            _cache[12] || (_cache[12] = _createElementVNode("div", { class: "ndrp-section-title mb-3" }, "基础设置与定时周期", -1)),
            _createElementVNode("div", _hoisted_6, [
              _cache[11] || (_cache[11] = _createElementVNode("div", null, [
                _createElementVNode("strong", null, "启用插件"),
                _createElementVNode("span", null, "开启后按 Cron 定时同步公开电台到 Navidrome")
              ], -1)),
              _createVNode(_component_v_switch, {
                modelValue: draft.enabled,
                "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((draft.enabled) = $event)),
                color: "primary",
                "hide-details": ""
              }, null, 8, ["modelValue"])
            ]),
            _createElementVNode("div", _hoisted_7, [
              _createVNode(_component_v_select, {
                modelValue: draft.navidrome_server,
                "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((draft.navidrome_server) = $event)),
                items: serverOptions.value,
                "item-title": "title",
                "item-value": "value",
                label: "Navidrome 服务器（必选）",
                placeholder: "从 MP 媒体服务器中选择",
                variant: "outlined",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue", "items"]),
              _createVNode(_component_v_text_field, {
                modelValue: draft.cron,
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((draft.cron) = $event)),
                label: "定时同步 Cron",
                placeholder: "0 3 * * *",
                hint: "默认每天凌晨 03:00 执行",
                "persistent-hint": "",
                variant: "outlined",
                density: "compact"
              }, null, 8, ["modelValue"])
            ])
          ]),
          _createElementVNode("div", _hoisted_8, [
            _cache[13] || (_cache[13] = _createElementVNode("div", { class: "ndrp-section-title mb-3" }, "电台源与管理员凭据", -1)),
            _createVNode(_component_v_select, {
              modelValue: draft.enable_sources,
              "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((draft.enable_sources) = $event)),
              items: sourceOptions.value,
              "item-title": "title",
              "item-value": "value",
              label: "启用的电台源（必选，可多选）",
              multiple: "",
              chips: "",
              "closable-chips": "",
              variant: "outlined",
              density: "compact",
              class: "mb-3"
            }, null, 8, ["modelValue", "items"]),
            _createElementVNode("div", _hoisted_9, [
              _createVNode(_component_v_text_field, {
                modelValue: draft.navidrome_username,
                "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((draft.navidrome_username) = $event)),
                label: "Navidrome 管理员用户（可选）",
                placeholder: "留空则沿用 MP 媒体服务器账号",
                variant: "outlined",
                density: "compact",
                "hide-details": ""
              }, null, 8, ["modelValue"]),
              _createVNode(_component_v_text_field, {
                modelValue: draft.navidrome_password,
                "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((draft.navidrome_password) = $event)),
                type: showPwd.value ? 'text' : 'password',
                label: "Navidrome 密码（可选）",
                placeholder: "填写上方用户名时必填",
                variant: "outlined",
                density: "compact",
                "hide-details": "",
                "append-inner-icon": showPwd.value ? 'mdi-eye-off-outline' : 'mdi-eye-outline',
                "onClick:appendInner": _cache[7] || (_cache[7] = $event => (showPwd.value = !showPwd.value))
              }, null, 8, ["modelValue", "type", "append-inner-icon"])
            ])
          ])
        ]),
        _createElementVNode("div", _hoisted_10, [
          _createVNode(_component_v_btn, {
            variant: "tonal",
            color: "secondary",
            "prepend-icon": "mdi-radio-tower",
            onClick: _cache[8] || (_cache[8] = $event => (emit('switch')))
          }, {
            default: _withCtx(() => [...(_cache[14] || (_cache[14] = [
              _createTextVNode(" 电台看板 ", -1)
            ]))]),
            _: 1
          }),
          _createElementVNode("div", _hoisted_11, [
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[9] || (_cache[9] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[15] || (_cache[15] = [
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
              default: _withCtx(() => [...(_cache[16] || (_cache[16] = [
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
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-fa9bed41"]]);

export { Config as default };
