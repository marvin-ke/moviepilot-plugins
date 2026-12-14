import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { _ as _export_sfc, a as _sfc_main$1 } from './_plugin-vue_export-helper-BOwvKhTJ.js';

const {resolveComponent:_resolveComponent,createVNode:_createVNode,createElementVNode:_createElementVNode,openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,withCtx:_withCtx,createBlock:_createBlock,renderList:_renderList,Fragment:_Fragment} = await importShared('vue');


const _hoisted_1 = { class: "jav-page-shell" };
const _hoisted_2 = {
  key: 0,
  class: "d-flex align-center justify-center py-12"
};
const _hoisted_3 = { key: 2 };
const _hoisted_4 = { class: "jav-page-footer" };
const _hoisted_5 = { class: "d-flex align-center ga-3" };

const {onMounted,reactive,ref} = await importShared('vue');


const _sfc_main = {
  __name: 'Page',
  props: {
  api: {
    type: Object,
    required: true,
  },
},
  emits: ['close', 'switch'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const loading = ref(true);
const loadError = ref('');
const pageNodes = ref([]);
const dummyForm = reactive({});

async function fetchPage() {
  loading.value = true;
  loadError.value = '';
  try {
    const res = await props.api.get('plugin/JavAutoOrganizer/page_schema');
    if (!res?.success) {
      throw new Error(res?.message || '读取统计页面失败')
    }
    pageNodes.value = Array.isArray(res.content) ? res.content : [];
  } catch (err) {
    loadError.value = err?.message || '加载数据页面失败，请检查日志。';
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void fetchPage();
});

return (_ctx, _cache) => {
  const _component_v_progress_circular = _resolveComponent("v-progress-circular");
  const _component_v_alert = _resolveComponent("v-alert");
  const _component_v_btn = _resolveComponent("v-btn");

  return (_openBlock(), _createElementBlock("div", _hoisted_1, [
    (loading.value)
      ? (_openBlock(), _createElementBlock("div", _hoisted_2, [
          _createVNode(_component_v_progress_circular, {
            indeterminate: "",
            color: "primary",
            size: "28",
            class: "me-3"
          }),
          _cache[2] || (_cache[2] = _createElementVNode("span", { class: "text-body-2 text-medium-emphasis" }, "正在读取统计与整理记录…", -1))
        ]))
      : (loadError.value)
        ? (_openBlock(), _createBlock(_component_v_alert, {
            key: 1,
            type: "error",
            variant: "tonal",
            class: "mb-4"
          }, {
            default: _withCtx(() => [
              _createTextVNode(_toDisplayString(loadError.value), 1)
            ]),
            _: 1
          }))
        : (_openBlock(), _createElementBlock("div", _hoisted_3, [
            (_openBlock(true), _createElementBlock(_Fragment, null, _renderList(pageNodes.value, (node, idx) => {
              return (_openBlock(), _createBlock(_sfc_main$1, {
                key: idx,
                node: node,
                form: dummyForm
              }, null, 8, ["node", "form"]))
            }), 128))
          ])),
    _createElementVNode("div", _hoisted_4, [
      _createVNode(_component_v_btn, {
        variant: "tonal",
        "prepend-icon": "mdi-refresh",
        loading: loading.value,
        onClick: fetchPage
      }, {
        default: _withCtx(() => [...(_cache[3] || (_cache[3] = [
          _createTextVNode(" 刷新 ", -1)
        ]))]),
        _: 1
      }, 8, ["loading"]),
      _createElementVNode("div", _hoisted_5, [
        _createVNode(_component_v_btn, {
          color: "primary",
          variant: "tonal",
          "prepend-icon": "mdi-cog-outline",
          onClick: _cache[0] || (_cache[0] = $event => (emit('switch')))
        }, {
          default: _withCtx(() => [...(_cache[4] || (_cache[4] = [
            _createTextVNode(" 设置 ", -1)
          ]))]),
          _: 1
        }),
        _createVNode(_component_v_btn, {
          variant: "text",
          onClick: _cache[1] || (_cache[1] = $event => (emit('close')))
        }, {
          default: _withCtx(() => [...(_cache[5] || (_cache[5] = [
            _createTextVNode(" 关闭 ", -1)
          ]))]),
          _: 1
        })
      ])
    ])
  ]))
}
}

};
const Page = /*#__PURE__*/_export_sfc(_sfc_main, [['__scopeId',"data-v-b6a59ae4"]]);

export { Page as default };
