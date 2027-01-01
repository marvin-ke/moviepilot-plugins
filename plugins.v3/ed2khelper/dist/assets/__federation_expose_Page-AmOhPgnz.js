import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc } from './_plugin-vue_export-helper-pcqpp-6-.js';

const {createElementVNode:_createElementVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,resolveComponent:_resolveComponent,withCtx:_withCtx,createVNode:_createVNode,openBlock:_openBlock,createBlock:_createBlock,createCommentVNode:_createCommentVNode,Fragment:_Fragment,createElementBlock:_createElementBlock,renderList:_renderList,normalizeClass:_normalizeClass} = await importShared('vue');


const _hoisted_1 = { class: "ed2k-page-header" };
const _hoisted_2 = { class: "ed2k-header-brand" };
const _hoisted_3 = { class: "ed2k-page-title" };
const _hoisted_4 = { class: "d-flex align-center ga-2" };
const _hoisted_5 = { class: "ed2k-page-body" };
const _hoisted_6 = { class: "ed2k-stats-grid mb-3" };
const _hoisted_7 = { class: "ed2k-stat-card is-purple" };
const _hoisted_8 = { class: "ed2k-stat-val" };
const _hoisted_9 = { class: "ed2k-stat-card is-green" };
const _hoisted_10 = { class: "ed2k-stat-val" };
const _hoisted_11 = { class: "ed2k-stat-card is-blue" };
const _hoisted_12 = { class: "ed2k-stat-val" };
const _hoisted_13 = { class: "ed2k-stat-card is-slate" };
const _hoisted_14 = { class: "ed2k-stat-val is-text" };
const _hoisted_15 = { class: "ed2k-card mb-3" };
const _hoisted_16 = { class: "d-flex align-center justify-space-between flex-wrap ga-2 mb-2" };
const _hoisted_17 = { class: "d-flex align-center ga-2" };
const _hoisted_18 = { class: "ed2k-muted-text" };
const _hoisted_19 = { class: "ed2k-muted-text" };
const _hoisted_20 = { key: 0 };
const _hoisted_21 = {
  key: 0,
  class: "mt-3"
};
const _hoisted_22 = { class: "ed2k-resume-info" };
const _hoisted_23 = { class: "ed2k-muted-text" };
const _hoisted_24 = { class: "ed2k-resume-path" };
const _hoisted_25 = { class: "ed2k-resume-rem" };
const _hoisted_26 = { class: "ed2k-card ed2k-table-card mb-3" };
const _hoisted_27 = { class: "d-flex align-center justify-space-between px-4 pt-3 pb-2" };
const _hoisted_28 = { class: "ed2k-section-title" };
const _hoisted_29 = { key: 0 };
const _hoisted_30 = { class: "text-caption text-no-wrap" };
const _hoisted_31 = { class: "text-no-wrap" };
const _hoisted_32 = { class: "ed2k-col-name text-body-2" };
const _hoisted_33 = { class: "text-caption text-no-wrap" };
const _hoisted_34 = { class: "ed2k-col-link" };
const _hoisted_35 = {
  key: 0,
  class: "d-flex align-center ga-2"
};
const _hoisted_36 = ["title"];
const _hoisted_37 = {
  key: 1,
  class: "text-medium-emphasis"
};
const _hoisted_38 = { class: "text-no-wrap" };
const _hoisted_39 = { class: "ed2k-card mb-3" };
const _hoisted_40 = { class: "d-flex align-center justify-space-between flex-wrap ga-2 mb-3" };
const _hoisted_41 = { class: "ed2k-section-title" };
const _hoisted_42 = {
  key: 0,
  class: "ed2k-empty"
};
const _hoisted_43 = {
  key: 1,
  class: "ed2k-empty"
};
const _hoisted_44 = { class: "d-flex flex-wrap ga-2 mb-3" };
const _hoisted_45 = {
  key: 0,
  class: "ed2k-empty text-warning"
};
const _hoisted_46 = {
  key: 1,
  class: "ed2k-browser-box"
};
const _hoisted_47 = { class: "ed2k-browser-bar" };
const _hoisted_48 = { class: "ed2k-browser-path" };
const _hoisted_49 = { class: "ed2k-muted-text" };
const _hoisted_50 = { class: "d-flex align-center flex-wrap ga-2" };
const _hoisted_51 = {
  key: 0,
  class: "ed2k-empty"
};
const _hoisted_52 = {
  key: 1,
  class: "ed2k-entry-list"
};
const _hoisted_53 = ["onClick"];
const _hoisted_54 = {
  key: 2,
  class: "d-flex justify-end ga-2 mt-3"
};
const _hoisted_55 = { class: "ed2k-card" };
const _hoisted_56 = { class: "d-flex align-center justify-space-between flex-wrap ga-2 mb-2" };
const _hoisted_57 = { class: "ed2k-section-title" };
const _hoisted_58 = {
  key: 0,
  class: "ed2k-empty"
};
const _hoisted_59 = { class: "d-flex flex-wrap ga-2 mb-3" };
const _hoisted_60 = {
  key: 0,
  class: "d-flex ga-2 mb-3"
};
const _hoisted_61 = {
  key: 1,
  class: "d-flex align-center flex-wrap ga-2"
};
const _hoisted_62 = { class: "ed2k-muted-text" };
const _hoisted_63 = { class: "ed2k-page-footer" };
const _hoisted_64 = { class: "d-flex align-center ga-3" };

const {onBeforeUnmount,onMounted,ref} = await importShared('vue');



const _sfc_main = {
  __name: 'Page',
  props: {
  api: { type: Object, default: () => ({}) },
  pluginId: { type: String, default: 'Ed2kHelper' },
},
  emits: ['switch', 'close'],
  setup(__props, { emit: __emit }) {

const props = __props;
const emit = __emit;

const rootRef = ref(null);
let dialogContentEl = null;
let prevMaxWidth = '';
let prevWidth = '';
let pollTimer = null;

function expandHostDialog() {
  const el = rootRef.value?.closest?.('.v-overlay__content');
  if (!el) return
  dialogContentEl = el;
  prevMaxWidth = el.style.maxWidth;
  prevWidth = el.style.width;
  el.style.maxWidth = 'min(1360px, 95vw)';
  el.style.width = 'min(1360px, 95vw)';
}

function restoreHostDialog() {
  if (!dialogContentEl) return
  dialogContentEl.style.maxWidth = prevMaxWidth;
  dialogContentEl.style.width = prevWidth;
  dialogContentEl = null;
}

const loading = ref(false);
const downloading = ref(false);
const confirmDelete = ref(false);
const toastMsg = ref('');
const toastType = ref('info');
const data = ref({
  enabled: false,
  running: false,
  status: '',
  roots: [],
  stats: { total_generated: 0, today_generated: 0, reports_count: 0, state_label: '空闲' },
  progress: { running: false, label: '空闲', percent: 0, updated_at: '-' },
  records: [],
  unfinished_jobs: [],
  reports: { total: 0, page: 1, pages: 1, selected: null, protected: false, items: [] },
  browser: null,
});

function showToast(msg, type = 'info') {
  toastMsg.value = msg;
  toastType.value = type;
}

function syncPolling(isRunning) {
  if (isRunning && !pollTimer) {
    pollTimer = setInterval(() => { void fetchDashboard(true); }, 2000);
  } else if (!isRunning && pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

async function fetchDashboard(silent = false) {
  if (!props.api?.get) return
  if (!silent) loading.value = true;
  try {
    const url = silent
      ? `plugin/${props.pluginId}/dashboard?lite=1`
      : `plugin/${props.pluginId}/dashboard`;
    const res = await props.api.get(url);
    if (res?.success) {
      if (silent && res.lite) {
        data.value = {
          ...data.value,
          enabled: res.enabled,
          running: res.running,
          status: res.status,
          stats: { ...data.value.stats, ...res.stats },
          progress: res.progress || data.value.progress,
          records: res.records || data.value.records,
        };
      } else {
        data.value = res;
      }
      syncPolling(Boolean(res.running));
    }
  } catch (err) {
    if (!silent) showToast(`读取状态失败：${err?.message || err}`, 'error');
  } finally {
    if (!silent) loading.value = false;
  }
}

async function browsePath(storage, path, page = 1) {
  const res = await props.api.post(`plugin/${props.pluginId}/browse`, { storage, path, page });
  if (res && !res.success && res.message) showToast(res.message, 'warning');
  await fetchDashboard();
}

async function generateSingle(storage, path) {
  const res = await props.api.post(`plugin/${props.pluginId}/generate`, { storage, type: 'file', path });
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning');
  await fetchDashboard();
}

async function generateBatch(storage, path) {
  const res = await props.api.post(`plugin/${props.pluginId}/generate_batch`, { storage, path });
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning');
  await fetchDashboard();
}

async function resumeJob(jobId) {
  const res = await props.api.post(`plugin/${props.pluginId}/resume`, { job_id: jobId });
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning');
  await fetchDashboard();
}

async function clearRecords() {
  const res = await props.api.post(`plugin/${props.pluginId}/clear_records`);
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning');
  await fetchDashboard();
}

async function copyLink(text) {
  try {
    await navigator.clipboard.writeText(text);
    showToast('已复制 eD2k 链接到剪贴板', 'success');
  } catch {
    showToast('复制失败，请手动复制', 'warning');
  }
}

async function selectReport(filename, page = 1) {
  confirmDelete.value = false;
  await props.api.post(`plugin/${props.pluginId}/select_report`, { filename, page });
  await fetchDashboard();
}

async function downloadSelectedReport() {
  const filename = data.value.reports?.selected;
  if (!filename) return
  downloading.value = true;
  try {
    const res = await props.api.get(`plugin/${props.pluginId}/download_report?filename=${encodeURIComponent(filename)}`);
    if (res?.success && res.b64) {
      const a = document.createElement('a');
      a.href = `data:${res.mime || 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'};base64,${res.b64}`;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } else {
      showToast(res?.message || '下载失败', 'error');
    }
  } finally {
    downloading.value = false;
  }
}

async function confirmCleanupReport() {
  const filename = data.value.reports?.selected;
  if (!filename) return
  await props.api.post(`plugin/${props.pluginId}/cleanup_report`, { filename, action: 'prepare' });
  const res = await props.api.post(`plugin/${props.pluginId}/cleanup_report`, { filename, action: 'confirm' });
  confirmDelete.value = false;
  if (res?.message) showToast(res.message, res.success ? 'success' : 'warning');
  await fetchDashboard();
}

onMounted(() => {
  expandHostDialog();
  void fetchDashboard();
});
onBeforeUnmount(() => {
  syncPolling(false);
  restoreHostDialog();
});

return (_ctx, _cache) => {
  const _component_v_chip = _resolveComponent("v-chip");
  const _component_v_btn = _resolveComponent("v-btn");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_icon = _resolveComponent("v-icon");
  const _component_v_progress_linear = _resolveComponent("v-progress-linear");
  const _component_v_divider = _resolveComponent("v-divider");
  const _component_v_table = _resolveComponent("v-table");
  const _component_v_theme_provider = _resolveComponent("v-theme-provider");

  return (_openBlock(), _createElementBlock("div", {
    ref_key: "rootRef",
    ref: rootRef,
    class: "ed2k-page-shell",
    "data-theme": "dark"
  }, [
    _createVNode(_component_v_theme_provider, {
      theme: "dark",
      class: "ed2k-theme-provider"
    }, {
      default: _withCtx(() => [
        _createElementVNode("div", _hoisted_1, [
          _createElementVNode("div", _hoisted_2, [
            _cache[14] || (_cache[14] = _createElementVNode("div", { class: "ed2k-brand-badge" }, "eD2k", -1)),
            _createElementVNode("div", null, [
              _cache[13] || (_cache[13] = _createElementVNode("div", { class: "ed2k-eyebrow" }, "ED2K HELPER · STATUS", -1)),
              _createElementVNode("div", _hoisted_3, [
                _cache[12] || (_cache[12] = _createTextVNode(" ed2k生成助手 - 运行数据 ", -1)),
                _createVNode(_component_v_chip, {
                  size: "x-small",
                  color: data.value.running ? 'warning' : (data.value.enabled ? 'success' : 'default'),
                  variant: "tonal",
                  class: "ms-2"
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(data.value.running ? '计算中' : (data.value.enabled ? '已启用' : '未启用')), 1)
                  ]),
                  _: 1
                }, 8, ["color"])
              ])
            ])
          ]),
          _createElementVNode("div", _hoisted_4, [
            _createVNode(_component_v_btn, {
              icon: "mdi-close",
              size: "small",
              variant: "text",
              "aria-label": "关闭",
              onClick: _cache[0] || (_cache[0] = $event => (emit('close')))
            })
          ])
        ]),
        _createElementVNode("div", _hoisted_5, [
          (toastMsg.value)
            ? (_openBlock(), _createBlock(_component_v_alert, {
                key: 0,
                type: toastType.value,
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
              }, 8, ["type"]))
            : _createCommentVNode("", true),
          _createElementVNode("div", _hoisted_6, [
            _createElementVNode("div", _hoisted_7, [
              _createElementVNode("div", null, [
                _cache[15] || (_cache[15] = _createElementVNode("div", { class: "ed2k-stat-label" }, "累计生成 eD2k", -1)),
                _createElementVNode("div", _hoisted_8, _toDisplayString(data.value.stats?.total_generated || 0), 1)
              ]),
              _createVNode(_component_v_icon, {
                icon: "mdi-link-variant",
                size: "26",
                color: "purple-lighten-2"
              })
            ]),
            _createElementVNode("div", _hoisted_9, [
              _createElementVNode("div", null, [
                _cache[16] || (_cache[16] = _createElementVNode("div", { class: "ed2k-stat-label" }, "今日生成", -1)),
                _createElementVNode("div", _hoisted_10, _toDisplayString(data.value.stats?.today_generated || 0), 1)
              ]),
              _createVNode(_component_v_icon, {
                icon: "mdi-calendar-today",
                size: "26",
                color: "success"
              })
            ]),
            _createElementVNode("div", _hoisted_11, [
              _createElementVNode("div", null, [
                _cache[17] || (_cache[17] = _createElementVNode("div", { class: "ed2k-stat-label" }, "历史报表数", -1)),
                _createElementVNode("div", _hoisted_12, _toDisplayString(data.value.stats?.reports_count || 0), 1)
              ]),
              _createVNode(_component_v_icon, {
                icon: "mdi-file-excel-outline",
                size: "26",
                color: "info"
              })
            ]),
            _createElementVNode("div", _hoisted_13, [
              _createElementVNode("div", null, [
                _cache[18] || (_cache[18] = _createElementVNode("div", { class: "ed2k-stat-label" }, "当前状态", -1)),
                _createElementVNode("div", _hoisted_14, _toDisplayString(data.value.stats?.state_label || '空闲'), 1)
              ]),
              _createVNode(_component_v_icon, {
                icon: "mdi-progress-clock",
                size: "26",
                color: "grey-lighten-1"
              })
            ])
          ]),
          _createElementVNode("div", _hoisted_15, [
            _createElementVNode("div", _hoisted_16, [
              _createElementVNode("div", _hoisted_17, [
                _createVNode(_component_v_icon, {
                  icon: "mdi-lightning-bolt-outline",
                  size: "18",
                  color: data.value.running ? 'warning' : (data.value.progress?.label === '已完成' ? 'success' : 'primary')
                }, null, 8, ["color"]),
                _cache[19] || (_cache[19] = _createElementVNode("span", { class: "ed2k-section-title" }, "eD2k 计算任务进度", -1)),
                _createVNode(_component_v_chip, {
                  size: "x-small",
                  variant: "tonal",
                  color: data.value.running ? 'warning' : (data.value.progress?.label === '已完成' ? 'success' : 'default')
                }, {
                  default: _withCtx(() => [
                    _createTextVNode(_toDisplayString(data.value.running ? '进行中' : (data.value.progress?.label || '空闲')), 1)
                  ]),
                  _: 1
                }, 8, ["color"])
              ]),
              _createElementVNode("span", _hoisted_18, "更新于 " + _toDisplayString(data.value.progress?.updated_at || '-'), 1)
            ]),
            _createVNode(_component_v_progress_linear, {
              "model-value": data.value.running ? (data.value.progress?.percent || 0) : (data.value.progress?.label === '已完成' ? 100 : 0),
              color: data.value.running ? 'warning' : (data.value.progress?.label === '已完成' ? 'success' : 'primary'),
              height: "8",
              rounded: "",
              class: "mb-2"
            }, null, 8, ["model-value", "color"]),
            _createElementVNode("div", _hoisted_19, [
              (data.value.running)
                ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                    _createTextVNode(" 已读取 " + _toDisplayString(data.value.progress?.done_text) + " / " + _toDisplayString(data.value.progress?.total_text) + "（" + _toDisplayString(data.value.progress?.percent) + "%） | 速度 " + _toDisplayString(data.value.progress?.speed_text) + " · 预计剩余 " + _toDisplayString(data.value.progress?.eta_text) + " | 成功 " + _toDisplayString(data.value.progress?.saved || 0) + " · 跳过 " + _toDisplayString(data.value.progress?.skipped || 0) + " · 失败 " + _toDisplayString(data.value.progress?.failed || 0), 1)
                  ], 64))
                : (data.value.progress?.label === '已完成')
                  ? (_openBlock(), _createElementBlock(_Fragment, { key: 1 }, [
                      _createTextVNode(" 已处理 " + _toDisplayString(data.value.progress?.processed_files || 0) + " / " + _toDisplayString(data.value.progress?.total_files || 0) + "（100.0%） | 成功 " + _toDisplayString(data.value.progress?.saved || 0) + " · 跳过 " + _toDisplayString(data.value.progress?.skipped || 0) + " · 失败 " + _toDisplayString(data.value.progress?.failed || 0) + " ", 1),
                      (data.value.progress?.target_path)
                        ? (_openBlock(), _createElementBlock("span", _hoisted_20, " | 目标：" + _toDisplayString(data.value.progress.target_path), 1))
                        : _createCommentVNode("", true)
                    ], 64))
                  : (_openBlock(), _createElementBlock(_Fragment, { key: 2 }, [
                      _createTextVNode(_toDisplayString(data.value.enabled ? (data.value.status || '当前无运行中任务，可在下方目录选择文件或批量生成。') : '插件未启用，请先点击右下角「设置」启用。'), 1)
                    ], 64))
            ]),
            (data.value.unfinished_jobs?.length)
              ? (_openBlock(), _createElementBlock("div", _hoisted_21, [
                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.unfinished_jobs, (job) => {
                    return (_openBlock(), _createElementBlock("div", {
                      key: job.id,
                      class: "ed2k-resume-row"
                    }, [
                      _createElementVNode("div", _hoisted_22, [
                        _createElementVNode("span", _hoisted_23, _toDisplayString(job.started), 1),
                        _createElementVNode("span", _hoisted_24, _toDisplayString(job.path), 1),
                        _createElementVNode("span", _hoisted_25, _toDisplayString(job.remaining ? `还剩 ${job.remaining}/${job.total} 个文件` : (job.planned ? '等待完成报表' : '尚未扫描文件')), 1)
                      ]),
                      _createVNode(_component_v_btn, {
                        size: "small",
                        color: "primary",
                        variant: "tonal",
                        "prepend-icon": "mdi-play",
                        disabled: data.value.running,
                        onClick: $event => (resumeJob(job.id))
                      }, {
                        default: _withCtx(() => [...(_cache[20] || (_cache[20] = [
                          _createTextVNode(" 继续任务 ", -1)
                        ]))]),
                        _: 1
                      }, 8, ["disabled", "onClick"])
                    ]))
                  }), 128))
                ]))
              : _createCommentVNode("", true)
          ]),
          _createElementVNode("div", _hoisted_26, [
            _createElementVNode("div", _hoisted_27, [
              _createElementVNode("div", _hoisted_28, [
                _createVNode(_component_v_icon, {
                  icon: "mdi-history",
                  size: "18",
                  color: "primary",
                  class: "me-2"
                }),
                _createTextVNode(" 最近生成记录（" + _toDisplayString(data.value.records?.length || 0) + " 条） ", 1)
              ]),
              (data.value.records?.length)
                ? (_openBlock(), _createBlock(_component_v_btn, {
                    key: 0,
                    size: "x-small",
                    variant: "text",
                    color: "error",
                    "prepend-icon": "mdi-delete-outline",
                    onClick: clearRecords
                  }, {
                    default: _withCtx(() => [...(_cache[21] || (_cache[21] = [
                      _createTextVNode(" 清空记录 ", -1)
                    ]))]),
                    _: 1
                  }))
                : _createCommentVNode("", true)
            ]),
            _createVNode(_component_v_divider),
            _createVNode(_component_v_table, { density: "compact" }, {
              default: _withCtx(() => [
                _cache[24] || (_cache[24] = _createElementVNode("thead", null, [
                  _createElementVNode("tr", null, [
                    _createElementVNode("th", { class: "text-no-wrap" }, "时间"),
                    _createElementVNode("th", { class: "text-no-wrap" }, "方式"),
                    _createElementVNode("th", { class: "text-no-wrap" }, "文件名"),
                    _createElementVNode("th", { class: "text-no-wrap" }, "大小"),
                    _createElementVNode("th", { class: "text-no-wrap" }, "eD2k 链接"),
                    _createElementVNode("th", { class: "text-no-wrap" }, "状态")
                  ])
                ], -1)),
                _createElementVNode("tbody", null, [
                  (!data.value.records?.length)
                    ? (_openBlock(), _createElementBlock("tr", _hoisted_29, [...(_cache[22] || (_cache[22] = [
                        _createElementVNode("td", {
                          colspan: "6",
                          class: "text-center text-medium-emphasis py-5"
                        }, " 暂无生成记录，在下方选择文件或目录点击生成后将自动记录。 ", -1)
                      ]))]))
                    : _createCommentVNode("", true),
                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.records, (rec, idx) => {
                    return (_openBlock(), _createElementBlock("tr", {
                      key: `${rec.time}-${idx}`
                    }, [
                      _createElementVNode("td", _hoisted_30, _toDisplayString(rec.time), 1),
                      _createElementVNode("td", _hoisted_31, [
                        _createVNode(_component_v_chip, {
                          size: "x-small",
                          color: rec.mode === '批量' ? 'purple' : 'info',
                          variant: "tonal"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(rec.mode), 1)
                          ]),
                          _: 2
                        }, 1032, ["color"])
                      ]),
                      _createElementVNode("td", _hoisted_32, _toDisplayString(rec.name), 1),
                      _createElementVNode("td", _hoisted_33, _toDisplayString(rec.size), 1),
                      _createElementVNode("td", _hoisted_34, [
                        (rec.ed2k)
                          ? (_openBlock(), _createElementBlock("div", _hoisted_35, [
                              _createElementVNode("span", {
                                class: "ed2k-link-text",
                                title: rec.ed2k
                              }, _toDisplayString(rec.ed2k), 9, _hoisted_36),
                              _createVNode(_component_v_btn, {
                                size: "x-small",
                                variant: "tonal",
                                color: "primary",
                                onClick: $event => (copyLink(rec.ed2k))
                              }, {
                                default: _withCtx(() => [...(_cache[23] || (_cache[23] = [
                                  _createTextVNode(" 复制 ", -1)
                                ]))]),
                                _: 1
                              }, 8, ["onClick"])
                            ]))
                          : (_openBlock(), _createElementBlock("span", _hoisted_37, "-"))
                      ]),
                      _createElementVNode("td", _hoisted_38, [
                        _createVNode(_component_v_chip, {
                          size: "x-small",
                          color: rec.status === '成功' ? 'success' : (rec.status === '跳过' ? 'warning' : 'error'),
                          variant: "tonal"
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(rec.status), 1)
                          ]),
                          _: 2
                        }, 1032, ["color"])
                      ])
                    ]))
                  }), 128))
                ])
              ]),
              _: 1
            })
          ]),
          _createElementVNode("div", _hoisted_39, [
            _createElementVNode("div", _hoisted_40, [
              _createElementVNode("div", null, [
                _createElementVNode("div", _hoisted_41, [
                  _createVNode(_component_v_icon, {
                    icon: "mdi-folder-open-outline",
                    size: "18",
                    color: "primary",
                    class: "me-2"
                  }),
                  _cache[25] || (_cache[25] = _createTextVNode(" 本地目录与一键生成 ", -1))
                ]),
                _cache[26] || (_cache[26] = _createElementVNode("div", { class: "ed2k-section-desc" }, "点击下方目录切换路径，支持单文件生成或整目录批量生成（批量不进入子目录）。", -1))
              ])
            ]),
            (!data.value.enabled)
              ? (_openBlock(), _createElementBlock("div", _hoisted_42, "请先启用插件。"))
              : (!data.value.roots?.length)
                ? (_openBlock(), _createElementBlock("div", _hoisted_43, "尚未配置可访问的本地目录，请先在「设置」中添加。"))
                : (_openBlock(), _createElementBlock(_Fragment, { key: 2 }, [
                    _createElementVNode("div", _hoisted_44, [
                      (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.roots, (r) => {
                        return (_openBlock(), _createBlock(_component_v_chip, {
                          key: r.raw || r,
                          size: "small",
                          color: (data.value.browser?.storage === r.storage && data.value.browser?.root === r.path) ? 'primary' : 'default',
                          variant: (data.value.browser?.storage === r.storage && data.value.browser?.root === r.path) ? 'tonal' : 'outlined',
                          "prepend-icon": r.storage === 'local' ? 'mdi-folder-home-outline' : 'mdi-cloud-outline',
                          class: "ed2k-click-chip",
                          onClick: $event => (browsePath(r.storage || 'local', r.path || r, 1))
                        }, {
                          default: _withCtx(() => [
                            _createTextVNode(_toDisplayString(r.label || r), 1)
                          ]),
                          _: 2
                        }, 1032, ["color", "variant", "prepend-icon", "onClick"]))
                      }), 128))
                    ]),
                    (data.value.browser?.error)
                      ? (_openBlock(), _createElementBlock("div", _hoisted_45, _toDisplayString(data.value.browser.error), 1))
                      : (data.value.browser)
                        ? (_openBlock(), _createElementBlock("div", _hoisted_46, [
                            _createElementVNode("div", _hoisted_47, [
                              _createElementVNode("div", _hoisted_48, [
                                _createVNode(_component_v_chip, {
                                  size: "x-small",
                                  color: "info",
                                  variant: "tonal"
                                }, {
                                  default: _withCtx(() => [
                                    _createTextVNode(_toDisplayString(data.value.browser.storage === 'local' ? '本地' : data.value.browser.storage), 1)
                                  ]),
                                  _: 1
                                }),
                                _createElementVNode("span", null, _toDisplayString(data.value.browser.path), 1),
                                _createElementVNode("span", _hoisted_49, "第 " + _toDisplayString(data.value.browser.page) + "/" + _toDisplayString(data.value.browser.pages) + " 页", 1)
                              ]),
                              _createElementVNode("div", _hoisted_50, [
                                (data.value.browser.parent)
                                  ? (_openBlock(), _createBlock(_component_v_btn, {
                                      key: 0,
                                      size: "small",
                                      variant: "tonal",
                                      "prepend-icon": "mdi-arrow-up",
                                      onClick: _cache[2] || (_cache[2] = $event => (browsePath(data.value.browser.storage || 'local', data.value.browser.parent, 1)))
                                    }, {
                                      default: _withCtx(() => [...(_cache[27] || (_cache[27] = [
                                        _createTextVNode(" 上一级 ", -1)
                                      ]))]),
                                      _: 1
                                    }))
                                  : _createCommentVNode("", true),
                                (data.value.browser.file_count > 0)
                                  ? (_openBlock(), _createBlock(_component_v_btn, {
                                      key: 1,
                                      size: "small",
                                      color: "primary",
                                      variant: "elevated",
                                      "prepend-icon": "mdi-lightning-bolt",
                                      disabled: data.value.running,
                                      onClick: _cache[3] || (_cache[3] = $event => (generateBatch(data.value.browser.storage || 'local', data.value.browser.path)))
                                    }, {
                                      default: _withCtx(() => [
                                        _createTextVNode(" 批量生成本目录 (" + _toDisplayString(data.value.browser.file_count) + " 个) ", 1)
                                      ]),
                                      _: 1
                                    }, 8, ["disabled"]))
                                  : _createCommentVNode("", true)
                              ])
                            ]),
                            (!data.value.browser.entries?.length)
                              ? (_openBlock(), _createElementBlock("div", _hoisted_51, " 当前目录没有子目录或符合扩展名的视频文件。 "))
                              : (_openBlock(), _createElementBlock("div", _hoisted_52, [
                                  (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.browser.entries, (item) => {
                                    return (_openBlock(), _createElementBlock("div", {
                                      key: item.path,
                                      class: "ed2k-entry-row"
                                    }, [
                                      _createElementVNode("div", {
                                        class: _normalizeClass(["ed2k-entry-name", { 'is-dir': !item.is_file }]),
                                        onClick: $event => (!item.is_file && browsePath(item.storage || 'local', item.path, 1))
                                      }, [
                                        _createVNode(_component_v_icon, {
                                          icon: item.is_file ? 'mdi-file-video-outline' : 'mdi-folder',
                                          size: "18",
                                          color: item.is_file ? 'info' : 'warning',
                                          class: "me-2"
                                        }, null, 8, ["icon", "color"]),
                                        _createElementVNode("span", null, _toDisplayString(item.name), 1)
                                      ], 10, _hoisted_53),
                                      (item.is_file)
                                        ? (_openBlock(), _createBlock(_component_v_btn, {
                                            key: 0,
                                            size: "x-small",
                                            color: "primary",
                                            variant: "tonal",
                                            disabled: data.value.running,
                                            onClick: $event => (generateSingle(item.storage || 'local', item.path))
                                          }, {
                                            default: _withCtx(() => [...(_cache[28] || (_cache[28] = [
                                              _createTextVNode(" 生成 eD2k ", -1)
                                            ]))]),
                                            _: 1
                                          }, 8, ["disabled", "onClick"]))
                                        : (_openBlock(), _createBlock(_component_v_btn, {
                                            key: 1,
                                            size: "x-small",
                                            variant: "text",
                                            onClick: $event => (browsePath(item.storage || 'local', item.path, 1))
                                          }, {
                                            default: _withCtx(() => [...(_cache[29] || (_cache[29] = [
                                              _createTextVNode(" 打开 ", -1)
                                            ]))]),
                                            _: 1
                                          }, 8, ["onClick"]))
                                    ]))
                                  }), 128))
                                ])),
                            (data.value.browser.pages > 1)
                              ? (_openBlock(), _createElementBlock("div", _hoisted_54, [
                                  _createVNode(_component_v_btn, {
                                    size: "small",
                                    variant: "tonal",
                                    disabled: data.value.browser.page <= 1,
                                    onClick: _cache[4] || (_cache[4] = $event => (browsePath(data.value.browser.storage || 'local', data.value.browser.path, data.value.browser.page - 1)))
                                  }, {
                                    default: _withCtx(() => [...(_cache[30] || (_cache[30] = [
                                      _createTextVNode(" 上一页 ", -1)
                                    ]))]),
                                    _: 1
                                  }, 8, ["disabled"]),
                                  _createVNode(_component_v_btn, {
                                    size: "small",
                                    variant: "tonal",
                                    disabled: data.value.browser.page >= data.value.browser.pages,
                                    onClick: _cache[5] || (_cache[5] = $event => (browsePath(data.value.browser.storage || 'local', data.value.browser.path, data.value.browser.page + 1)))
                                  }, {
                                    default: _withCtx(() => [...(_cache[31] || (_cache[31] = [
                                      _createTextVNode(" 下一页 ", -1)
                                    ]))]),
                                    _: 1
                                  }, 8, ["disabled"])
                                ]))
                              : _createCommentVNode("", true)
                          ]))
                        : _createCommentVNode("", true)
                  ], 64))
          ]),
          _createElementVNode("div", _hoisted_55, [
            _createElementVNode("div", _hoisted_56, [
              _createElementVNode("div", null, [
                _createElementVNode("div", _hoisted_57, [
                  _createVNode(_component_v_icon, {
                    icon: "mdi-file-excel-outline",
                    size: "18",
                    color: "success",
                    class: "me-2"
                  }),
                  _createTextVNode(" 历史 Excel 报表（共 " + _toDisplayString(data.value.reports?.total || 0) + " 份） ", 1)
                ]),
                _cache[32] || (_cache[32] = _createElementVNode("div", { class: "ed2k-section-desc" }, "批量生成后会自动生成 Excel，包含文件名、大小与完整 eD2k 链接。", -1))
              ])
            ]),
            (!data.value.reports?.items?.length)
              ? (_openBlock(), _createElementBlock("div", _hoisted_58, " 暂无报表。生成第一个 eD2k 后，Excel 会自动出现在这里。 "))
              : (_openBlock(), _createElementBlock(_Fragment, { key: 1 }, [
                  _createElementVNode("div", _hoisted_59, [
                    (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(data.value.reports.items, (fname) => {
                      return (_openBlock(), _createBlock(_component_v_chip, {
                        key: fname,
                        size: "small",
                        color: data.value.reports.selected === fname ? 'primary' : 'default',
                        variant: data.value.reports.selected === fname ? 'tonal' : 'outlined',
                        "prepend-icon": data.value.reports.selected === fname ? 'mdi-check' : 'mdi-file-excel-outline',
                        class: "ed2k-click-chip",
                        onClick: $event => (selectReport(fname, data.value.reports.page))
                      }, {
                        default: _withCtx(() => [
                          _createTextVNode(_toDisplayString(fname), 1)
                        ]),
                        _: 2
                      }, 1032, ["color", "variant", "prepend-icon", "onClick"]))
                    }), 128))
                  ]),
                  (data.value.reports.pages > 1)
                    ? (_openBlock(), _createElementBlock("div", _hoisted_60, [
                        _createVNode(_component_v_btn, {
                          size: "x-small",
                          variant: "tonal",
                          disabled: data.value.reports.page <= 1,
                          onClick: _cache[6] || (_cache[6] = $event => (selectReport(null, data.value.reports.page - 1)))
                        }, {
                          default: _withCtx(() => [...(_cache[33] || (_cache[33] = [
                            _createTextVNode("上一页", -1)
                          ]))]),
                          _: 1
                        }, 8, ["disabled"]),
                        _createVNode(_component_v_btn, {
                          size: "x-small",
                          variant: "tonal",
                          disabled: data.value.reports.page >= data.value.reports.pages,
                          onClick: _cache[7] || (_cache[7] = $event => (selectReport(null, data.value.reports.page + 1)))
                        }, {
                          default: _withCtx(() => [...(_cache[34] || (_cache[34] = [
                            _createTextVNode("下一页", -1)
                          ]))]),
                          _: 1
                        }, 8, ["disabled"])
                      ]))
                    : _createCommentVNode("", true),
                  (data.value.reports.selected)
                    ? (_openBlock(), _createElementBlock("div", _hoisted_61, [
                        _createVNode(_component_v_btn, {
                          size: "small",
                          color: "primary",
                          variant: "tonal",
                          "prepend-icon": "mdi-download",
                          loading: downloading.value,
                          onClick: downloadSelectedReport
                        }, {
                          default: _withCtx(() => [...(_cache[35] || (_cache[35] = [
                            _createTextVNode(" 下载所选 Excel ", -1)
                          ]))]),
                          _: 1
                        }, 8, ["loading"]),
                        (!confirmDelete.value)
                          ? (_openBlock(), _createBlock(_component_v_btn, {
                              key: 0,
                              size: "small",
                              color: "error",
                              variant: "text",
                              "prepend-icon": "mdi-trash-can-outline",
                              disabled: data.value.running || data.value.reports.protected,
                              onClick: _cache[8] || (_cache[8] = $event => (confirmDelete.value = true))
                            }, {
                              default: _withCtx(() => [...(_cache[36] || (_cache[36] = [
                                _createTextVNode(" 删除报表 ", -1)
                              ]))]),
                              _: 1
                            }, 8, ["disabled"]))
                          : (_openBlock(), _createElementBlock(_Fragment, { key: 1 }, [
                              _createVNode(_component_v_btn, {
                                size: "small",
                                color: "error",
                                variant: "elevated",
                                onClick: confirmCleanupReport
                              }, {
                                default: _withCtx(() => [...(_cache[37] || (_cache[37] = [
                                  _createTextVNode("确认永久删除", -1)
                                ]))]),
                                _: 1
                              }),
                              _createVNode(_component_v_btn, {
                                size: "small",
                                variant: "text",
                                onClick: _cache[9] || (_cache[9] = $event => (confirmDelete.value = false))
                              }, {
                                default: _withCtx(() => [...(_cache[38] || (_cache[38] = [
                                  _createTextVNode("取消", -1)
                                ]))]),
                                _: 1
                              })
                            ], 64)),
                        _createElementVNode("span", _hoisted_62, _toDisplayString(data.value.reports.selected), 1)
                      ]))
                    : _createCommentVNode("", true)
                ], 64))
          ])
        ]),
        _createElementVNode("div", _hoisted_63, [
          _createVNode(_component_v_btn, {
            color: "info",
            variant: "tonal",
            "prepend-icon": "mdi-refresh",
            loading: loading.value,
            onClick: fetchDashboard
          }, {
            default: _withCtx(() => [...(_cache[39] || (_cache[39] = [
              _createTextVNode(" 刷新 ", -1)
            ]))]),
            _: 1
          }, 8, ["loading"]),
          _createElementVNode("div", _hoisted_64, [
            _createVNode(_component_v_btn, {
              variant: "text",
              onClick: _cache[10] || (_cache[10] = $event => (emit('close')))
            }, {
              default: _withCtx(() => [...(_cache[40] || (_cache[40] = [
                _createTextVNode("关闭", -1)
              ]))]),
              _: 1
            }),
            _createVNode(_component_v_btn, {
              color: "primary",
              variant: "elevated",
              "prepend-icon": "mdi-cog-outline",
              onClick: _cache[11] || (_cache[11] = $event => (emit('switch')))
            }, {
              default: _withCtx(() => [...(_cache[41] || (_cache[41] = [
                _createTextVNode(" 设置 ", -1)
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
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-c4f6a5e5"]]);

export { Page as default };
