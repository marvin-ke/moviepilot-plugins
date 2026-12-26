import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,resolveComponent:_resolveComponent,createVNode:_createVNode,createTextVNode:_createTextVNode,withCtx:_withCtx,renderList:_renderList,Fragment:_Fragment,openBlock:_openBlock,createElementBlock:_createElementBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode} = await importShared('vue');


const _hoisted_1 = { class: "ed2k-header-bar" };
const _hoisted_2 = { class: "d-flex align-center ga-2" };
const _hoisted_3 = { class: "ed2k-main-pane" };
const _hoisted_4 = { class: "ed2k-card mb-3" };
const _hoisted_5 = { class: "ed2k-grid-2" };
const _hoisted_6 = { class: "ed2k-switch-box" };
const _hoisted_7 = { class: "ed2k-switch-box" };
const _hoisted_8 = { class: "ed2k-card mb-3" };
const _hoisted_9 = { class: "d-flex align-center justify-space-between flex-wrap ga-2 mb-3" };
const _hoisted_10 = { class: "ed2k-roots-list" };
const _hoisted_11 = { class: "ed2k-card" };
const _hoisted_12 = { class: "ed2k-grid-2" };
const _hoisted_13 = { class: "mt-4" };
const _hoisted_14 = { class: "ed2k-footer-bar" };
const _hoisted_15 = { class: "d-flex align-center ga-3" };
const _hoisted_16 = {
  key: 0,
  class: "ed2k-save-notice"
};

const {computed,onBeforeUnmount,onMounted,ref,watch} = await importShared('vue');



const _sfc_main = {
  __name: 'Config',
  props: {
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'Ed2kFileNotify' },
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
  extensions: 'mp4,mkv,avi,mov,wmv,flv,ts,m2ts,rmvb,webm,iso',
  skip_existing: true,
  parallel_tasks: 1,
  notification: '',
  ...clone(props.initialConfig),
});

const rootList = ref([]);
function syncRootsFromConfig(cfg) {
  const lines = [];
  const legacy = String(cfg?.root_dirs || '').splitlines ? String(cfg.root_dirs).split(/\r?\n/) : String(cfg?.root_dirs || '').split(/\r?\n/);
  for (let i = 1; i <= 50; i++) {
    const val = String(cfg?.[`root_dir_${i}`] || '').trim();
    if (val && !lines.includes(val)) lines.push(val);
  }
  for (const line of legacy) {
    const s = String(line || '').trim();
    if (s && !lines.includes(s)) lines.push(s);
  }
  rootList.value = lines.length ? lines : [''];
}
syncRootsFromConfig(props.initialConfig);

watch(() => props.initialConfig, val => {
  draft.value = { ...draft.value, ...clone(val) };
  syncRootsFromConfig(val);
}, { deep: true });

const channels = ref([]);
const channelItems = computed(() => {
  const list = [...channels.value];
  if (draft.value.notification && !list.some(it => it.value === draft.value.notification)) {
    list.push({ title: `${draft.value.notification}（已停用或已删除）`, value: draft.value.notification });
  }
  return list
});

async function loadChannels() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/dashboard`);
    if (res?.success && Array.isArray(res.channels)) {
      channels.value = res.channels;
    }
  } catch {
    // ignore
  }
}

function addRootRow() {
  if (rootList.value.length < 50) rootList.value.push('');
}

function removeRootRow(idx) {
  rootList.value.splice(idx, 1);
}

const savedNotice = ref(false);
function handleSave() {
  const payload = clone(draft.value);
  delete payload.root_dirs;
  const cleaned = rootList.value.map(v => String(v || '').trim()).filter(Boolean);
  for (let i = 1; i <= 50; i++) {
    payload[`root_dir_${i}`] = cleaned[i - 1] || '';
  }
  emit('save', payload);
  savedNotice.value = true;
  setTimeout(() => { savedNotice.value = false; }, 1800);
}

onMounted(() => {
  expandHostDialog();
  void loadChannels();
});
onBeforeUnmount(() => restoreHostDialog());

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_select = _resolveComponent("v-select");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", {
    ref_key: "rootRef",
    ref: rootRef,
    class: "ed2k-config-shell",
    "data-theme": "dark"
  }, [
    _createVNode(_component_v_theme_provider, {
      theme: "dark",
      class: "ed2k-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_1, [
          _cache[8] || (_cache[8] = _createElementVNode("div", { class: "ed2k-header-brand" }, [
            _createElementVNode("div", { class: "ed2k-brand-badge" }, "eD2k"),
            _createElementVNode("div", null, [
              _createElementVNode("div", { class: "ed2k-eyebrow" }, "ED2K FILE NOTIFY · CONFIG"),
              _createElementVNode("div", { class: "ed2k-header-title" }, "ed2k生成助手 - 插件配置")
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
            _cache[11] || (_cache[11] = _createElementVNode("div", { class: "ed2k-section-title mb-3" }, "01 · 基础设置", -1)),
            _createElementVNode("div", _hoisted_5, [
              _createElementVNode("div", _hoisted_6, [
                _cache[9] || (_cache[9] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "启用 ed2k 生成助手"),
                  _createElementVNode("span", null, "开启本地目录浏览、单文件与批量 eD2k 生成")
                ], -1)),
                _createVNode(_component_v_switch, {
                  modelValue: draft.value.enabled,
                  "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((draft.value.enabled) = $event)),
                  color: "primary",
                  "hide-details": ""
                }, null, 8, ["modelValue"])
              ]),
              _createElementVNode("div", _hoisted_7, [
                _cache[10] || (_cache[10] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "跳过已记录且未变更文件"),
                  _createElementVNode("span", null, "参考历史 Excel 去重，续跑仍保留已完成记录")
                ], -1)),
                _createVNode(_component_v_switch, {
                  modelValue: draft.value.skip_existing,
                  "onUpdate:modelValue": _cache[2] || (_cache[2] = $event => ((draft.value.skip_existing) = $event)),
                  color: "primary",
                  "hide-details": ""
                }, null, 8, ["modelValue"])
              ])
            ])
          ]),
          _createElementVNode("div", _hoisted_8, [
            _createElementVNode("div", _hoisted_9, [
              _cache[13] || (_cache[13] = _createElementVNode("div", null, [
                _createElementVNode("div", { class: "ed2k-section-title" }, "02 · 本地扫描目录"),
                _createElementVNode("div", { class: "ed2k-section-desc" }, "填写容器内可读的本地目录路径，可在「查看数据」中直接浏览并生成 eD2k。")
              ], -1)),
              _createVNode(_component_v_btn, {
                size: "small",
                color: "primary",
                variant: "tonal",
                "prepend-icon": "mdi-plus",
                onClick: addRootRow
              }, {
                default: _withCtx(() => [...(_cache[12] || (_cache[12] = [
                  _createTextVNode(" 添加目录 ", -1)
                ]))]),
                _: 1
              })
            ]),
            _createElementVNode("div", _hoisted_10, [
              (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(rootList.value, (dir, idx) => {
                return (_openBlock(), _createElementBlock("div", {
                  key: idx,
                  class: "ed2k-root-item"
                }, [
                  _createVNode(_component_v_text_field, {
                    modelValue: rootList.value[idx],
                    "onUpdate:modelValue": $event => ((rootList.value[idx]) = $event),
                    label: `本地目录 ${idx + 1}`,
                    placeholder: "/downloads 或 /media/movies",
                    variant: "outlined",
                    density: "compact",
                    "prepend-inner-icon": "mdi-folder-outline",
                    "hide-details": "",
                    class: "flex-grow-1"
                  }, null, 8, ["modelValue", "onUpdate:modelValue", "label"]),
                  (rootList.value.length > 1)
                    ? (_openBlock(), _createBlock(_component_v_btn, {
                        key: 0,
                        icon: "mdi-delete-outline",
                        size: "small",
                        variant: "text",
                        color: "error",
                        onClick: $event => (removeRootRow(idx))
                      }, null, 8, ["onClick"]))
                    : _createCommentVNode("", true)
                ]))
              }), 128))
            ])
          ]),
          _createElementVNode("div", _hoisted_11, [
            _cache[14] || (_cache[14] = _createElementVNode("div", { class: "ed2k-section-title mb-3" }, "03 · 扫描参数与通知渠道", -1)),
            _createElementVNode("div", _hoisted_12, [
              _createVNode(_component_v_text_field, {
                modelValue: draft.value.extensions,
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((draft.value.extensions) = $event)),
                label: "生成 eD2k 的文件扩展名",
                placeholder: "mp4, mkv, iso",
                "prepend-inner-icon": "mdi-file-cog-outline",
                variant: "outlined",
                density: "comfortable",
                clearable: "",
                hint: "英文逗号分隔，不区分大小写；留空恢复默认视频格式",
                "persistent-hint": ""
              }, null, 8, ["modelValue"]),
              _createVNode(_component_v_select, {
                modelValue: draft.value.parallel_tasks,
                "onUpdate:modelValue": _cache[4] || (_cache[4] = $event => ((draft.value.parallel_tasks) = $event)),
                items: [1, 2, 3, 4, 5].map(v => ({ title: `${v} 线程`, value: v })),
                label: "并行计算任务数",
                variant: "outlined",
                density: "comfortable",
                hint: "默认 1；CD2 挂载建议不超过 3，本地磁盘不超过 5",
                "persistent-hint": ""
              }, null, 8, ["modelValue", "items"])
            ]),
            _createElementVNode("div", _hoisted_13, [
              _createVNode(_component_v_select, {
                modelValue: draft.value.notification,
                "onUpdate:modelValue": _cache[5] || (_cache[5] = $event => ((draft.value.notification) = $event)),
                items: channelItems.value,
                label: "通知渠道（可选）",
                placeholder: "留空则不推送通知，仅在数据页下载 Excel",
                variant: "outlined",
                density: "comfortable",
                clearable: "",
                hint: "所选渠道须在 MoviePilot 中启用「插件」通知；支持附件的渠道可直接收到 Excel",
                "persistent-hint": ""
              }, null, 8, ["modelValue", "items"])
            ])
          ])
        ]),
        _createElementVNode("div", _hoisted_14, [
          _createVNode(_component_v_btn, {
            color: "info",
            variant: "tonal",
            "prepend-icon": "mdi-database-eye-outline",
            onClick: _cache[6] || (_cache[6] = $event => (emit('switch')))
          }, {
            default: _withCtx(() => [...(_cache[15] || (_cache[15] = [
              _createTextVNode(" 进入生成面板 ", -1)
            ]))]),
            _: 1
          }),
          _createElementVNode("div", _hoisted_15, [
            (savedNotice.value)
              ? (_openBlock(), _createElementBlock("span", _hoisted_16, "✓ 已保存"))
              : _createCommentVNode("", true),
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[7] || (_cache[7] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[16] || (_cache[16] = [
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
              default: _withCtx(() => [...(_cache[17] || (_cache[17] = [
                _createTextVNode(" 保存 ", -1)
              ]))]),
              _: 1
            })
          ])
        ])
      ]),
      _: 1
    })
  ], 512))
}
}

};
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-99e3740c"]]);

export { Config as default };
