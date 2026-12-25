import { importShared } from './__federation_fn_import-JrT3xvdd.js';

const {createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,renderList:_renderList,Fragment:_Fragment,createElementBlock:_createElementBlock,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = { class: "d-flex flex-wrap justify-space-between align-center ga-2 mb-3" };
const _hoisted_2 = { class: "d-flex flex-wrap ga-2" };
const _hoisted_3 = { class: "text-h6" };
const _hoisted_4 = { class: "text-h6" };
const _hoisted_5 = { class: "text-h6" };
const _hoisted_6 = { class: "text-h6" };
const _hoisted_7 = { class: "text-no-wrap" };
const _hoisted_8 = ["title"];
const _hoisted_9 = { class: "text-no-wrap" };
const _hoisted_10 = { class: "text-no-wrap" };
const _hoisted_11 = { key: 0 };
const _hoisted_12 = { class: "text-no-wrap" };
const _hoisted_13 = { class: "text-no-wrap" };
const _hoisted_14 = { key: 0 };

const {computed,onMounted,ref} = await importShared('vue');



const _sfc_main = {
  __name: 'Page',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'DockerManagerPro' },
},
  emits: ['action', 'switch', 'close'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const loading = ref(false);
const busyAction = ref('');
const toastMsg = ref('');
const data = ref({
  docker_ok: false,
  docker_errors: [],
  containers: [],
  image_stats: { total_count: 0, total_size: '0 B', dangling_count: 0, dangling_size: '0 B' },
  updates: {},
  history: [],
});

const updatableCount = computed(() =>
  Object.values(data.value.updates || {}).filter(v => v && v.has_update).length
);

async function fetchStatus() {
  if (!props.api?.get) return
  loading.value = true;
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/status`);
    data.value = res?.data ?? res ?? data.value;
  } catch (err) {
    toastMsg.value = `加载失败: ${err?.message || err}`;
  } finally {
    loading.value = false;
  }
}

async function runCheckNow() {
  if (!props.api?.post || busyAction.value) return
  busyAction.value = 'check';
  toastMsg.value = '正在检测容器更新...';
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/check_updates`);
    toastMsg.value = res?.message || res?.summary || '检测完成';
    await fetchStatus();
  } catch (err) {
    toastMsg.value = `检测失败: ${err?.message || err}`;
  } finally {
    busyAction.value = '';
  }
}

async function runPruneNow() {
  if (!props.api?.post || busyAction.value) return
  busyAction.value = 'prune';
  toastMsg.value = '正在清理旧镜像...';
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/prune_images`);
    toastMsg.value = res?.message || '清理完成';
    await fetchStatus();
  } catch (err) {
    toastMsg.value = `清理失败: ${err?.message || err}`;
  } finally {
    busyAction.value = '';
  }
}

async function updateOne(c) {
  if (!props.api?.post || busyAction.value) return
  busyAction.value = `up:${c.name}`;
  toastMsg.value = `正在升级 ${c.display_name || c.name}...`;
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/update_container`, {
      name: c.name,
      host: c.host || '',
    });
    toastMsg.value = res?.message || (res?.ok ? '升级成功' : '升级失败');
    await fetchStatus();
  } catch (err) {
    toastMsg.value = `升级失败: ${err?.message || err}`;
  } finally {
    busyAction.value = '';
  }
}

function badgeInfo(c) {
  const upd = (data.value.updates || {})[c.update_key || c.name] || (data.value.updates || {})[c.name];
  if (c.protected) return { text: '受保护', color: 'warning', canUpdate: false }
  if (upd?.has_update) return { text: '可更新', color: 'error', canUpdate: true }
  return { text: '正常', color: 'success', canUpdate: false }
}

onMounted(() => fetchStatus());

return (_ctx, _cache) => {
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_card = _resolveComponent("v-card");
  const _component_v_col = _resolveComponent("v-col");
  const _component_v_row = _resolveComponent("v-row");
  const _component_v_card_title = _resolveComponent("v-card-title");
  const _component_v_chip = _resolveComponent("v-chip");
  const _component_v_table = _resolveComponent("v-table");

  return (_openBlock(), _createBlock(_component_v_card, {
    variant: "flat",
    class: "pa-4"
  }, {
    default: _withCtx(() => [
      _createElementVNode("div", _hoisted_1, [
        _createElementVNode("div", _hoisted_2, [
          _createVNode(_component_v_btn, {
            color: "primary",
            variant: "elevated",
            size: "small",
            "prepend-icon": "mdi-update",
            loading: busyAction.value === 'check',
            onClick: runCheckNow
          }, {
            default: _withCtx(() => [...(_cache[2] || (_cache[2] = [
              _createTextVNode(" 立即检测/升级 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]),
          _createVNode(_component_v_btn, {
            color: "warning",
            variant: "tonal",
            size: "small",
            "prepend-icon": "mdi-broom",
            loading: busyAction.value === 'prune',
            onClick: runPruneNow
          }, {
            default: _withCtx(() => [...(_cache[3] || (_cache[3] = [
              _createTextVNode(" 清理旧镜像 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]),
          _createVNode(_component_v_btn, {
            variant: "tonal",
            size: "small",
            "prepend-icon": "mdi-refresh",
            loading: loading.value,
            onClick: fetchStatus
          }, {
            default: _withCtx(() => [...(_cache[4] || (_cache[4] = [
              _createTextVNode(" 刷新 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"])
        ]),
        _createVNode(_component_v_btn, {
          color: "info",
          variant: "tonal",
          size: "small",
          "prepend-icon": "mdi-cog",
          onClick: _cache[0] || (_cache[0] = $event => (emit('switch')))
        }, {
          default: _withCtx(() => [...(_cache[5] || (_cache[5] = [
            _createTextVNode(" 配置 ", -1)
          ]))]),
          _: 1
        })
      ]),
      (toastMsg.value)
        ? (_openBlock(), _createBlock(_component_v_alert, {
            key: 0,
            type: "info",
            variant: "tonal",
            density: "compact",
            closable: "",
            class: "mb-3",
            "onClick:close": _cache[1] || (_cache[1] = $event => (toastMsg.value = ''))
          }, {
            default: _withCtx(() => [
              _createTextVNode(_toDisplayString(toastMsg.value), 1)
            ]),
            _: 1
          }))
        : _createCommentVNode("", true),
      (!data.value.docker_ok && data.value.docker_errors?.length)
        ? (_openBlock(), _createBlock(_component_v_alert, {
            key: 1,
            type: "error",
            variant: "tonal",
            density: "compact",
            class: "mb-3"
          }, {
            default: _withCtx(() => [
              (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.docker_errors, (err) => {
                return (_openBlock(), _createElementBlock("div", { key: err }, _toDisplayString(err), 1))
              }), 128))
            ]),
            _: 1
          }))
        : _createCommentVNode("", true),
      _createVNode(_component_v_row, {
        dense: "",
        class: "mb-3"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_col, {
            cols: "6",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_card, {
                variant: "outlined",
                class: "pa-3"
              }, {
                default: _withCtx(() => [
                  _cache[6] || (_cache[6] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, "容器总数", -1)),
                  _createElementVNode("div", _hoisted_3, _toDisplayString(data.value.containers?.length || 0), 1)
                ]),
                _: 1
              })
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "6",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_card, {
                variant: "outlined",
                class: "pa-3"
              }, {
                default: _withCtx(() => [
                  _cache[7] || (_cache[7] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, "镜像总数 / 占用", -1)),
                  _createElementVNode("div", _hoisted_4, _toDisplayString(data.value.image_stats?.total_count || 0) + " / " + _toDisplayString(data.value.image_stats?.total_size || '0 B'), 1)
                ]),
                _: 1
              })
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "6",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_card, {
                variant: "outlined",
                class: "pa-3"
              }, {
                default: _withCtx(() => [
                  _cache[8] || (_cache[8] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, "悬空旧镜像", -1)),
                  _createElementVNode("div", _hoisted_5, _toDisplayString(data.value.image_stats?.dangling_count || 0) + " / " + _toDisplayString(data.value.image_stats?.dangling_size || '0 B'), 1)
                ]),
                _: 1
              })
            ]),
            _: 1
          }),
          _createVNode(_component_v_col, {
            cols: "6",
            md: "3"
          }, {
            default: _withCtx(() => [
              _createVNode(_component_v_card, {
                variant: "outlined",
                class: "pa-3"
              }, {
                default: _withCtx(() => [
                  _cache[9] || (_cache[9] = _createElementVNode("div", { class: "text-caption text-medium-emphasis" }, "发现更新", -1)),
                  _createElementVNode("div", _hoisted_6, _toDisplayString(updatableCount.value), 1)
                ]),
                _: 1
              })
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_card, {
        variant: "outlined",
        class: "mb-3"
      }, {
        default: _withCtx(() => [
          _createVNode(_component_v_card_title, { class: "text-subtitle-2 py-2 px-3" }, {
            default: _withCtx(() => [...(_cache[10] || (_cache[10] = [
              _createTextVNode("容器列表", -1)
            ]))]),
            _: 1
          }),
          _createVNode(_component_v_table, {
            density: "compact",
            height: "320",
            "fixed-header": ""
          }, {
            default: _withCtx(() => [
              _cache[12] || (_cache[12] = _createElementVNode("thead", null, [
                _createElementVNode("tr", null, [
                  _createElementVNode("th", null, "名称"),
                  _createElementVNode("th", null, "镜像"),
                  _createElementVNode("th", null, "状态"),
                  _createElementVNode("th", null, "更新")
                ])
              ], -1)),
              _createElementVNode("tbody", null, [
                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.containers, (c) => {
                  return (_openBlock(), _createElementBlock("tr", {
                    key: `${c.host}-${c.name}`
                  }, [
                    _createElementVNode("td", _hoisted_7, _toDisplayString(c.display_name || c.name), 1),
                    _createElementVNode("td", {
                      style: {"max-width":"280px","overflow":"hidden","text-overflow":"ellipsis","white-space":"nowrap"},
                      title: c.image
                    }, _toDisplayString(c.image), 9, _hoisted_8),
                    _createElementVNode("td", _hoisted_9, _toDisplayString(c.status), 1),
                    _createElementVNode("td", _hoisted_10, [
                      _createVNode(_component_v_chip, {
                        size: "x-small",
                        color: badgeInfo(c).color,
                        variant: "tonal",
                        class: _normalizeClass({ 'cursor-pointer': badgeInfo(c).canUpdate }),
                        onClick: $event => (badgeInfo(c).canUpdate ? updateOne(c) : null)
                      }, {
                        default: _withCtx(() => [
                          _createTextVNode(_toDisplayString(busyAction.value === `up:${c.name}` ? '升级中...' : badgeInfo(c).text), 1)
                        ]),
                        _: 2
                      }, 1032, ["color", "class", "onClick"])
                    ])
                  ]))
                }), 128)),
                (!data.value.containers?.length)
                  ? (_openBlock(), _createElementBlock("tr", _hoisted_11, [...(_cache[11] || (_cache[11] = [
                      _createElementVNode("td", {
                        colspan: "4",
                        class: "text-center text-medium-emphasis py-4"
                      }, "暂无容器数据", -1)
                    ]))]))
                  : _createCommentVNode("", true)
              ])
            ]),
            _: 1
          })
        ]),
        _: 1
      }),
      _createVNode(_component_v_card, { variant: "outlined" }, {
        default: _withCtx(() => [
          _createVNode(_component_v_card_title, { class: "text-subtitle-2 py-2 px-3" }, {
            default: _withCtx(() => [...(_cache[13] || (_cache[13] = [
              _createTextVNode("最近运行记录", -1)
            ]))]),
            _: 1
          }),
          _createVNode(_component_v_table, {
            density: "compact",
            height: "170",
            "fixed-header": ""
          }, {
            default: _withCtx(() => [
              _cache[15] || (_cache[15] = _createElementVNode("thead", null, [
                _createElementVNode("tr", null, [
                  _createElementVNode("th", null, "时间"),
                  _createElementVNode("th", null, "触发方式"),
                  _createElementVNode("th", null, "结果")
                ])
              ], -1)),
              _createElementVNode("tbody", null, [
                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.history, (h, idx) => {
                  return (_openBlock(), _createElementBlock("tr", { key: idx }, [
                    _createElementVNode("td", _hoisted_12, _toDisplayString(h.time), 1),
                    _createElementVNode("td", _hoisted_13, _toDisplayString(h.trigger), 1),
                    _createElementVNode("td", null, _toDisplayString(h.summary), 1)
                  ]))
                }), 128)),
                (!data.value.history?.length)
                  ? (_openBlock(), _createElementBlock("tr", _hoisted_14, [...(_cache[14] || (_cache[14] = [
                      _createElementVNode("td", {
                        colspan: "3",
                        class: "text-center text-medium-emphasis py-4"
                      }, "暂无运行记录", -1)
                    ]))]))
                  : _createCommentVNode("", true)
              ])
            ]),
            _: 1
          })
        ]),
        _: 1
      })
    ]),
    _: 1
  }))
}
}

};

export { _sfc_main as default };
