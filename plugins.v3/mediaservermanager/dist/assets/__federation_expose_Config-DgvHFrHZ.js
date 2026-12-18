import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementVNode:_createElementVNode,createVNode:_createVNode,toDisplayString:_toDisplayString,createElementBlock:_createElementBlock} = await importShared('vue');


const _hoisted_1 = { class: "meta-config" };
const _hoisted_2 = {
  class: "module-panel",
  "aria-label": "元数据刷新"
};
const _hoisted_3 = { class: "settings-stack mt-4" };
const _hoisted_4 = { class: "setting-row setting-row--featured" };
const _hoisted_5 = { class: "settings-grid" };
const _hoisted_6 = { class: "setting-row" };
const _hoisted_7 = { class: "setting-row" };
const _hoisted_8 = { class: "settings-grid" };
const _hoisted_9 = { class: "settings-grid" };
const _hoisted_10 = { class: "settings-grid" };
const _hoisted_11 = { class: "setting-row" };
const _hoisted_12 = { class: "settings-grid" };
const _hoisted_13 = { class: "setting-row" };
const _hoisted_14 = {
  class: "info-panel",
  role: "note"
};
const _hoisted_15 = { class: "page-actions" };

const {computed,ref,watch} = await importShared('vue');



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

const clone = value => JSON.parse(JSON.stringify(value || {}));
const draft = ref(clone(props.initialConfig));
const saved = ref(false);
const showTgToken = ref(false);

watch(() => props.initialConfig, value => {
  draft.value = clone(value);
}, { deep: true });

const serverOptions = computed(() => draft.value._server_options || []);
const libraryOptions = computed(() => draft.value._library_options || []);
const isRecentScope = computed(() => (draft.value.meta_refresh_scope || 'recent') === 'recent');

const metaRefreshLibrariesModel = computed({
  get() {
    const val = draft.value.meta_refresh_libraries;
    if (Array.isArray(val)) return val.map(v => String(v || '').trim()).filter(Boolean)
    return String(val || '').split(',').map(v => v.trim()).filter(Boolean)
  },
  set(next) {
    draft.value.meta_refresh_libraries = Array.isArray(next)
      ? next.map(v => String(v || '').trim()).filter(Boolean)
      : [];
  },
});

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

return (_ctx, _cache) => {
  const _component_VAlert = _resolveComponent("VAlert");
  const _component_VSwitch = _resolveComponent("VSwitch");
  const _component_VSelect = _resolveComponent("VSelect");
  const _component_VTextField = _resolveComponent("VTextField");
  const _component_VCombobox = _resolveComponent("VCombobox");
  const _component_VIcon = _resolveComponent("VIcon");
  const _component_VBtn = _resolveComponent("VBtn");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    (!draft.value.enabled)
      ? (_openBlock(), _createBlock(_component_VAlert, {
          key: 0,
          class: "mb-4",
          type: "warning",
          variant: "tonal",
          icon: "mdi-database-off-outline"
        }, {
          default: _withCtx(() => [...(_cache[18] || (_cache[18] = [
            _createTextVNode(" 插件当前未启用。你仍可编辑配置，启用后才会执行元数据刷新。 ", -1)
          ]))]),
          _: 1
        }))
      : _createCommentVNode("", true),
    _createElementVNode("section", _hoisted_2, [
      _cache[25] || (_cache[25] = _createElementVNode("div", { class: "editor-heading" }, [
        _createElementVNode("div", null, [
          _createElementVNode("h2", null, "元数据刷新"),
          _createElementVNode("p", null, "支持按最新入库天数仅刷新新入库条目的缺失元数据与图片，避免每次全库扫描。")
        ])
      ], -1)),
      _createElementVNode("div", _hoisted_3, [
        _createElementVNode("div", _hoisted_4, [
          _cache[19] || (_cache[19] = _createElementVNode("div", null, [
            _createElementVNode("strong", null, "启用插件"),
            _createElementVNode("span", null, "开启媒体库元数据定时与立即刷新总开关")
          ], -1)),
          _createVNode(_component_VSwitch, {
            modelValue: draft.value.enabled,
            "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((draft.value.enabled) = $event)),
            color: "primary",
            "hide-details": ""
          }, null, 8, ["modelValue"])
        ]),
        _createElementVNode("div", _hoisted_5, [
          _createElementVNode("div", _hoisted_6, [
            _cache[20] || (_cache[20] = _createElementVNode("div", null, [
              _createElementVNode("strong", null, "启用定时元数据刷新"),
              _createElementVNode("span", null, "按下方指定时间或间隔自动触发元数据补缺/刷新")
            ], -1)),
            _createVNode(_component_VSwitch, {
              modelValue: draft.value.meta_refresh_enabled,
              "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((draft.value.meta_refresh_enabled) = $event)),
              color: "primary",
              "hide-details": ""
            }, null, 8, ["modelValue"])
          ]),
          _createElementVNode("div", _hoisted_7, [
            _cache[21] || (_cache[21] = _createElementVNode("div", null, [
              _createElementVNode("strong", null, "保存后立即执行一次"),
              _createElementVNode("span", null, "点击底部「保存设置」后立即在后台执行一次")
            ], -1)),
            _createVNode(_component_VSwitch, {
              modelValue: draft.value.meta_refresh_run_once,
              "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((draft.value.meta_refresh_run_once) = $event)),
              color: "primary",
              "hide-details": ""
            }, null, 8, ["modelValue"])
          ])
        ]),
        _createElementVNode("div", _hoisted_8, [
          _createVNode(_component_VSelect, {
            modelValue: draft.value.meta_refresh_scope,
            "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((draft.value.meta_refresh_scope) = $event)),
            items: [
              { title: '仅最新入库（按天数，不扫全库）（推荐）', value: 'recent' },
              { title: '全部媒体库（扫描所选库）', value: 'library' },
            ],
            label: "刷新范围",
            variant: "outlined",
            "hide-details": ""
          }, null, 8, ["modelValue"]),
          (isRecentScope.value)
            ? (_openBlock(), _createBlock(_component_VTextField, {
                key: 0,
                modelValue: draft.value.meta_refresh_days,
                "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((draft.value.meta_refresh_days) = $event)),
                modelModifiers: { number: true },
                label: "最新入库天数",
                type: "number",
                min: "1",
                variant: "outlined",
                hint: "仅刷新最近 N 天内入库的影片/剧集，不扫描旧库",
                "persistent-hint": ""
              }, null, 8, ["modelValue"]))
            : (_openBlock(), _createBlock(_component_VTextField, {
                key: 1,
                modelValue: draft.value.meta_refresh_interval,
                "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((draft.value.meta_refresh_interval) = $event)),
                modelModifiers: { number: true },
                label: "定时刷新间隔（小时）",
                type: "number",
                min: "0",
                variant: "outlined",
                hint: "填 0 表示不开启定时，仅在需要时手动触发",
                "persistent-hint": ""
              }, null, 8, ["modelValue"]))
        ]),
        _createElementVNode("div", _hoisted_9, [
          _createVNode(_component_VSelect, {
            modelValue: draft.value.meta_refresh_mode,
            "onUpdate:modelValue": _cache[6] || (_cache[6] = $event => ((draft.value.meta_refresh_mode) = $event)),
            items: [
              { title: '仅补全缺失元数据与图片（推荐）', value: 'missing' },
              { title: '强制全量覆盖元数据与图片', value: 'full' },
            ],
            label: "元数据刷新模式",
            variant: "outlined",
            "hide-details": ""
          }, null, 8, ["modelValue"]),
          (isRecentScope.value)
            ? (_openBlock(), _createBlock(_component_VTextField, {
                key: 0,
                modelValue: draft.value.meta_refresh_interval,
                "onUpdate:modelValue": _cache[7] || (_cache[7] = $event => ((draft.value.meta_refresh_interval) = $event)),
                modelModifiers: { number: true },
                label: "定时刷新间隔（小时）",
                type: "number",
                min: "0",
                variant: "outlined",
                hint: "填 0 表示不按间隔定时（可改用下方指定时间/Cron）",
                "persistent-hint": ""
              }, null, 8, ["modelValue"]))
            : _createCommentVNode("", true)
        ]),
        _createVNode(_component_VTextField, {
          modelValue: draft.value.meta_refresh_cron,
          "onUpdate:modelValue": _cache[8] || (_cache[8] = $event => ((draft.value.meta_refresh_cron) = $event)),
          label: "定时执行时间 / Cron（可选）",
          placeholder: "例如：03:00 或 03:00,15:00 或 0 3 * * *",
          variant: "outlined",
          clearable: "",
          hint: "支持填写具体时间（如 03:00、03:00,15:00）或 5 位 Cron（如 0 3 * * *）；填写后优先按指定时间执行，留空则按上方间隔小时执行",
          "persistent-hint": ""
        }, null, 8, ["modelValue"]),
        _createElementVNode("div", _hoisted_10, [
          _createVNode(_component_VSelect, {
            modelValue: draft.value.mediaservers,
            "onUpdate:modelValue": _cache[9] || (_cache[9] = $event => ((draft.value.mediaservers) = $event)),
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
            "hide-details": ""
          }, null, 8, ["modelValue", "items"]),
          _createVNode(_component_VCombobox, {
            modelValue: metaRefreshLibrariesModel.value,
            "onUpdate:modelValue": _cache[10] || (_cache[10] = $event => ((metaRefreshLibrariesModel).value = $event)),
            items: libraryOptions.value,
            label: "指定媒体库名称（可选）",
            placeholder: "留空则刷新上方所选服务器下的全部媒体库",
            multiple: "",
            chips: "",
            "closable-chips": "",
            clearable: "",
            variant: "outlined",
            hint: "直接下拉勾选媒体库，也可手动输入后回车添加；留空刷新全部媒体库",
            "persistent-hint": ""
          }, null, 8, ["modelValue", "items"])
        ]),
        _createElementVNode("div", _hoisted_11, [
          _cache[22] || (_cache[22] = _createElementVNode("div", null, [
            _createElementVNode("strong", null, "刷新完成发送通知"),
            _createElementVNode("span", null, "仅在有条目被刷新时发送汇总（填写下方 TG 机器人后优先走 TG，留空默认用 MP 通知）")
          ], -1)),
          _createVNode(_component_VSwitch, {
            modelValue: draft.value.meta_refresh_notify,
            "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((draft.value.meta_refresh_notify) = $event)),
            color: "primary",
            "hide-details": ""
          }, null, 8, ["modelValue"])
        ]),
        _createElementVNode("div", _hoisted_12, [
          _createVNode(_component_VTextField, {
            modelValue: draft.value.proxy,
            "onUpdate:modelValue": _cache[12] || (_cache[12] = $event => ((draft.value.proxy) = $event)),
            label: "自定义代理（可选）",
            placeholder: "http://10.0.0.100:7890",
            variant: "outlined",
            clearable: "",
            hint: "用于 TG 机器人通知；开启右侧「使用系统代理」时忽略此项",
            "persistent-hint": ""
          }, null, 8, ["modelValue"]),
          _createElementVNode("div", _hoisted_13, [
            _cache[23] || (_cache[23] = _createElementVNode("div", null, [
              _createElementVNode("strong", null, "使用系统代理"),
              _createElementVNode("span", null, "使用 MoviePilot 系统设置中的代理服务器")
            ], -1)),
            _createVNode(_component_VSwitch, {
              modelValue: draft.value.use_system_proxy,
              "onUpdate:modelValue": _cache[13] || (_cache[13] = $event => ((draft.value.use_system_proxy) = $event)),
              color: "primary",
              "hide-details": ""
            }, null, 8, ["modelValue"])
          ]),
          _createVNode(_component_VTextField, {
            modelValue: draft.value.tg_bot_token,
            "onUpdate:modelValue": _cache[14] || (_cache[14] = $event => ((draft.value.tg_bot_token) = $event)),
            label: "TG 机器人 Token（可选）",
            placeholder: "123456:ABC-DEF...",
            type: showTgToken.value ? 'text' : 'password',
            "append-inner-icon": showTgToken.value ? 'mdi-eye-off-outline' : 'mdi-eye-outline',
            variant: "outlined",
            clearable: "",
            hint: "同时填写 Token 与 Chat ID 时优先使用 TG 机器人发送；留空默认用 MP 通知",
            "persistent-hint": "",
            "onClick:appendInner": _cache[15] || (_cache[15] = $event => (showTgToken.value = !showTgToken.value))
          }, null, 8, ["modelValue", "type", "append-inner-icon"]),
          _createVNode(_component_VTextField, {
            modelValue: draft.value.tg_chat_id,
            "onUpdate:modelValue": _cache[16] || (_cache[16] = $event => ((draft.value.tg_chat_id) = $event)),
            label: "TG Chat ID（可选）",
            placeholder: "例如：123456789 或 -100...",
            variant: "outlined",
            clearable: "",
            hint: "接收通知的个人或群组 Chat ID",
            "persistent-hint": ""
          }, null, 8, ["modelValue"])
        ]),
        _createElementVNode("div", _hoisted_14, [
          _createVNode(_component_VIcon, {
            class: "info-panel__icon",
            icon: "mdi-information-outline",
            size: "20"
          }),
          _cache[24] || (_cache[24] = _createElementVNode("div", { class: "info-panel__content" }, " 选择「仅最新入库」时，仅向 Emby / Jellyfin 查询最近 N 天入库的条目逐条补全元数据，不会遍历整个媒体库。 ", -1))
        ])
      ])
    ]),
    _createElementVNode("footer", _hoisted_15, [
      _createVNode(_component_VBtn, {
        variant: "text",
        onClick: _cache[17] || (_cache[17] = $event => (_ctx.$emit('close')))
      }, {
        default: _withCtx(() => [...(_cache[26] || (_cache[26] = [
          _createTextVNode("取消", -1)
        ]))]),
        _: 1
      }),
      _createVNode(_component_VBtn, {
        color: "primary",
        variant: "flat",
        "prepend-icon": "mdi-content-save-outline",
        onClick: saveConfig
      }, {
        default: _withCtx(() => [
          _createTextVNode(_toDisplayString(saved.value ? '已保存' : '保存设置'), 1)
        ]),
        _: 1
      })
    ])
  ]))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-490e64fe"]]);

export { Config as default };
