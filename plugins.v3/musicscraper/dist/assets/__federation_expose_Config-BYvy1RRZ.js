import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { F as FlowPipeline, a as FLOW_STEPS, _ as _export_sfc } from './flow-BW_Lw9Qv.js';

const {defineComponent:_defineComponent} = await importShared('vue');

const {createElementVNode:_createElementVNode,resolveComponent:_resolveComponent,createVNode:_createVNode,unref:_unref,withCtx:_withCtx,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,renderList:_renderList,Fragment:_Fragment,openBlock:_openBlock,createElementBlock:_createElementBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,normalizeClass:_normalizeClass} = await importShared('vue');

const _hoisted_1 = { class: "mls-head" };
const _hoisted_2 = { class: "mls-body" };
const _hoisted_3 = { class: "mls-group" };
const _hoisted_4 = { class: "mls-group" };
const _hoisted_5 = { class: "text-caption text-grey mt-2" };
const _hoisted_6 = { class: "mt-2" };
const _hoisted_7 = { class: "mls-group" };
const _hoisted_8 = { class: "mls-source-grid mt-3" };
const _hoisted_9 = { class: "text-caption text-grey mt-2" };
const _hoisted_10 = { class: "mls-order-box mt-2" };
const _hoisted_11 = { class: "mls-order-list" };
const _hoisted_12 = { class: "mls-order-rank" };
const _hoisted_13 = { class: "mls-order-name" };
const _hoisted_14 = { class: "mls-group" };
const _hoisted_15 = { class: "d-flex align-center justify-space-between mb-2" };
const _hoisted_16 = { class: "mls-roots-list" };
const _hoisted_17 = {
  key: 0,
  class: "mls-chips mt-2"
};
const _hoisted_18 = { class: "mls-actions" };
const _hoisted_19 = { class: "mls-head" };
const _hoisted_20 = { class: "mls-head-text" };
const _hoisted_21 = { class: "text-subtitle-1 font-weight-bold" };
const _hoisted_22 = { class: "text-caption text-grey" };
const _hoisted_23 = { class: "pa-4" };
const _hoisted_24 = { class: "d-flex align-center ga-2 mb-3" };
const _hoisted_25 = {
  key: 1,
  class: "d-flex justify-center py-6"
};
const _hoisted_26 = {
  key: 2,
  class: "text-center text-grey py-6 text-body-2"
};
const _hoisted_27 = {
  key: 3,
  class: "mls-picker-list"
};
const _hoisted_28 = ["onClick"];
const _hoisted_29 = { class: "d-flex align-center ga-2" };
const _hoisted_30 = { class: "text-body-2" };
const _hoisted_31 = { class: "mls-actions" };
const {ref,computed,inject,onMounted} = await importShared('vue');
const _sfc_main = /* @__PURE__ */ _defineComponent({
  __name: "Config",
  props: {
    initialConfig: { type: Object, default: () => ({}) },
    api: { type: Object, default: () => ({}) },
    pluginId: { type: String, default: "" },
    sourcePluginId: { type: String, default: "" },
    nativeSubscribe: { type: Function, default: null },
    // 侧栏全页里自己开的这个配置框：宿主不给 AppPage 传 initialConfig，
    // 起头和落盘都得走插件自己的 /config，而不是 emit('save') 交给宿主整体替换。
    standalone: { type: Boolean, default: false }
  },
  emits: ["save", "close", "switch", "layout", "updated"],
  setup(__props, { emit: __emit }) {
    const props = __props;
    const emit = __emit;
    const DEFAULTS = {
      enabled: false,
      // 缺键按开：升级过来的装机没有这一项，默认关会让入口"升级完就消失"
      show_sidebar_nav: true,
      onlyonce: false,
      mode: "",
      cron: "0 3 * * sun",
      scraper_paths: "",
      exclude_paths: "",
      // 识别源留空 = 全部源：预填五个等于把这条规则从界面上抹掉
      resources: [],
      min_score: 3,
      // 关掉时歌词仍由宿主 lrclib / AMLL 取
      fill_lyrics: false,
      direct_write: true,
      lyric_mode: "embed",
      cover_mode: "embed",
      clean_lyrics_yaml: true,
      lrcapi_url: "https://lrc.422000.xyz:42222",
      lrcapi_token: "123456"
    };
    function toResourceList(value) {
      const raw = Array.isArray(value) ? value : String(value ?? "").split(/[;,]/);
      const out = [];
      for (const item of raw) {
        const name = String(item ?? "").trim();
        if (name && !out.includes(name)) out.push(name);
      }
      return out;
    }
    const config = ref({
      ...DEFAULTS,
      ...props.initialConfig || {},
      resources: toResourceList((props.initialConfig || {}).resources)
    });
    const saving = ref(false);
    const showLrcToken = ref(false);
    const audioExtensions = ref([]);
    const snackbar = ref({ show: false, text: "", color: "info" });
    const storageOptions = ref([
      { title: "本地存储 (local)", value: "local" },
      { title: "115网盘Pro", value: "115网盘Pro" },
      { title: "115网盘Pro2", value: "115网盘Pro2" }
    ]);
    function parseRootsFromText(raw) {
      const lines = String(raw || "").split("\n").map((s) => s.trim()).filter(Boolean);
      if (!lines.length) return [{ storage: "local", path: "" }];
      return lines.map((line) => {
        if (line.startsWith("/") || line.startsWith("\\") || /^[a-zA-Z]:[\\/]/.test(line)) {
          return { storage: "local", path: line };
        }
        const idx = line.indexOf(":");
        if (idx > 0) {
          return {
            storage: line.slice(0, idx).trim() || "local",
            path: line.slice(idx + 1).trim() || "/"
          };
        }
        return { storage: "local", path: line };
      });
    }
    const rootList = ref(parseRootsFromText(config.value.scraper_paths));
    function syncRootsToConfig() {
      config.value.scraper_paths = rootList.value.map((r) => {
        const p = String(r.path || "").trim();
        if (!p) return "";
        return r.storage && r.storage !== "local" ? `${r.storage}:${p}` : p;
      }).filter(Boolean).join("\n");
    }
    function addRootRow() {
      if (rootList.value.length >= 12) return;
      rootList.value.push({ storage: "local", path: "" });
    }
    function removeRootRow(idx) {
      rootList.value.splice(idx, 1);
      if (!rootList.value.length) rootList.value.push({ storage: "local", path: "" });
      syncRootsToConfig();
    }
    const pickerOpen = ref(false);
    const pickerIndex = ref(0);
    const pickerStorage = ref("local");
    const pickerPath = ref("/");
    const pickerParent = ref(null);
    const pickerDirs = ref([]);
    const pickerLoading = ref(false);
    const pickerError = ref("");
    async function loadStorageOptions() {
      try {
        const res = await props.api.get(`${base.value}/storage_options`);
        if (res?.success && Array.isArray(res.storage_options) && res.storage_options.length) {
          storageOptions.value = res.storage_options;
        }
      } catch (_) {
      }
    }
    async function loadPickerDirs(path) {
      pickerLoading.value = true;
      pickerError.value = "";
      try {
        const q = `storage=${encodeURIComponent(pickerStorage.value)}&path=${encodeURIComponent(path || "/")}`;
        const res = await props.api.get(`${base.value}/browse_dirs?${q}`);
        pickerPath.value = res?.path || path || "/";
        pickerParent.value = res?.parent ?? null;
        pickerDirs.value = Array.isArray(res?.entries) ? res.entries : [];
        if (res && res.success === false && res.message) {
          pickerError.value = res.message;
        }
      } catch (e) {
        pickerError.value = e?.message || "读取目录失败";
        pickerDirs.value = [];
      } finally {
        pickerLoading.value = false;
      }
    }
    function openDirPicker(idx) {
      const row = rootList.value[idx] || { storage: "local", path: "/" };
      pickerIndex.value = idx;
      pickerStorage.value = row.storage || "local";
      pickerOpen.value = true;
      loadPickerDirs(row.path || "/");
    }
    function confirmPickerDir() {
      if (rootList.value[pickerIndex.value]) {
        rootList.value[pickerIndex.value].path = pickerPath.value;
        syncRootsToConfig();
      }
      pickerOpen.value = false;
    }
    const toast = inject("moviepilot:toast", null);
    const base = computed(() => `plugin/${props.pluginId || props.sourcePluginId}`);
    function notify(msg, color = "info") {
      if (toast) {
        const fn = toast[color] || toast.info;
        fn.call(toast, msg);
        return;
      }
      snackbar.value = { show: true, text: msg, color };
    }
    const modeItems = [
      { title: "只补缺（推荐）", value: "" },
      { title: "强制覆盖已有标签", value: "force_all" }
    ];
    const writeTargetItems = [
      { title: "仅内嵌到歌曲文件（推荐）", value: "embed" },
      { title: "仅外挂文件（.lrc / cover.jpg）", value: "sidecar" },
      { title: "内嵌 + 外挂同时保存", value: "both" }
    ];
    const resourceItems = [
      { title: "网易云 (netease)", value: "netease" },
      { title: "QQ 音乐 (qmusic)", value: "qmusic" },
      { title: "酷狗 (kugou)", value: "kugou" },
      { title: "咪咕 (migu)", value: "migu" },
      { title: "MusicBrainz", value: "musicbrainz" },
      { title: "本地 LrcAPI (lrcapi)", value: "lrcapi" }
    ];
    const picked = computed(() => toResourceList(config.value.resources));
    const sourceNote = computed(
      () => picked.value.length ? `已勾选 ${picked.value.length} 个刮削源，将并行检索并按分数与完整度择优` : `未单独勾选时默认启用全部可用源（${resourceItems.map((i) => i.title.split(" ")[0]).join(" / ")}）`
    );
    function selectAllSources() {
      config.value.resources = resourceItems.map((i) => i.value);
    }
    function selectCommonSources() {
      config.value.resources = ["netease", "qmusic", "lrcapi"];
    }
    function clearSources() {
      config.value.resources = [];
    }
    const orderedSources = computed(() => {
      const list = picked.value.length ? picked.value : resourceItems.map((i) => i.value);
      return list.map((val) => ({
        value: val,
        title: resourceItems.find((i) => i.value === val)?.title || val
      }));
    });
    function moveSource(idx, delta) {
      const list = picked.value.length ? [...picked.value] : resourceItems.map((i) => i.value);
      const target = idx + delta;
      if (target < 0 || target >= list.length) return;
      const tmp = list[idx];
      list[idx] = list[target];
      list[target] = tmp;
      config.value.resources = list;
    }
    function saveConfig() {
      syncRootsToConfig();
      if (props.standalone) return saveStandalone();
      emit("save", config.value);
    }
    async function loadStandalone() {
      try {
        const res = await props.api.get(`${base.value}/config`);
        if (!res) return;
        config.value = {
          ...DEFAULTS,
          ...res,
          onlyonce: false,
          resources: toResourceList(res.resources)
        };
        rootList.value = parseRootsFromText(config.value.scraper_paths);
        audioExtensions.value = Array.isArray(res.audio_extensions) ? res.audio_extensions : [];
      } catch (e) {
        notify(`配置读取失败：${e?.message || e}`, "error");
      }
    }
    async function saveStandalone() {
      saving.value = true;
      try {
        const body = { ...config.value, onlyonce: !!config.value.onlyonce };
        const res = await props.api.post(`${base.value}/config`, body);
        if (res && res.ok === false) {
          notify(res.message || "保存失败", "warning");
          return;
        }
        await loadStandalone();
        notify("配置已保存", "success");
        emit("updated");
      } catch (e) {
        notify(`保存失败：${e?.message || e}`, "error");
      } finally {
        saving.value = false;
      }
    }
    onMounted(() => {
      emit("layout", { maxWidth: "64rem" });
      loadStorageOptions();
      if (props.standalone) loadStandalone();
    });
    return (_ctx, _cache) => {
      const _component_v_spacer = _resolveComponent("v-spacer");
      const _component_v_switch = _resolveComponent("v-switch");
      const _component_v_divider = _resolveComponent("v-divider");
      const _component_v_select = _resolveComponent("v-select");
      const _component_v_col = _resolveComponent("v-col");
      const _component_v_text_field = _resolveComponent("v-text-field");
      const _component_v_row = _resolveComponent("v-row");
      const _component_v_btn = _resolveComponent("v-btn");
      const _component_v_checkbox = _resolveComponent("v-checkbox");
      const _component_v_textarea = _resolveComponent("v-textarea");
      const _component_v_chip = _resolveComponent("v-chip");
      const _component_v_snackbar = _resolveComponent("v-snackbar");
      const _component_v_alert = _resolveComponent("v-alert");
      const _component_v_progress_circular = _resolveComponent("v-progress-circular");
      const _component_v_icon = _resolveComponent("v-icon");
      const _component_v_card = _resolveComponent("v-card");
      const _component_v_dialog = _resolveComponent("v-dialog");
      const _component_v_theme_provider = _resolveComponent("v-theme-provider");
      return _openBlock(), _createBlock(_component_v_theme_provider, { theme: "dark" }, {
        default: _withCtx(() => [
          _createVNode(_component_v_card, {
            flat: "",
            class: _normalizeClass(["mls-card", __props.standalone ? "mls-card-fit" : ""]),
            "data-theme": "dark"
          }, {
            default: _withCtx(() => [
              _createElementVNode("div", _hoisted_1, [
                _cache[24] || (_cache[24] = _createElementVNode("div", { class: "ms-brand-badge mr-3" }, "MS", -1)),
                _cache[25] || (_cache[25] = _createElementVNode("div", { class: "mls-head-text" }, [
                  _createElementVNode("div", { class: "ms-eyebrow" }, "MUSIC SCRAPER · CONFIG"),
                  _createElementVNode("div", { class: "text-h6" }, "音乐刮削助手 · 配置"),
                  _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, " 每个开关最后都落到音乐文件上且无法回滚，先看它管流水线哪一环 ")
                ], -1)),
                _createVNode(_component_v_spacer),
                _createVNode(_component_v_switch, {
                  modelValue: config.value.enabled,
                  "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => config.value.enabled = $event),
                  color: "success",
                  "hide-details": "",
                  inset: "",
                  label: config.value.enabled ? "已启用" : "已停用"
                }, null, 8, ["modelValue", "label"])
              ]),
              _createVNode(_component_v_divider),
              _createElementVNode("div", _hoisted_2, [
                _createElementVNode("section", _hoisted_3, [
                  _cache[26] || (_cache[26] = _createElementVNode("div", { class: "mls-group-title" }, "流程", -1)),
                  _createVNode(FlowPipeline, {
                    steps: _unref(FLOW_STEPS),
                    variant: "config",
                    running: true
                  }, null, 8, ["steps"]),
                  _cache[27] || (_cache[27] = _createElementVNode("div", { class: "mls-docs" }, [
                    _createElementVNode("div", { class: "text-caption mls-warn" }, " 分数调到 1 会把翻唱、钢琴版当成原曲；强制覆盖会替换手工改过的标签 —— 两者都写进文件、无法回滚，先小范围试一轮再全库跑。 "),
                    _createElementVNode("div", { class: "text-caption text-grey mt-1" }, " 目录结构兜底、同分时取哪一份与各源现状可在数据看板中核对。 ")
                  ], -1))
                ]),
                _createElementVNode("section", _hoisted_4, [
                  _cache[29] || (_cache[29] = _createElementVNode("div", { class: "mls-group-title" }, "运行与写入", -1)),
                  _createVNode(_component_v_row, { dense: "" }, {
                    default: _withCtx(() => [
                      _createVNode(_component_v_col, {
                        cols: "12",
                        md: "6"
                      }, {
                        default: _withCtx(() => [
                          _createVNode(_component_v_select, {
                            modelValue: config.value.mode,
                            "onUpdate:modelValue": _cache[1] || (_cache[1] = ($event) => config.value.mode = $event),
                            items: modeItems,
                            label: "写入模式",
                            "hide-details": ""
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
                            modelValue: config.value.cron,
                            "onUpdate:modelValue": _cache[2] || (_cache[2] = ($event) => config.value.cron = $event),
                            label: "执行周期",
                            placeholder: "5 位 cron；星期 0=周一…6=周日、7=周日，留空默认 0 3 * * sun",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      })
                    ]),
                    _: 1
                  }),
                  _createElementVNode("div", _hoisted_5, _toDisplayString(config.value.mode === "force_all" ? "强制覆盖：全库重扫重问，手工改过的标签会被替换（候选里没有的字段不会清空）。" : "只补缺：四项齐全的文件直接跳过，缺哪项补哪项，手工改过的标签不动。") + " 最终是否覆盖取这里与宿主「设置 → 媒体刮削」的较强者。 ", 1),
                  _createVNode(_component_v_switch, {
                    modelValue: config.value.onlyonce,
                    "onUpdate:modelValue": _cache[3] || (_cache[3] = ($event) => config.value.onlyonce = $event),
                    label: "保存后立即运行一次",
                    "hide-details": "",
                    color: "primary",
                    inset: "",
                    class: "mt-2"
                  }, null, 8, ["modelValue"]),
                  _createElementVNode("div", _hoisted_6, [
                    _createVNode(_component_v_switch, {
                      modelValue: config.value.show_sidebar_nav,
                      "onUpdate:modelValue": _cache[4] || (_cache[4] = ($event) => config.value.show_sidebar_nav = $event),
                      label: "在主界面「整理」显示侧栏入口",
                      "hide-details": "",
                      color: "primary",
                      inset: ""
                    }, null, 8, ["modelValue"]),
                    _cache[28] || (_cache[28] = _createElementVNode("div", { class: "text-caption text-grey mt-1" }, " 数据页（逐文件核对与补齐）在这个入口里；关掉不影响周期扫描，也不影响宿主「插件管理 → 配置」。 ", -1))
                  ])
                ]),
                _createElementVNode("section", _hoisted_7, [
                  _cache[35] || (_cache[35] = _createElementVNode("div", { class: "mls-group-title" }, "识别与匹配", -1)),
                  _createVNode(_component_v_row, { dense: "" }, {
                    default: _withCtx(() => [
                      _createVNode(_component_v_col, {
                        cols: "12",
                        md: "4"
                      }, {
                        default: _withCtx(() => [
                          _createVNode(_component_v_text_field, {
                            modelValue: config.value.min_score,
                            "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => config.value.min_score = $event),
                            modelModifiers: { number: true },
                            label: "最低匹配分数（1-3）",
                            type: "number",
                            min: "1",
                            max: "3",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode(_component_v_col, {
                        cols: "12",
                        md: "8",
                        class: "d-flex align-center flex-wrap ga-2"
                      }, {
                        default: _withCtx(() => [
                          _cache[33] || (_cache[33] = _createElementVNode("span", { class: "text-caption text-grey" }, "快捷选择刮削源：", -1)),
                          _createVNode(_component_v_btn, {
                            size: "x-small",
                            variant: "tonal",
                            color: "primary",
                            onClick: selectAllSources
                          }, {
                            default: _withCtx(() => [..._cache[30] || (_cache[30] = [
                              _createTextVNode("全选", -1)
                            ])]),
                            _: 1
                          }),
                          _createVNode(_component_v_btn, {
                            size: "x-small",
                            variant: "tonal",
                            color: "info",
                            onClick: selectCommonSources
                          }, {
                            default: _withCtx(() => [..._cache[31] || (_cache[31] = [
                              _createTextVNode("常用（网易云+QQ+本地）", -1)
                            ])]),
                            _: 1
                          }),
                          _createVNode(_component_v_btn, {
                            size: "x-small",
                            variant: "text",
                            onClick: clearSources
                          }, {
                            default: _withCtx(() => [..._cache[32] || (_cache[32] = [
                              _createTextVNode("清空（默认全部）", -1)
                            ])]),
                            _: 1
                          })
                        ]),
                        _: 1
                      })
                    ]),
                    _: 1
                  }),
                  _createElementVNode("div", _hoisted_8, [
                    (_openBlock(), _createElementBlock(_Fragment, null, _renderList(resourceItems, (item) => {
                      return _createVNode(_component_v_checkbox, {
                        key: item.value,
                        modelValue: config.value.resources,
                        "onUpdate:modelValue": _cache[6] || (_cache[6] = ($event) => config.value.resources = $event),
                        value: item.value,
                        label: item.title,
                        color: "primary",
                        density: "compact",
                        "hide-details": ""
                      }, null, 8, ["modelValue", "value", "label"]);
                    }), 64))
                  ]),
                  _createElementVNode("div", _hoisted_9, _toDisplayString(sourceNote.value) + "。", 1),
                  _createElementVNode("div", _hoisted_10, [
                    _cache[34] || (_cache[34] = _createElementVNode("div", { class: "text-caption text-grey mb-1" }, " 刮削源优先级排序（同分且字段完整度相同时，优先采用排在前面的源）： ", -1)),
                    _createElementVNode("div", _hoisted_11, [
                      (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(orderedSources.value, (item, idx) => {
                        return _openBlock(), _createElementBlock("div", {
                          key: item.value,
                          class: "mls-order-item"
                        }, [
                          _createElementVNode("span", _hoisted_12, "#" + _toDisplayString(idx + 1), 1),
                          _createElementVNode("span", _hoisted_13, _toDisplayString(item.title), 1),
                          _createVNode(_component_v_btn, {
                            icon: "mdi-arrow-up",
                            size: "x-small",
                            variant: "text",
                            density: "compact",
                            disabled: idx === 0,
                            onClick: ($event) => moveSource(idx, -1)
                          }, null, 8, ["disabled", "onClick"]),
                          _createVNode(_component_v_btn, {
                            icon: "mdi-arrow-down",
                            size: "x-small",
                            variant: "text",
                            density: "compact",
                            disabled: idx === orderedSources.value.length - 1,
                            onClick: ($event) => moveSource(idx, 1)
                          }, null, 8, ["disabled", "onClick"])
                        ]);
                      }), 128))
                    ])
                  ]),
                  _createVNode(_component_v_row, {
                    dense: "",
                    class: "mt-2"
                  }, {
                    default: _withCtx(() => [
                      _createVNode(_component_v_col, {
                        cols: "12",
                        md: "7"
                      }, {
                        default: _withCtx(() => [
                          _createVNode(_component_v_text_field, {
                            modelValue: config.value.lrcapi_url,
                            "onUpdate:modelValue": _cache[7] || (_cache[7] = ($event) => config.value.lrcapi_url = $event),
                            label: "本地 LrcAPI 服务地址（支持直接填到 /jsonapi）",
                            placeholder: "https://lrc.422000.xyz:42222/jsonapi",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode(_component_v_col, {
                        cols: "12",
                        md: "5"
                      }, {
                        default: _withCtx(() => [
                          _createVNode(_component_v_text_field, {
                            modelValue: config.value.lrcapi_token,
                            "onUpdate:modelValue": _cache[8] || (_cache[8] = ($event) => config.value.lrcapi_token = $event),
                            type: showLrcToken.value ? "text" : "password",
                            label: "LrcAPI 密钥（Authorization，可选）",
                            placeholder: "如开启鉴权请填写",
                            density: "compact",
                            "hide-details": "",
                            "append-inner-icon": showLrcToken.value ? "mdi-eye-off-outline" : "mdi-eye-outline",
                            "onClick:appendInner": _cache[9] || (_cache[9] = ($event) => showLrcToken.value = !showLrcToken.value)
                          }, null, 8, ["modelValue", "type", "append-inner-icon"])
                        ]),
                        _: 1
                      })
                    ]),
                    _: 1
                  }),
                  _createVNode(_component_v_switch, {
                    modelValue: config.value.direct_write,
                    "onUpdate:modelValue": _cache[10] || (_cache[10] = ($event) => config.value.direct_write = $event),
                    label: "直接写入标签、封面与歌词（不走 MP 刮削链，无 115 刷屏日志与 .yaml 文件）",
                    "hide-details": "",
                    color: "primary",
                    inset: "",
                    class: "mt-2"
                  }, null, 8, ["modelValue"]),
                  config.value.direct_write ? (_openBlock(), _createBlock(_component_v_row, {
                    key: 0,
                    dense: "",
                    class: "mt-2"
                  }, {
                    default: _withCtx(() => [
                      _createVNode(_component_v_col, {
                        cols: "12",
                        md: "6"
                      }, {
                        default: _withCtx(() => [
                          _createVNode(_component_v_select, {
                            modelValue: config.value.lyric_mode,
                            "onUpdate:modelValue": _cache[11] || (_cache[11] = ($event) => config.value.lyric_mode = $event),
                            items: writeTargetItems,
                            label: "歌词写入方式（内嵌 / 外挂）",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      }),
                      _createVNode(_component_v_col, {
                        cols: "12",
                        md: "6"
                      }, {
                        default: _withCtx(() => [
                          _createVNode(_component_v_select, {
                            modelValue: config.value.cover_mode,
                            "onUpdate:modelValue": _cache[12] || (_cache[12] = ($event) => config.value.cover_mode = $event),
                            items: writeTargetItems,
                            label: "专辑封面写入方式（内嵌 / 外挂）",
                            density: "compact",
                            "hide-details": ""
                          }, null, 8, ["modelValue"])
                        ]),
                        _: 1
                      })
                    ]),
                    _: 1
                  })) : _createCommentVNode("", true),
                  _createVNode(_component_v_switch, {
                    modelValue: config.value.fill_lyrics,
                    "onUpdate:modelValue": _cache[13] || (_cache[13] = ($event) => config.value.fill_lyrics = $event),
                    label: "缺歌词时主动去识别源抓（网易云 / QQ / LrcAPI）",
                    "hide-details": "",
                    color: "primary",
                    inset: "",
                    class: "mt-1"
                  }, null, 8, ["modelValue"]),
                  _createVNode(_component_v_switch, {
                    modelValue: config.value.clean_lyrics_yaml,
                    "onUpdate:modelValue": _cache[14] || (_cache[14] = ($event) => config.value.clean_lyrics_yaml = $event),
                    label: "自动清理伴生 .lyricsfile.yaml 文件（仅保留音频与 .lrc）",
                    "hide-details": "",
                    color: "primary",
                    inset: "",
                    class: "mt-1"
                  }, null, 8, ["modelValue"]),
                  _cache[36] || (_cache[36] = _createElementVNode("div", { class: "text-caption text-grey mt-2" }, " 曲名 / 艺人 / 专辑 各 1 分，默认要 3 分全中才写；分数只是门槛，低于阈值只记失败、不碰文件。 过了门槛的候选不止一个时，比谁给得全（年份 / 音轨 / 碟号 / 封面）。 调低到 1-2 就可能把翻唱、纯音乐版当成原曲，标签写进文件无法回滚。 ", -1)),
                  _cache[37] || (_cache[37] = _createElementVNode("div", { class: "text-caption text-grey mt-1" }, " 五个源都是插件直连的公开检索接口，不必部署任何服务；只发清洗后的「曲名-艺人」， 库内路径与目录结构不出本机。 ", -1)),
                  _cache[38] || (_cache[38] = _createElementVNode("div", { class: "text-caption text-grey mt-1" }, " 比对用的本地身份优先读文件已有标签，缺哪项就按目录结构兜底；猜不出来宁可判未达阈值， 也不拿目录名凑假身份改写标签。 ", -1))
                ]),
                _createElementVNode("section", _hoisted_14, [
                  _createElementVNode("div", _hoisted_15, [
                    _cache[40] || (_cache[40] = _createElementVNode("div", { class: "mls-group-title mb-0" }, "音乐库范围（本地 / 115 网盘）", -1)),
                    _createVNode(_component_v_btn, {
                      size: "small",
                      color: "primary",
                      variant: "tonal",
                      "prepend-icon": "mdi-plus",
                      disabled: rootList.value.length >= 12,
                      onClick: addRootRow
                    }, {
                      default: _withCtx(() => [..._cache[39] || (_cache[39] = [
                        _createTextVNode(" 添加目录 ", -1)
                      ])]),
                      _: 1
                    }, 8, ["disabled"])
                  ]),
                  _cache[41] || (_cache[41] = _createElementVNode("div", { class: "text-caption text-grey mb-2" }, " 选择存储位置后，可手动输入或点击右侧文件夹图标下拉浏览选择本地或 115 网盘目录（最多 12 个）。 ", -1)),
                  _createElementVNode("div", _hoisted_16, [
                    (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(rootList.value, (item, idx) => {
                      return _openBlock(), _createElementBlock("div", {
                        key: idx,
                        class: "mls-root-item"
                      }, [
                        _createVNode(_component_v_select, {
                          modelValue: item.storage,
                          "onUpdate:modelValue": [($event) => item.storage = $event, syncRootsToConfig],
                          items: storageOptions.value,
                          "item-title": "title",
                          "item-value": "value",
                          label: "存储位置",
                          variant: "outlined",
                          density: "compact",
                          "hide-details": "",
                          class: "mls-storage-select"
                        }, null, 8, ["modelValue", "onUpdate:modelValue", "items"]),
                        _createVNode(_component_v_text_field, {
                          modelValue: item.path,
                          "onUpdate:modelValue": [($event) => item.path = $event, syncRootsToConfig],
                          label: `目录路径 ${idx + 1}`,
                          placeholder: item.storage === "local" ? "/media/music" : "/音乐",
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
                              onClick: ($event) => openDirPicker(idx)
                            }, null, 8, ["onClick"])
                          ]),
                          _: 2
                        }, 1032, ["modelValue", "onUpdate:modelValue", "label", "placeholder"]),
                        rootList.value.length > 1 ? (_openBlock(), _createBlock(_component_v_btn, {
                          key: 0,
                          icon: "mdi-delete-outline",
                          size: "small",
                          variant: "text",
                          color: "error",
                          onClick: ($event) => removeRootRow(idx)
                        }, null, 8, ["onClick"])) : _createCommentVNode("", true)
                      ]);
                    }), 128))
                  ]),
                  _createVNode(_component_v_textarea, {
                    modelValue: config.value.exclude_paths,
                    "onUpdate:modelValue": _cache[15] || (_cache[15] = ($event) => config.value.exclude_paths = $event),
                    rows: 1,
                    "auto-grow": "",
                    label: "排除路径（本地目录，一行一个）",
                    "hide-details": "",
                    class: "mt-3"
                  }, null, 8, ["modelValue"]),
                  _cache[42] || (_cache[42] = _createElementVNode("div", { class: "text-caption text-grey mt-2" }, " 只处理宿主音频白名单与本插件支持列表的交集；.trickplay 缓存目录整棵跳过， 指向库外的软链不碰 —— 写标签是按路径落到真实文件的。 ", -1)),
                  audioExtensions.value.length ? (_openBlock(), _createElementBlock("div", _hoisted_17, [
                    (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(audioExtensions.value, (ext) => {
                      return _openBlock(), _createBlock(_component_v_chip, {
                        key: ext,
                        size: "x-small",
                        variant: "tonal",
                        color: "grey"
                      }, {
                        default: _withCtx(() => [
                          _createTextVNode(_toDisplayString(ext), 1)
                        ]),
                        _: 2
                      }, 1024);
                    }), 128))
                  ])) : _createCommentVNode("", true)
                ])
              ]),
              _createVNode(_component_v_divider),
              _createElementVNode("div", _hoisted_18, [
                !__props.standalone ? (_openBlock(), _createBlock(_component_v_btn, {
                  key: 0,
                  variant: "text",
                  class: "text-none",
                  "prepend-icon": "mdi-database-eye-outline",
                  onClick: _cache[16] || (_cache[16] = ($event) => emit("switch"))
                }, {
                  default: _withCtx(() => [..._cache[43] || (_cache[43] = [
                    _createTextVNode(" 查看数据页 ", -1)
                  ])]),
                  _: 1
                })) : (_openBlock(), _createBlock(_component_v_btn, {
                  key: 1,
                  variant: "text",
                  class: "text-none",
                  "prepend-icon": "mdi-close",
                  onClick: _cache[17] || (_cache[17] = ($event) => emit("close"))
                }, {
                  default: _withCtx(() => [..._cache[44] || (_cache[44] = [
                    _createTextVNode(" 关闭 ", -1)
                  ])]),
                  _: 1
                })),
                _createVNode(_component_v_spacer),
                _createVNode(_component_v_btn, {
                  color: "primary",
                  variant: "flat",
                  "prepend-icon": "mdi-content-save",
                  class: "text-none",
                  loading: saving.value,
                  onClick: saveConfig
                }, {
                  default: _withCtx(() => [..._cache[45] || (_cache[45] = [
                    _createTextVNode(" 保存配置 ", -1)
                  ])]),
                  _: 1
                }, 8, ["loading"])
              ]),
              _createVNode(_component_v_snackbar, {
                modelValue: snackbar.value.show,
                "onUpdate:modelValue": _cache[18] || (_cache[18] = ($event) => snackbar.value.show = $event),
                color: snackbar.value.color,
                timeout: "3500",
                location: "bottom"
              }, {
                default: _withCtx(() => [
                  _createTextVNode(_toDisplayString(snackbar.value.text), 1)
                ]),
                _: 1
              }, 8, ["modelValue", "color"]),
              _createVNode(_component_v_dialog, {
                modelValue: pickerOpen.value,
                "onUpdate:modelValue": _cache[23] || (_cache[23] = ($event) => pickerOpen.value = $event),
                "max-width": "640"
              }, {
                default: _withCtx(() => [
                  _createVNode(_component_v_card, { class: "mls-picker-card" }, {
                    default: _withCtx(() => [
                      _createElementVNode("div", _hoisted_19, [
                        _cache[46] || (_cache[46] = _createElementVNode("div", { class: "ms-brand-badge mr-2" }, "DIR", -1)),
                        _createElementVNode("div", _hoisted_20, [
                          _createElementVNode("div", _hoisted_21, "浏览选择目录（" + _toDisplayString(pickerStorage.value) + "）", 1),
                          _createElementVNode("div", _hoisted_22, _toDisplayString(pickerPath.value), 1)
                        ]),
                        _createVNode(_component_v_spacer),
                        _createVNode(_component_v_btn, {
                          icon: "mdi-close",
                          size: "small",
                          variant: "text",
                          onClick: _cache[19] || (_cache[19] = ($event) => pickerOpen.value = false)
                        })
                      ]),
                      _createElementVNode("div", _hoisted_23, [
                        _createElementVNode("div", _hoisted_24, [
                          _createVNode(_component_v_btn, {
                            size: "small",
                            variant: "tonal",
                            "prepend-icon": "mdi-arrow-up",
                            disabled: !pickerParent.value || pickerLoading.value,
                            onClick: _cache[20] || (_cache[20] = ($event) => pickerParent.value && loadPickerDirs(pickerParent.value))
                          }, {
                            default: _withCtx(() => [..._cache[47] || (_cache[47] = [
                              _createTextVNode(" 上一级 ", -1)
                            ])]),
                            _: 1
                          }, 8, ["disabled"]),
                          _createVNode(_component_v_btn, {
                            size: "small",
                            variant: "text",
                            "prepend-icon": "mdi-refresh",
                            loading: pickerLoading.value,
                            onClick: _cache[21] || (_cache[21] = ($event) => loadPickerDirs(pickerPath.value))
                          }, {
                            default: _withCtx(() => [..._cache[48] || (_cache[48] = [
                              _createTextVNode(" 刷新 ", -1)
                            ])]),
                            _: 1
                          }, 8, ["loading"])
                        ]),
                        pickerError.value ? (_openBlock(), _createBlock(_component_v_alert, {
                          key: 0,
                          type: "warning",
                          variant: "tonal",
                          density: "compact",
                          class: "mb-2"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(pickerError.value), 1)
                          ]),
                          _: 1
                        })) : _createCommentVNode("", true),
                        pickerLoading.value ? (_openBlock(), _createElementBlock("div", _hoisted_25, [
                          _createVNode(_component_v_progress_circular, {
                            indeterminate: "",
                            color: "primary",
                            size: "26"
                          })
                        ])) : !pickerDirs.value.length ? (_openBlock(), _createElementBlock("div", _hoisted_26, " 当前目录下没有子文件夹，可直接点击下方「选择当前目录」。 ")) : (_openBlock(), _createElementBlock("div", _hoisted_27, [
                          (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(pickerDirs.value, (d) => {
                            return _openBlock(), _createElementBlock("div", {
                              key: d.path,
                              class: "mls-picker-row",
                              onClick: ($event) => loadPickerDirs(d.path)
                            }, [
                              _createElementVNode("div", _hoisted_29, [
                                _createVNode(_component_v_icon, {
                                  icon: "mdi-folder",
                                  color: "warning",
                                  size: "18"
                                }),
                                _createElementVNode("span", _hoisted_30, _toDisplayString(d.name), 1)
                              ]),
                              _createVNode(_component_v_icon, {
                                icon: "mdi-chevron-right",
                                size: "18",
                                class: "text-grey"
                              })
                            ], 8, _hoisted_28);
                          }), 128))
                        ]))
                      ]),
                      _createVNode(_component_v_divider),
                      _createElementVNode("div", _hoisted_31, [
                        _createVNode(_component_v_spacer),
                        _createVNode(_component_v_btn, {
                          variant: "text",
                          onClick: _cache[22] || (_cache[22] = ($event) => pickerOpen.value = false)
                        }, {
                          default: _withCtx(() => [..._cache[49] || (_cache[49] = [
                            _createTextVNode("取消", -1)
                          ])]),
                          _: 1
                        }),
                        _createVNode(_component_v_btn, {
                          color: "primary",
                          variant: "elevated",
                          "prepend-icon": "mdi-check",
                          onClick: confirmPickerDir
                        }, {
                          default: _withCtx(() => [..._cache[50] || (_cache[50] = [
                            _createTextVNode(" 选择当前目录 ", -1)
                          ])]),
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
          }, 8, ["class"])
        ]),
        _: 1
      });
    };
  }
});

const Config = /* @__PURE__ */ _export_sfc(_sfc_main, [["__scopeId", "data-v-2efe49d5"]]);

export { Config as default };
