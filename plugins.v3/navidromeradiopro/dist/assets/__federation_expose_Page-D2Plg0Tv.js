import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementBlock:_createElementBlock,renderList:_renderList,Fragment:_Fragment} = await importShared('vue');


const _hoisted_1 = {
  class: "ndrp-shell",
  "data-theme": "dark"
};
const _hoisted_2 = { class: "ndrp-header-bar" };
const _hoisted_3 = { class: "ndrp-header-brand" };
const _hoisted_4 = { class: "ndrp-header-title" };
const _hoisted_5 = { class: "d-flex align-center ga-1" };
const _hoisted_6 = { class: "ndrp-main-pane" };
const _hoisted_7 = { class: "ndrp-card mb-3" };
const _hoisted_8 = { class: "ndrp-stats-row mb-3" };
const _hoisted_9 = { class: "ndrp-stat-item" };
const _hoisted_10 = { class: "ndrp-stat-value" };
const _hoisted_11 = { class: "ndrp-stat-item is-success" };
const _hoisted_12 = { class: "ndrp-stat-value" };
const _hoisted_13 = { class: "ndrp-stat-item is-info" };
const _hoisted_14 = { class: "ndrp-stat-value" };
const _hoisted_15 = { class: "ndrp-stat-item is-warning" };
const _hoisted_16 = { class: "ndrp-stat-value" };
const _hoisted_17 = { class: "d-flex align-center justify-space-between flex-wrap ga-2" };
const _hoisted_18 = { class: "ndrp-meta-text" };
const _hoisted_19 = { class: "d-flex align-center flex-wrap ga-2" };
const _hoisted_20 = { class: "ndrp-card" };
const _hoisted_21 = { class: "d-flex align-center justify-space-between mb-3" };
const _hoisted_22 = {
  key: 0,
  class: "text-center py-6 ndrp-meta-text"
};
const _hoisted_23 = {
  key: 1,
  class: "ndrp-radio-list"
};
const _hoisted_24 = { class: "ndrp-radio-name" };
const _hoisted_25 = { class: "ndrp-radio-url" };

const {onMounted,reactive,ref} = await importShared('vue');



const _sfc_main = {
  __name: 'Page',
  props: {
  api: { type: Object, required: true },
},
  emits: ['close', 'switch'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const loading = ref(false);
const syncing = ref(false);
const toast = reactive({ type: 'success', msg: '' });
const config = reactive({
  enabled: false,
  navidrome_server: '',
});
const lastSync = reactive({
  total: 0,
  added: 0,
  updated: 0,
  deleted: 0,
  synced_at: '',
});
const radios = ref([]);

function applySyncSummary(summary) {
  if (!summary || typeof summary !== 'object') return
  lastSync.total = summary.total ?? 0;
  lastSync.added = summary.added ?? 0;
  lastSync.updated = summary.updated ?? 0;
  lastSync.deleted = summary.deleted ?? 0;
  lastSync.synced_at = summary.synced_at || '';
  radios.value = Array.isArray(summary.radios) ? summary.radios : [];
}

async function loadStatus() {
  loading.value = true;
  try {
    const res = await props.api.get('plugin/NavidromeRadioPro/status');
    if (res?.success && res.data) {
      Object.assign(config, res.data.config || {});
      applySyncSummary(res.data.last_sync || {});
    }
  } catch (err) {
    toast.type = 'error';
    toast.msg = `加载失败: ${err?.message || err}`;
  } finally {
    loading.value = false;
  }
}

async function syncNow() {
  syncing.value = true;
  toast.msg = '';
  try {
    const res = await props.api.post('plugin/NavidromeRadioPro/sync_now');
    toast.type = res?.success ? 'success' : 'error';
    toast.msg = res?.message || (res?.success ? '同步成功' : '同步失败');
    if (res?.data) applySyncSummary(res.data);
  } catch (err) {
    toast.type = 'error';
    toast.msg = `请求失败: ${err?.message || err}`;
  } finally {
    syncing.value = false;
  }
}

onMounted(loadStatus);

return (_ctx, _cache) => {
  const _component_v_chip = _resolveComponent("v-chip");
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createVNode(_component_v_theme_provider, {
      theme: "dark",
      class: "ndrp-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_2, [
          _createElementVNode("div", _hoisted_3, [
            _cache[5] || (_cache[5] = _createElementVNode("div", { class: "ndrp-brand-badge" }, "FM", -1)),
            _createElementVNode("div", null, [
              _cache[4] || (_cache[4] = _createElementVNode("div", { class: "ndrp-eyebrow" }, "NAVIDROME RADIO PRO · DASHBOARD", -1)),
              _createElementVNode("div", _hoisted_4, [
                _cache[3] || (_cache[3] = _createTextVNode(" Navidrome电台源Pro - 同步状态 ", -1)),
                _createVNode(_component_v_chip, {
                  size: "x-small",
                  color: config.enabled ? 'success' : 'warning',
                  variant: "tonal",
                  class: "ms-2"
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(config.enabled ? '已启用' : '未启用'), 1)
                  ]),
                  _: 1
                }, 8, ["color"])
              ])
            ])
          ]),
          _createElementVNode("div", _hoisted_5, [
            _createVNode(_component_v_btn, {
              icon: "mdi-refresh",
              size: "small",
              variant: "text",
              loading: loading.value,
              "aria-label": "刷新",
              onClick: loadStatus
            }, null, 8, ["loading"]),
            _createVNode(_component_v_btn, {
              icon: "mdi-close",
              size: "small",
              variant: "text",
              "aria-label": "关闭",
              onClick: _cache[0] || (_cache[0] = $event => (emit('close')))
            })
          ])
        ]),
        _createElementVNode("div", _hoisted_6, [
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
          _createElementVNode("div", _hoisted_7, [
            _createElementVNode("div", _hoisted_8, [
              _createElementVNode("div", _hoisted_9, [
                _cache[6] || (_cache[6] = _createElementVNode("span", { class: "ndrp-stat-label" }, "电台总数", -1)),
                _createElementVNode("strong", _hoisted_10, _toDisplayString(lastSync.total ?? 0), 1)
              ]),
              _createElementVNode("div", _hoisted_11, [
                _cache[7] || (_cache[7] = _createElementVNode("span", { class: "ndrp-stat-label" }, "最近新增", -1)),
                _createElementVNode("strong", _hoisted_12, _toDisplayString(lastSync.added ?? 0), 1)
              ]),
              _createElementVNode("div", _hoisted_13, [
                _cache[8] || (_cache[8] = _createElementVNode("span", { class: "ndrp-stat-label" }, "最近更新", -1)),
                _createElementVNode("strong", _hoisted_14, _toDisplayString(lastSync.updated ?? 0), 1)
              ]),
              _createElementVNode("div", _hoisted_15, [
                _cache[9] || (_cache[9] = _createElementVNode("span", { class: "ndrp-stat-label" }, "最近清理", -1)),
                _createElementVNode("strong", _hoisted_16, _toDisplayString(lastSync.deleted ?? 0), 1)
              ])
            ]),
            _createElementVNode("div", _hoisted_17, [
              _createElementVNode("div", _hoisted_18, " 服务器：" + _toDisplayString(config.navidrome_server || '未选择') + " · 最近同步：" + _toDisplayString(lastSync.synced_at || '尚未同步'), 1),
              _createElementVNode("div", _hoisted_19, [
                _createVNode(_component_v_btn, {
                  size: "small",
                  color: "primary",
                  variant: "elevated",
                  "prepend-icon": "mdi-sync",
                  loading: syncing.value,
                  onClick: syncNow
                }, {
                  default: _withCtx(() => [...(_cache[10] || (_cache[10] = [
                    _createTextVNode(" 立即同步电台 ", -1)
                  ]))]),
                  _: 1
                }, 8, ["loading"]),
                _createVNode(_component_v_btn, {
                  size: "small",
                  variant: "outlined",
                  "prepend-icon": "mdi-cog-outline",
                  onClick: _cache[2] || (_cache[2] = $event => (emit('switch')))
                }, {
                  default: _withCtx(() => [...(_cache[11] || (_cache[11] = [
                    _createTextVNode(" 插件设置 ", -1)
                  ]))]),
                  _: 1
                })
              ])
            ])
          ]),
          _createElementVNode("div", _hoisted_20, [
            _createElementVNode("div", _hoisted_21, [
              _cache[12] || (_cache[12] = _createElementVNode("div", { class: "ndrp-section-title" }, "最近同步的电台列表", -1)),
              _createVNode(_component_v_chip, {
                size: "x-small",
                color: "info",
                variant: "tonal"
              }, {
                default: _withCtx(() => [
                  _createTextVNode(_toDisplayString(radios.value.length) + " 个 ", 1)
                ]),
                _: 1
              })
            ]),
            (radios.value.length === 0)
              ? (_openBlock(), _createElementBlock("div", _hoisted_22, " 暂无同步记录，配置好 Navidrome 服务器和电台源后点击上方「立即同步电台」。 "))
              : (_openBlock(), _createElementBlock("div", _hoisted_23, [
                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(radios.value, (item, idx) => {
                    return (_openBlock(), _createElementBlock("div", {
                      key: idx,
                      class: "ndrp-radio-row"
                    }, [
                      _createElementVNode("div", _hoisted_24, _toDisplayString(item.name), 1),
                      _createElementVNode("div", _hoisted_25, _toDisplayString(item.stream_url), 1)
                    ]))
                  }), 128))
                ]))
          ])
        ])
      ]),
      _: 1
    })
  ]))
}
}

};
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-5ec01104"]]);

export { Page as default };
