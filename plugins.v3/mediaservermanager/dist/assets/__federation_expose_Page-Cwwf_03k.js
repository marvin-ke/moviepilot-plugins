import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,createElementBlock:_createElementBlock,renderList:_renderList,Fragment:_Fragment} = await importShared('vue');


const _hoisted_1 = { class: "meta-page" };
const _hoisted_2 = { class: "panel" };
const _hoisted_3 = { class: "panel-header" };
const _hoisted_4 = { class: "panel-title" };
const _hoisted_5 = { class: "panel-actions" };
const _hoisted_6 = { class: "panel-subtitle" };
const _hoisted_7 = { class: "stats-grid mt-4" };
const _hoisted_8 = { class: "stat-card" };
const _hoisted_9 = { class: "stat-card" };
const _hoisted_10 = { class: "stat-card" };
const _hoisted_11 = { class: "stat-card" };
const _hoisted_12 = { class: "panel mt-4" };
const _hoisted_13 = { class: "section-head" };
const _hoisted_14 = {
  key: 0,
  class: "empty-state"
};
const _hoisted_15 = {
  key: 1,
  class: "history-list"
};
const _hoisted_16 = { class: "history-card__top" };
const _hoisted_17 = { class: "history-card__meta" };
const _hoisted_18 = { class: "history-time" };
const _hoisted_19 = { class: "history-tag" };
const _hoisted_20 = { class: "history-card__summary" };
const _hoisted_21 = {
  key: 0,
  class: "history-items"
};

const {onMounted,ref} = await importShared('vue');



const _sfc_main = {
  __name: 'Page',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'MediaServerManager' },
},
  emits: ['action', 'switch', 'close'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const loading = ref(false);
const running = ref(false);
const actionBusy = ref('');
const actionMsg = ref('');
const actionType = ref('info');
const stats = ref({});
const history = ref([]);
const cooldownCount = ref(0);
const cursorCount = ref(0);

function statusColor(status) {
  if (status === 'success') return 'success'
  if (status === 'partial') return 'warning'
  if (status === 'failed') return 'error'
  return 'default'
}

function statusLabel(status) {
  if (status === 'success') return '成功'
  if (status === 'partial') return '部分失败'
  if (status === 'failed') return '失败'
  return '跳过'
}

async function fetchStatus() {
  if (!props.api?.get) return
  loading.value = true;
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`);
    if (res && res.success) {
      running.value = Boolean(res.running);
      stats.value = res.stats || {};
      history.value = Array.isArray(res.history) ? res.history : [];
      cooldownCount.value = Number(res.cooldown_count || 0);
      cursorCount.value = Number(res.cursor_count || 0);
    }
  } catch (err) {
    actionType.value = 'error';
    actionMsg.value = `读取数据失败：${err?.message || err}`;
  } finally {
    loading.value = false;
  }
}

async function runAction(path, label) {
  if (!props.api?.post) return
  actionBusy.value = path;
  actionMsg.value = '';
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/${path}`);
    if (res && res.success) {
      actionType.value = 'success';
      actionMsg.value = res.message || `${label}成功`;
      await fetchStatus();
    } else {
      actionType.value = 'warning';
      actionMsg.value = res?.message || `${label}失败`;
    }
  } catch (err) {
    actionType.value = 'error';
    actionMsg.value = `${label}异常：${err?.message || err}`;
  } finally {
    actionBusy.value = '';
  }
}

onMounted(fetchStatus);

return (_ctx, _cache) => {
  const _component_VChip = _resolveComponent("VChip");
  const _component_VBtn = _resolveComponent("VBtn");
  const _component_VAlert = _resolveComponent("VAlert");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    _createElementVNode("section", _hoisted_2, [
      _createElementVNode("div", _hoisted_3, [
        _createElementVNode("div", _hoisted_4, [
          _cache[5] || (_cache[5] = _createElementVNode("h2", null, "元数据刷新 · 数据面板", -1)),
          _createVNode(_component_VChip, {
            size: "x-small",
            color: running.value ? 'info' : 'success',
            variant: "tonal"
          }, {
            default: _withCtx(() => [
              _createTextVNode(_toDisplayString(running.value ? '运行中' : '空闲'), 1)
            ]),
            _: 1
          }, 8, ["color"])
        ]),
        _createElementVNode("div", _hoisted_5, [
          _createVNode(_component_VBtn, {
            size: "small",
            variant: "outlined",
            "prepend-icon": "mdi-refresh",
            loading: loading.value,
            onClick: fetchStatus
          }, {
            default: _withCtx(() => [...(_cache[6] || (_cache[6] = [
              _createTextVNode(" 刷新 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]),
          _createVNode(_component_VBtn, {
            size: "small",
            color: "primary",
            variant: "tonal",
            "prepend-icon": "mdi-play-circle-outline",
            loading: actionBusy.value === 'run_now',
            onClick: _cache[0] || (_cache[0] = $event => (runAction('run_now', '立即执行')))
          }, {
            default: _withCtx(() => [...(_cache[7] || (_cache[7] = [
              _createTextVNode(" 立即执行 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]),
          _createVNode(_component_VBtn, {
            size: "small",
            variant: "outlined",
            "prepend-icon": "mdi-broom",
            loading: actionBusy.value === 'clear_cooldown',
            onClick: _cache[1] || (_cache[1] = $event => (runAction('clear_cooldown', '清空冷却/游标')))
          }, {
            default: _withCtx(() => [...(_cache[8] || (_cache[8] = [
              _createTextVNode(" 清空冷却/游标 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]),
          _createVNode(_component_VBtn, {
            size: "small",
            variant: "text",
            "prepend-icon": "mdi-delete-outline",
            loading: actionBusy.value === 'clear_history',
            onClick: _cache[2] || (_cache[2] = $event => (runAction('clear_history', '清空历史')))
          }, {
            default: _withCtx(() => [...(_cache[9] || (_cache[9] = [
              _createTextVNode(" 清空历史 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]),
          _createVNode(_component_VBtn, {
            size: "small",
            color: "primary",
            variant: "flat",
            "prepend-icon": "mdi-cog-outline",
            onClick: _cache[3] || (_cache[3] = $event => (emit('switch')))
          }, {
            default: _withCtx(() => [...(_cache[10] || (_cache[10] = [
              _createTextVNode(" 设置 ", -1)
            ]))]),
            _: 1
          })
        ])
      ]),
      _createElementVNode("p", _hoisted_6, " 最近运行时间：" + _toDisplayString(stats.value.last_run_at || '暂无记录') + " · 最多保留最近 30 次执行记录与每次更新明细 ", 1),
      (actionMsg.value)
        ? (_openBlock(), _createBlock(_component_VAlert, {
            key: 0,
            class: "mt-3",
            type: actionType.value,
            variant: "tonal",
            density: "compact",
            closable: "",
            "onClick:close": _cache[4] || (_cache[4] = $event => (actionMsg.value = ''))
          }, {
            default: _withCtx(() => [
              _createTextVNode(_toDisplayString(actionMsg.value), 1)
            ]),
            _: 1
          }, 8, ["type"]))
        : _createCommentVNode("", true),
      _createElementVNode("div", _hoisted_7, [
        _createElementVNode("div", _hoisted_8, [
          _cache[11] || (_cache[11] = _createElementVNode("span", null, "累计运行", -1)),
          _createElementVNode("strong", null, _toDisplayString(stats.value.total_runs || 0), 1)
        ]),
        _createElementVNode("div", _hoisted_9, [
          _cache[12] || (_cache[12] = _createElementVNode("span", null, "累计刷新", -1)),
          _createElementVNode("strong", null, _toDisplayString(stats.value.total_refreshed || 0), 1)
        ]),
        _createElementVNode("div", _hoisted_10, [
          _cache[13] || (_cache[13] = _createElementVNode("span", null, "跳过完整 / 冷却", -1)),
          _createElementVNode("strong", null, _toDisplayString(stats.value.total_skipped || 0), 1)
        ]),
        _createElementVNode("div", _hoisted_11, [
          _cache[14] || (_cache[14] = _createElementVNode("span", null, "冷却缓存 / 游标", -1)),
          _createElementVNode("strong", null, _toDisplayString(cooldownCount.value) + " / " + _toDisplayString(cursorCount.value), 1)
        ])
      ])
    ]),
    _createElementVNode("section", _hoisted_12, [
      _createElementVNode("div", _hoisted_13, [
        _createElementVNode("h3", null, "历史更新记录（" + _toDisplayString(history.value.length) + " 条）", 1)
      ]),
      (!history.value.length)
        ? (_openBlock(), _createElementBlock("div", _hoisted_14, " 暂无刷新历史记录，可点击上方「立即执行」或等待定时 / 入库事件触发。 "))
        : (_openBlock(), _createElementBlock("div", _hoisted_15, [
            (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(history.value, (item, idx) => {
              return (_openBlock(), _createElementBlock("div", {
                key: `${item.time}-${idx}`,
                class: "history-card"
              }, [
                _createElementVNode("div", _hoisted_16, [
                  _createElementVNode("div", _hoisted_17, [
                    _createVNode(_component_VChip, {
                      size: "x-small",
                      color: statusColor(item.status),
                      variant: "tonal"
                    }, {
                      default: _withCtx(() => [
                        _createTextVNode(_toDisplayString(statusLabel(item.status)), 1)
                      ]),
                      _: 2
                    }, 1032, ["color"]),
                    _createElementVNode("span", _hoisted_18, _toDisplayString(item.time), 1),
                    _createElementVNode("span", _hoisted_19, _toDisplayString(item.trigger) + " · " + _toDisplayString(item.mode), 1)
                  ]),
                  _createElementVNode("div", _hoisted_20, _toDisplayString(item.summary) + "（" + _toDisplayString(item.duration_s ?? '-') + "s） ", 1)
                ]),
                (Array.isArray(item.items) && item.items.length)
                  ? (_openBlock(), _createElementBlock("div", _hoisted_21, [
                      (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(item.items, (label, li) => {
                        return (_openBlock(), _createBlock(_component_VChip, {
                          key: `${idx}-${li}`,
                          size: "x-small",
                          variant: "outlined",
                          class: "item-chip"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(label), 1)
                          ]),
                          _: 2
                        }, 1024))
                      }), 128))
                    ]))
                  : _createCommentVNode("", true)
              ]))
            }), 128))
          ]))
    ])
  ]))
}
}

};
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-7cf24ed2"]]);

export { Page as default };
