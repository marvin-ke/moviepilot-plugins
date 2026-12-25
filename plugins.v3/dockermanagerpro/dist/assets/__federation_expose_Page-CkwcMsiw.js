import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { u as useHostEnv } from './styles-D7G6hDZg.js';

const {unref:_unref,createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,renderList:_renderList,Fragment:_Fragment,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = ["data-theme", "data-host"];
const _hoisted_2 = { class: "app-shell" };
const _hoisted_3 = { class: "topbar" };
const _hoisted_4 = { class: "topbar-actions" };
const _hoisted_5 = { class: "content-wrap" };
const _hoisted_6 = { class: "page-heading" };
const _hoisted_7 = { class: "summary-line" };
const _hoisted_8 = {
  key: 0,
  class: "summary-chip"
};
const _hoisted_9 = {
  key: 1,
  class: "summary-chip is-warning"
};
const _hoisted_10 = { class: "summary-chip" };
const _hoisted_11 = { class: "summary-chip" };
const _hoisted_12 = { class: "summary-chip" };
const _hoisted_13 = { class: "summary-chip" };
const _hoisted_14 = { class: "topbar-actions" };
const _hoisted_15 = ["disabled"];
const _hoisted_16 = ["disabled"];
const _hoisted_17 = ["disabled"];
const _hoisted_18 = {
  key: 0,
  class: "notice-bar"
};
const _hoisted_19 = {
  key: 1,
  class: "notice-bar notice-err"
};
const _hoisted_20 = { class: "panel" };
const _hoisted_21 = { class: "table-scroll" };
const _hoisted_22 = { style: {"white-space":"nowrap","font-weight":"600"} };
const _hoisted_23 = ["title"];
const _hoisted_24 = { style: {"white-space":"nowrap","color":"var(--muted)"} };
const _hoisted_25 = ["onClick"];
const _hoisted_26 = { key: 0 };
const _hoisted_27 = { class: "panel" };
const _hoisted_28 = { class: "table-scroll table-scroll-sm" };
const _hoisted_29 = { style: {"white-space":"nowrap"} };
const _hoisted_30 = { style: {"white-space":"nowrap"} };
const _hoisted_31 = { key: 0 };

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
const { themeOverride, hostTheme, isShell } = useHostEnv();
const theme = computed({
  get: () => themeOverride.value ?? hostTheme.value,
  set: v => { themeOverride.value = v; },
});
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
  toastMsg.value = '正在后台检测容器更新...';
  try {
    const res = await props.api.post(`plugin/${props.pluginId}/check_updates`);
    toastMsg.value = res?.message || res?.summary || '检测已触发';
    setTimeout(fetchStatus, 1800);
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
  if (c.protected) return { text: '受保护', cls: 'pill-warn', canUpdate: false }
  if (upd?.has_update) return { text: '可更新', cls: 'pill-err', canUpdate: true }
  return { text: '正常', cls: 'pill-ok', canUpdate: false }
}

onMounted(() => fetchStatus());

return (_ctx, _cache) => {
  return (_openBlock(), _createElementBlock("div", {
    class: "dmpro-root",
    "data-theme": theme.value,
    "data-host": _unref(isShell) ? 'app' : 'web'
  }, [
    _createElementVNode("div", _hoisted_2, [
      _createElementVNode("header", _hoisted_3, [
        _cache[2] || (_cache[2] = _createElementVNode("div", { class: "brand" }, [
          _createElementVNode("div", { class: "brand-badge" }, "DK"),
          _createElementVNode("div", null, [
            _createElementVNode("div", { class: "brand-title" }, "Docker管理Pro"),
            _createElementVNode("div", { class: "brand-sub" }, "容器运行状态 · 镜像占用 · 升级记录")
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
          }, "配置")
        ])
      ]),
      _createElementVNode("div", _hoisted_5, [
        _createElementVNode("div", _hoisted_6, [
          _createElementVNode("div", null, [
            _cache[8] || (_cache[8] = _createElementVNode("div", { class: "eyebrow" }, "DOCKER MANAGER · RUNTIME STATUS", -1)),
            _cache[9] || (_cache[9] = _createElementVNode("h1", null, "容器状态", -1)),
            _createElementVNode("div", _hoisted_7, [
              (data.value.docker_ok)
                ? (_openBlock(), _createElementBlock("span", _hoisted_8, [...(_cache[3] || (_cache[3] = [
                    _createElementVNode("i", { class: "status-dot is-on" }, null, -1),
                    _createTextVNode("Docker 连接正常 ", -1)
                  ]))]))
                : (_openBlock(), _createElementBlock("span", _hoisted_9, " Docker 连接异常 ")),
              _createElementVNode("span", _hoisted_10, [
                _cache[4] || (_cache[4] = _createTextVNode("容器总数 ", -1)),
                _createElementVNode("b", null, _toDisplayString(data.value.containers?.length || 0), 1)
              ]),
              _createElementVNode("span", _hoisted_11, [
                _cache[5] || (_cache[5] = _createTextVNode("镜像占用 ", -1)),
                _createElementVNode("b", null, _toDisplayString(data.value.image_stats?.total_count || 0) + " / " + _toDisplayString(data.value.image_stats?.total_size || '0 B'), 1)
              ]),
              _createElementVNode("span", _hoisted_12, [
                _cache[6] || (_cache[6] = _createTextVNode("悬空旧镜像 ", -1)),
                _createElementVNode("b", null, _toDisplayString(data.value.image_stats?.dangling_count || 0) + " / " + _toDisplayString(data.value.image_stats?.dangling_size || '0 B'), 1)
              ]),
              _createElementVNode("span", _hoisted_13, [
                _cache[7] || (_cache[7] = _createTextVNode("发现更新 ", -1)),
                _createElementVNode("b", null, _toDisplayString(updatableCount.value), 1)
              ])
            ])
          ]),
          _createElementVNode("div", _hoisted_14, [
            _createElementVNode("button", {
              type: "button",
              class: "btn btn-primary",
              disabled: !!busyAction.value,
              onClick: runCheckNow
            }, _toDisplayString(busyAction.value === 'check' ? '检测中...' : '立即检测/升级'), 9, _hoisted_15),
            _createElementVNode("button", {
              type: "button",
              class: "btn btn-warn",
              disabled: !!busyAction.value,
              onClick: runPruneNow
            }, _toDisplayString(busyAction.value === 'prune' ? '清理中...' : '清理旧镜像'), 9, _hoisted_16),
            _createElementVNode("button", {
              type: "button",
              class: "btn",
              disabled: loading.value,
              onClick: fetchStatus
            }, _toDisplayString(loading.value ? '正在读取...' : '刷新数据'), 9, _hoisted_17)
          ])
        ]),
        (toastMsg.value)
          ? (_openBlock(), _createElementBlock("div", _hoisted_18, _toDisplayString(toastMsg.value), 1))
          : _createCommentVNode("", true),
        (!data.value.docker_ok && data.value.docker_errors?.length)
          ? (_openBlock(), _createElementBlock("div", _hoisted_19, [
              (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.docker_errors, (err) => {
                return (_openBlock(), _createElementBlock("div", { key: err }, _toDisplayString(err), 1))
              }), 128))
            ]))
          : _createCommentVNode("", true),
        _createElementVNode("section", _hoisted_20, [
          _cache[12] || (_cache[12] = _createElementVNode("div", { class: "section-heading" }, [
            _createElementVNode("div", null, [
              _createElementVNode("span", { class: "section-kicker" }, "01 · CONTAINERS"),
              _createElementVNode("h2", null, "容器列表"),
              _createElementVNode("p", null, "固定高度内部滚动；若显示红色「可更新」，可直接点击触发单容器升级")
            ])
          ], -1)),
          _createElementVNode("div", _hoisted_21, [
            _createElementVNode("table", null, [
              _cache[11] || (_cache[11] = _createElementVNode("thead", null, [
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
                    _createElementVNode("td", _hoisted_22, _toDisplayString(c.display_name || c.name), 1),
                    _createElementVNode("td", {
                      style: {"max-width":"300px","overflow":"hidden","text-overflow":"ellipsis","white-space":"nowrap"},
                      title: c.image
                    }, _toDisplayString(c.image), 9, _hoisted_23),
                    _createElementVNode("td", _hoisted_24, _toDisplayString(c.status), 1),
                    _createElementVNode("td", null, [
                      _createElementVNode("span", {
                        class: _normalizeClass(["pill", badgeInfo(c).cls]),
                        onClick: $event => (badgeInfo(c).canUpdate ? updateOne(c) : null)
                      }, _toDisplayString(busyAction.value === `up:${c.name}` ? '升级中...' : badgeInfo(c).text), 11, _hoisted_25)
                    ])
                  ]))
                }), 128)),
                (!data.value.containers?.length)
                  ? (_openBlock(), _createElementBlock("tr", _hoisted_26, [...(_cache[10] || (_cache[10] = [
                      _createElementVNode("td", {
                        colspan: "4",
                        style: {"text-align":"center","color":"var(--muted)","padding":"20px"}
                      }, "暂无容器数据", -1)
                    ]))]))
                  : _createCommentVNode("", true)
              ])
            ])
          ])
        ]),
        _createElementVNode("section", _hoisted_27, [
          _cache[15] || (_cache[15] = _createElementVNode("div", { class: "section-heading" }, [
            _createElementVNode("div", null, [
              _createElementVNode("span", { class: "section-kicker" }, "02 · HISTORY"),
              _createElementVNode("h2", null, "最近运行记录")
            ])
          ], -1)),
          _createElementVNode("div", _hoisted_28, [
            _createElementVNode("table", null, [
              _cache[14] || (_cache[14] = _createElementVNode("thead", null, [
                _createElementVNode("tr", null, [
                  _createElementVNode("th", null, "时间"),
                  _createElementVNode("th", null, "触发方式"),
                  _createElementVNode("th", null, "结果")
                ])
              ], -1)),
              _createElementVNode("tbody", null, [
                (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.history, (h, idx) => {
                  return (_openBlock(), _createElementBlock("tr", { key: idx }, [
                    _createElementVNode("td", _hoisted_29, _toDisplayString(h.time), 1),
                    _createElementVNode("td", _hoisted_30, _toDisplayString(h.trigger), 1),
                    _createElementVNode("td", null, _toDisplayString(h.summary), 1)
                  ]))
                }), 128)),
                (!data.value.history?.length)
                  ? (_openBlock(), _createElementBlock("tr", _hoisted_31, [...(_cache[13] || (_cache[13] = [
                      _createElementVNode("td", {
                        colspan: "3",
                        style: {"text-align":"center","color":"var(--muted)","padding":"18px"}
                      }, "暂无运行记录", -1)
                    ]))]))
                  : _createCommentVNode("", true)
              ])
            ])
          ])
        ])
      ])
    ])
  ], 8, _hoisted_1))
}
}

};

export { _sfc_main as default };
