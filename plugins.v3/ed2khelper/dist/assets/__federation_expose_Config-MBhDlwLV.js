import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,resolveComponent:_resolveComponent,createVNode:_createVNode,createTextVNode:_createTextVNode,withCtx:_withCtx,renderList:_renderList,Fragment:_Fragment,openBlock:_openBlock,createElementBlock:_createElementBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,toDisplayString:_toDisplayString} = await importShared('vue');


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
const _hoisted_17 = { class: "d-flex align-center justify-space-between px-4 py-3" };
const _hoisted_18 = { class: "d-flex align-center ga-2" };
const _hoisted_19 = { class: "font-weight-bold text-subtitle-1" };
const _hoisted_20 = { class: "px-4 py-3" };
const _hoisted_21 = { class: "d-flex align-center justify-space-between flex-wrap ga-2 mb-3" };
const _hoisted_22 = { class: "ed2k-picker-path" };
const _hoisted_23 = {
  key: 1,
  class: "d-flex justify-center py-8"
};
const _hoisted_24 = {
  key: 2,
  class: "text-center text-medium-emphasis py-6 text-body-2"
};
const _hoisted_25 = {
  key: 3,
  class: "ed2k-picker-list"
};
const _hoisted_26 = ["onClick"];
const _hoisted_27 = { class: "d-flex align-center ga-2" };
const _hoisted_28 = { class: "text-body-2" };
const _hoisted_29 = { class: "d-flex align-center justify-end ga-2 px-4 py-3" };

const {computed,onBeforeUnmount,onMounted,ref,watch} = await importShared('vue');



const _sfc_main = {
  __name: 'Config',
  props: {
  initialConfig: { type: Object, default: () => ({}) },
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'Ed2kHelper' },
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
  el.style.maxWidth = 'min(1080px, 95vw)';
  el.style.width = 'min(1080px, 95vw)';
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

const storageOptions = ref([
  { title: '本地存储 (local)', value: 'local' },
  { title: '115网盘Pro', value: '115网盘Pro' },
  { title: '115网盘Pro2', value: '115网盘Pro2' },
]);

function parseEntry(raw) {
  const s = String(raw || '').trim();
  if (!s) return null
  const idx = s.indexOf('::');
  if (idx > 0) {
    return { storage: s.slice(0, idx).trim() || 'local', path: s.slice(idx + 2).trim() || '/' }
  }
  return { storage: 'local', path: s }
}

const rootList = ref([]);
function syncRootsFromConfig(cfg) {
  const items = [];
  const seen = new Set();
  for (let i = 1; i <= 8; i++) {
    const val = String(cfg?.[`local_root_${i}`] || cfg?.[`root_dir_${i}`] || '').trim();
    const parsed = parseEntry(val);
    if (parsed && !seen.has(`${parsed.storage}::${parsed.path}`)) {
      seen.add(`${parsed.storage}::${parsed.path}`);
      items.push(parsed);
    }
  }
  const legacy = String(cfg?.roots || cfg?.root_dirs || '').split(/\r?\n/);
  for (const line of legacy) {
    const parsed = parseEntry(line);
    if (parsed && !seen.has(`${parsed.storage}::${parsed.path}`)) {
      seen.add(`${parsed.storage}::${parsed.path}`);
      items.push(parsed);
    }
  }
  rootList.value = items.length ? items : [{ storage: 'local', path: '' }];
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

async function loadMeta() {
  if (!props.api?.get) return
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/dashboard`);
    if (res?.success) {
      if (Array.isArray(res.channels)) channels.value = res.channels;
      if (Array.isArray(res.storage_options) && res.storage_options.length) {
        storageOptions.value = res.storage_options;
      }
    }
  } catch {
    // ignore
  }
}

function addRootRow() {
  if (rootList.value.length < 8) rootList.value.push({ storage: 'local', path: '' });
}

function removeRootRow(idx) {
  rootList.value.splice(idx, 1);
}

// 目录浏览选择弹窗
const pickerOpen = ref(false);
const pickerIdx = ref(0);
const pickerStorage = ref('local');
const pickerPath = ref('/');
const pickerParent = ref(null);
const pickerDirs = ref([]);
const pickerLoading = ref(false);
const pickerErr = ref('');

async function loadPickerDirs(path) {
  pickerLoading.value = true;
  pickerErr.value = '';
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/list_dirs`, {
      storage: pickerStorage.value,
      path: path || '/',
    });
    if (res) {
      pickerPath.value = res.path || path || '/';
      pickerParent.value = res.parent || null;
      pickerDirs.value = Array.isArray(res.dirs) ? res.dirs : [];
      if (!res.success && res.message) pickerErr.value = res.message;
    }
  } catch (err) {
    pickerErr.value = `读取目录失败：${err?.message || err}`;
  } finally {
    pickerLoading.value = false;
  }
}

function openDirPicker(idx) {
  pickerIdx.value = idx;
  const row = rootList.value[idx] || { storage: 'local', path: '/' };
  pickerStorage.value = row.storage || 'local';
  pickerOpen.value = true;
  void loadPickerDirs(row.path || '/');
}

function confirmPickerDir() {
  if (rootList.value[pickerIdx.value]) {
    rootList.value[pickerIdx.value].path = pickerPath.value;
  }
  pickerOpen.value = false;
}

const savedNotice = ref(false);
function handleSave() {
  const payload = clone(draft.value);
  delete payload.root_dirs;
  delete payload.roots;
  const cleaned = rootList.value
    .map(it => {
      const p = String(it.path || '').trim();
      if (!p) return ''
      const st = String(it.storage || 'local').trim() || 'local';
      return st === 'local' ? p : `${st}::${p}`
    })
    .filter(Boolean);
  for (let i = 1; i <= 8; i++) {
    payload[`local_root_${i}`] = cleaned[i - 1] || '';
  }
  emit('save', payload);
  savedNotice.value = true;
  setTimeout(() => { savedNotice.value = false; }, 1800);
}

onMounted(() => {
  expandHostDialog();
  void loadMeta();
});
onBeforeUnmount(() => restoreHostDialog());

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_switch = _resolveComponent("v-switch");
  const _component_v_select = _resolveComponent("v-select");
  const _component_v_text_field = _resolveComponent("v-text-field");
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_divider = _resolveComponent("v-divider");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_progress_circular = _resolveComponent("v-progress-circular");
  const _component_v_card = _resolveComponent("v-card");
  const _component_v_dialog = _resolveComponent("v-dialog");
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
          _cache[12] || (_cache[12] = _createElementVNode("div", { class: "ed2k-header-brand" }, [
            _createElementVNode("div", { class: "ed2k-brand-badge" }, "eD2k"),
            _createElementVNode("div", null, [
              _createElementVNode("div", { class: "ed2k-eyebrow" }, "ED2K HELPER · CONFIG"),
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
            _cache[15] || (_cache[15] = _createElementVNode("div", { class: "ed2k-section-title mb-3" }, "01 · 基础设置", -1)),
            _createElementVNode("div", _hoisted_5, [
              _createElementVNode("div", _hoisted_6, [
                _cache[13] || (_cache[13] = _createElementVNode("div", null, [
                  _createElementVNode("strong", null, "启用 ed2k 生成助手"),
                  _createElementVNode("span", null, "开启本地/115目录浏览、单文件与批量 eD2k 生成")
                ], -1)),
                _createVNode(_component_v_switch, {
                  modelValue: draft.value.enabled,
                  "onUpdate:modelValue": _cache[1] || (_cache[1] = $event => ((draft.value.enabled) = $event)),
                  color: "primary",
                  "hide-details": ""
                }, null, 8, ["modelValue"])
              ]),
              _createElementVNode("div", _hoisted_7, [
                _cache[14] || (_cache[14] = _createElementVNode("div", null, [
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
              _cache[17] || (_cache[17] = _createElementVNode("div", null, [
                _createElementVNode("div", { class: "ed2k-section-title" }, "02 · 扫描目录（本地 / 115 网盘）"),
                _createElementVNode("div", { class: "ed2k-section-desc" }, "选择存储位置后，可手动输入或点击右侧图标下拉浏览选择本地目录或 115 网盘目录（最多 8 个）。")
              ], -1)),
              _createVNode(_component_v_btn, {
                size: "small",
                color: "primary",
                variant: "tonal",
                "prepend-icon": "mdi-plus",
                disabled: rootList.value.length >= 8,
                onClick: addRootRow
              }, {
                default: _withCtx(() => [...(_cache[16] || (_cache[16] = [
                  _createTextVNode(" 添加目录 ", -1)
                ]))]),
                _: 1
              }, 8, ["disabled"])
            ]),
            _createElementVNode("div", _hoisted_10, [
              (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(rootList.value, (item, idx) => {
                return (_openBlock(), _createElementBlock("div", {
                  key: idx,
                  class: "ed2k-root-item"
                }, [
                  _createVNode(_component_v_select, {
                    modelValue: item.storage,
                    "onUpdate:modelValue": $event => ((item.storage) = $event),
                    items: storageOptions.value,
                    "item-title": "title",
                    "item-value": "value",
                    label: "存储位置",
                    variant: "outlined",
                    density: "compact",
                    "hide-details": "",
                    class: "ed2k-storage-select"
                  }, null, 8, ["modelValue", "onUpdate:modelValue", "items"]),
                  _createVNode(_component_v_text_field, {
                    modelValue: item.path,
                    "onUpdate:modelValue": $event => ((item.path) = $event),
                    label: `目录路径 ${idx + 1}`,
                    placeholder: item.storage === 'local' ? '/downloads 或 /media/movies' : '/LTX999 或 /媒体库',
                    variant: "outlined",
                    density: "compact",
                    "hide-details": "",
                    class: "flex-grow-1"
                  }, {
                    "append-inner": _withCtx(() => [
                      _createVNode(_component_v_btn, {
                        icon: "mdi-folder-search-outline",
                        size: "x-small",
                        variant: "text",
                        color: "primary",
                        title: "浏览选择目录",
                        onClick: $event => (openDirPicker(idx))
                      }, null, 8, ["onClick"])
                    ]),
                    _: 2
                  }, 1032, ["modelValue", "onUpdate:modelValue", "label", "placeholder"]),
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
            _cache[18] || (_cache[18] = _createElementVNode("div", { class: "ed2k-section-title mb-3" }, "03 · 扫描参数与通知渠道", -1)),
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
            default: _withCtx(() => [...(_cache[19] || (_cache[19] = [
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
              default: _withCtx(() => [...(_cache[20] || (_cache[20] = [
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
              default: _withCtx(() => [...(_cache[21] || (_cache[21] = [
                _createTextVNode(" 保存 ", -1)
              ]))]),
              _: 1
            })
          ])
        ]),
        _createVNode(_component_v_dialog, {
          modelValue: pickerOpen.value,
          "onUpdate:modelValue": _cache[11] || (_cache[11] = $event => ((pickerOpen).value = $event)),
          "max-width": "640"
        }, {
          default: _withCtx(() => [
            _createVNode(_component_v_card, { class: "ed2k-picker-card" }, {
              default: _withCtx(() => [
                _createElementVNode("div", _hoisted_17, [
                  _createElementVNode("div", _hoisted_18, [
                    _createVNode(_component_v_icon, {
                      icon: "mdi-folder-search-outline",
                      color: "primary",
                      size: "20"
                    }),
                    _createElementVNode("span", _hoisted_19, " 选择目录（" + _toDisplayString(pickerStorage.value === 'local' ? '本地存储' : pickerStorage.value) + "） ", 1)
                  ]),
                  _createVNode(_component_v_btn, {
                    icon: "mdi-close",
                    size: "small",
                    variant: "text",
                    onClick: _cache[8] || (_cache[8] = $event => (pickerOpen.value = false))
                  })
                ]),
                _createVNode(_component_v_divider),
                _createElementVNode("div", _hoisted_20, [
                  _createElementVNode("div", _hoisted_21, [
                    _createElementVNode("div", _hoisted_22, _toDisplayString(pickerPath.value), 1),
                    (pickerParent.value)
                      ? (_openBlock(), _createBlock(_component_v_btn, {
                          key: 0,
                          size: "small",
                          variant: "tonal",
                          "prepend-icon": "mdi-arrow-up",
                          loading: pickerLoading.value,
                          onClick: _cache[9] || (_cache[9] = $event => (loadPickerDirs(pickerParent.value)))
                        }, {
                          default: _withCtx(() => [...(_cache[22] || (_cache[22] = [
                            _createTextVNode(" 上一级 ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["loading"]))
                      : _createCommentVNode("", true)
                  ]),
                  (pickerErr.value)
                    ? (_openBlock(), _createBlock(_component_v_alert, {
                        key: 0,
                        type: "warning",
                        variant: "tonal",
                        density: "compact",
                        class: "mb-3"
                      }, {
                        default: _withCtx(() => [
                          _createTextVNode(_toDisplayString(pickerErr.value), 1)
                        ]),
                        _: 1
                      }))
                    : _createCommentVNode("", true),
                  (pickerLoading.value)
                    ? (_openBlock(), _createElementBlock("div", _hoisted_23, [
                        _createVNode(_component_v_progress_circular, {
                          indeterminate: "",
                          color: "primary",
                          size: "26"
                        })
                      ]))
                    : (!pickerDirs.value.length)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_24, " 当前目录下没有子文件夹，可直接点击下方「选择当前目录」。 "))
                      : (_openBlock(), _createElementBlock("div", _hoisted_25, [
                          (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(pickerDirs.value, (d) => {
                            return (_openBlock(), _createElementBlock("div", {
                              key: d.path,
                              class: "ed2k-picker-row",
                              onClick: $event => (loadPickerDirs(d.path))
                            }, [
                              _createElementVNode("div", _hoisted_27, [
                                _createVNode(_component_v_icon, {
                                  icon: "mdi-folder",
                                  color: "warning",
                                  size: "18"
                                }),
                                _createElementVNode("span", _hoisted_28, _toDisplayString(d.name), 1)
                              ]),
                              _createVNode(_component_v_icon, {
                                icon: "mdi-chevron-right",
                                size: "18",
                                class: "text-medium-emphasis"
                              })
                            ], 8, _hoisted_26))
                          }), 128))
                        ]))
                ]),
                _createVNode(_component_v_divider),
                _createElementVNode("div", _hoisted_29, [
                  _createVNode(_component_v_btn, {
                    variant: "text",
                    onClick: _cache[10] || (_cache[10] = $event => (pickerOpen.value = false))
                  }, {
                    default: _withCtx(() => [...(_cache[23] || (_cache[23] = [
                      _createTextVNode("取消", -1)
                    ]))]),
                    _: 1
                  }),
                  _createVNode(_component_v_btn, {
                    color: "primary",
                    variant: "elevated",
                    "prepend-icon": "mdi-check",
                    onClick: confirmPickerDir
                  }, {
                    default: _withCtx(() => [...(_cache[24] || (_cache[24] = [
                      _createTextVNode(" 选择当前目录 ", -1)
                    ]))]),
                    _: 1
                  })
                ])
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
const Config = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-c145ea0a"]]);

export { Config as default };
