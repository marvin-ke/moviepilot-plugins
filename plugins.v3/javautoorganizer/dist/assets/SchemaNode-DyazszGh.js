import { importShared } from './__federation_fn_import-JrT3xvdd.js';
import { q as propsFactory, s as includes, t as getCurrentInstance, v as genericComponent, w as provideDefaults, x as convertToUnit, y as destructComputed, z as isCssColor, A as isParsableColor, B as parseColor, C as getForeground, g as getCurrentInstanceName, E as SUPPORTS_INTERSECTION, F as provideTheme, G as useIcon, H as flattenFragments, J as IconValue, K as makeThemeProps, u as useRtl, M as useProxiedModel, c as clamp, I as IN_BROWSER, N as EventProp, d as useLocale, O as wrapInArray, l as getUid, P as useToggleScope, Q as only, R as isOn, U as pick, V as filterInputAttrs, W as callEvent } from './icons-CGBorvmm.js';

// Utilities
// Composables
const makeComponentProps = propsFactory({
  class: [String, Array, Object],
  style: {
    type: [String, Array, Object],
    default: null
  }
}, 'component');

// Utilities
const block = ['top', 'bottom'];
const inline = ['start', 'end', 'left', 'right'];
/** Parse a raw anchor string into an object */
function parseAnchor(anchor, isRtl) {
  let [side, align] = anchor.split(' ');
  if (!align) {
    align = includes(block, side) ? 'start' : includes(inline, side) ? 'top' : 'center';
  }
  return {
    side: toPhysical(side, isRtl),
    align: toPhysical(align, isRtl)
  };
}
function toPhysical(str, isRtl) {
  if (str === 'start') return isRtl ? 'right' : 'left';
  if (str === 'end') return isRtl ? 'left' : 'right';
  return str;
}

class Box {
  constructor(_ref) {
    let {
      x,
      y,
      width,
      height
    } = _ref;
    this.x = x;
    this.y = y;
    this.width = width;
    this.height = height;
  }
  get top() {
    return this.y;
  }
  get bottom() {
    return this.y + this.height;
  }
  get left() {
    return this.x;
  }
  get right() {
    return this.x + this.width;
  }
}

// Utilities
/** @see https://stackoverflow.com/a/57876601/2074736 */
function nullifyTransforms(el) {
  const rect = el.getBoundingClientRect();
  const style = getComputedStyle(el);
  const tx = style.transform;
  if (tx) {
    let ta, sx, sy, dx, dy;
    if (tx.startsWith('matrix3d(')) {
      ta = tx.slice(9, -1).split(/, /);
      sx = +ta[0];
      sy = +ta[5];
      dx = +ta[12];
      dy = +ta[13];
    } else if (tx.startsWith('matrix(')) {
      ta = tx.slice(7, -1).split(/, /);
      sx = +ta[0];
      sy = +ta[3];
      dx = +ta[4];
      dy = +ta[5];
    } else {
      return new Box(rect);
    }
    const to = style.transformOrigin;
    const x = rect.x - dx - (1 - sx) * parseFloat(to);
    const y = rect.y - dy - (1 - sy) * parseFloat(to.slice(to.indexOf(' ') + 1));
    const w = sx ? rect.width / sx : el.offsetWidth + 1;
    const h = sy ? rect.height / sy : el.offsetHeight + 1;
    return new Box({
      x,
      y,
      width: w,
      height: h
    });
  } else {
    return new Box(rect);
  }
}
function animate(el, keyframes, options) {
  if (typeof el.animate === 'undefined') return {
    finished: Promise.resolve()
  };
  let animation;
  try {
    animation = el.animate(keyframes, options);
  } catch (err) {
    return {
      finished: Promise.resolve()
    };
  }
  if (typeof animation.finished === 'undefined') {
    animation.finished = new Promise(resolve => {
      animation.onfinish = () => {
        resolve(animation);
      };
    });
  }
  return animation;
}

const standardEasing = 'cubic-bezier(0.4, 0, 0.2, 1)';

// Utilities
function useRender(render) {
  const vm = getCurrentInstance('useRender');
  vm.render = render;
}

// Utilities
// Composables
const makeTagProps = propsFactory({
  tag: {
    type: String,
    default: 'div'
  }
}, 'tag');

// Utilities
const {h: h$1,Transition: Transition$2,TransitionGroup: TransitionGroup$1} = await importShared('vue');
const makeTransitionProps$1 = propsFactory({
  disabled: Boolean,
  group: Boolean,
  hideOnLeave: Boolean,
  leaveAbsolute: Boolean,
  mode: String,
  origin: String
}, 'transition');
function createCssTransition(name, origin, mode) {
  return genericComponent()({
    name,
    props: makeTransitionProps$1({
      mode,
      origin
    }),
    setup(props, _ref) {
      let {
        slots
      } = _ref;
      const functions = {
        onBeforeEnter(el) {
          if (props.origin) {
            el.style.transformOrigin = props.origin;
          }
        },
        onLeave(el) {
          if (props.leaveAbsolute) {
            const {
              offsetTop,
              offsetLeft,
              offsetWidth,
              offsetHeight
            } = el;
            el._transitionInitialStyles = {
              position: el.style.position,
              top: el.style.top,
              left: el.style.left,
              width: el.style.width,
              height: el.style.height
            };
            el.style.position = 'absolute';
            el.style.top = `${offsetTop}px`;
            el.style.left = `${offsetLeft}px`;
            el.style.width = `${offsetWidth}px`;
            el.style.height = `${offsetHeight}px`;
          }
          if (props.hideOnLeave) {
            el.style.setProperty('display', 'none', 'important');
          }
        },
        onAfterLeave(el) {
          if (props.leaveAbsolute && el?._transitionInitialStyles) {
            const {
              position,
              top,
              left,
              width,
              height
            } = el._transitionInitialStyles;
            delete el._transitionInitialStyles;
            el.style.position = position || '';
            el.style.top = top || '';
            el.style.left = left || '';
            el.style.width = width || '';
            el.style.height = height || '';
          }
        }
      };
      return () => {
        const tag = props.group ? TransitionGroup$1 : Transition$2;
        return h$1(tag, {
          name: props.disabled ? '' : name,
          css: !props.disabled,
          ...(props.group ? undefined : {
            mode: props.mode
          }),
          ...(props.disabled ? {} : functions)
        }, slots.default);
      };
    }
  });
}
function createJavascriptTransition(name, functions) {
  let mode = arguments.length > 2 && arguments[2] !== undefined ? arguments[2] : 'in-out';
  return genericComponent()({
    name,
    props: {
      mode: {
        type: String,
        default: mode
      },
      disabled: Boolean,
      group: Boolean
    },
    setup(props, _ref2) {
      let {
        slots
      } = _ref2;
      const tag = props.group ? TransitionGroup$1 : Transition$2;
      return () => {
        return h$1(tag, {
          name: props.disabled ? '' : name,
          css: !props.disabled,
          // mode: props.mode, // TODO: vuejs/vue-next#3104
          ...(props.disabled ? {} : functions)
        }, slots.default);
      };
    }
  });
}

// Utilities
const {camelize} = await importShared('vue');

function ExpandTransitionGenerator () {
  let expandedParentClass = arguments.length > 0 && arguments[0] !== undefined ? arguments[0] : '';
  let x = arguments.length > 1 && arguments[1] !== undefined ? arguments[1] : false;
  const sizeProperty = x ? 'width' : 'height';
  const offsetProperty = camelize(`offset-${sizeProperty}`);
  return {
    onBeforeEnter(el) {
      el._parent = el.parentNode;
      el._initialStyle = {
        transition: el.style.transition,
        overflow: el.style.overflow,
        [sizeProperty]: el.style[sizeProperty]
      };
    },
    onEnter(el) {
      const initialStyle = el._initialStyle;
      el.style.setProperty('transition', 'none', 'important');
      // Hide overflow to account for collapsed margins in the calculated height
      el.style.overflow = 'hidden';
      const offset = `${el[offsetProperty]}px`;
      el.style[sizeProperty] = '0';
      void el.offsetHeight; // force reflow

      el.style.transition = initialStyle.transition;
      if (expandedParentClass && el._parent) {
        el._parent.classList.add(expandedParentClass);
      }
      requestAnimationFrame(() => {
        el.style[sizeProperty] = offset;
      });
    },
    onAfterEnter: resetStyles,
    onEnterCancelled: resetStyles,
    onLeave(el) {
      el._initialStyle = {
        transition: '',
        overflow: el.style.overflow,
        [sizeProperty]: el.style[sizeProperty]
      };
      el.style.overflow = 'hidden';
      el.style[sizeProperty] = `${el[offsetProperty]}px`;
      void el.offsetHeight; // force reflow

      requestAnimationFrame(() => el.style[sizeProperty] = '0');
    },
    onAfterLeave,
    onLeaveCancelled: onAfterLeave
  };
  function onAfterLeave(el) {
    if (expandedParentClass && el._parent) {
      el._parent.classList.remove(expandedParentClass);
    }
    resetStyles(el);
  }
  function resetStyles(el) {
    const size = el._initialStyle[sizeProperty];
    el.style.overflow = el._initialStyle.overflow;
    if (size != null) el.style[sizeProperty] = size;
    delete el._initialStyle;
  }
}

createCssTransition('fab-transition', 'center center', 'out-in');

// Generic transitions
createCssTransition('dialog-bottom-transition');
createCssTransition('dialog-top-transition');
createCssTransition('fade-transition');
createCssTransition('scale-transition');
createCssTransition('scroll-x-transition');
createCssTransition('scroll-x-reverse-transition');
createCssTransition('scroll-y-transition');
createCssTransition('scroll-y-reverse-transition');
createCssTransition('slide-x-transition');
createCssTransition('slide-x-reverse-transition');
const VSlideYTransition = createCssTransition('slide-y-transition');
createCssTransition('slide-y-reverse-transition');

// Javascript transitions
createJavascriptTransition('expand-transition', ExpandTransitionGenerator());
const VExpandXTransition = createJavascriptTransition('expand-x-transition', ExpandTransitionGenerator('', true));

const {toRefs} = await importShared('vue');
const makeVDefaultsProviderProps = propsFactory({
  defaults: Object,
  disabled: Boolean,
  reset: [Number, String],
  root: [Boolean, String],
  scoped: Boolean
}, 'VDefaultsProvider');
const VDefaultsProvider = genericComponent(false)({
  name: 'VDefaultsProvider',
  props: makeVDefaultsProviderProps(),
  setup(props, _ref) {
    let {
      slots
    } = _ref;
    const {
      defaults,
      disabled,
      reset,
      root,
      scoped
    } = toRefs(props);
    provideDefaults(defaults, {
      reset,
      root,
      scoped,
      disabled
    });
    return () => slots.default?.();
  }
});

// Utilities
const {computed: computed$h} = await importShared('vue');
// Composables
const makeDimensionProps = propsFactory({
  height: [Number, String],
  maxHeight: [Number, String],
  maxWidth: [Number, String],
  minHeight: [Number, String],
  minWidth: [Number, String],
  width: [Number, String]
}, 'dimension');
function useDimension(props) {
  const dimensionStyles = computed$h(() => {
    const styles = {};
    const height = convertToUnit(props.height);
    const maxHeight = convertToUnit(props.maxHeight);
    const maxWidth = convertToUnit(props.maxWidth);
    const minHeight = convertToUnit(props.minHeight);
    const minWidth = convertToUnit(props.minWidth);
    const width = convertToUnit(props.width);
    if (height != null) styles.height = height;
    if (maxHeight != null) styles.maxHeight = maxHeight;
    if (maxWidth != null) styles.maxWidth = maxWidth;
    if (minHeight != null) styles.minHeight = minHeight;
    if (minWidth != null) styles.minWidth = minWidth;
    if (width != null) styles.width = width;
    return styles;
  });
  return {
    dimensionStyles
  };
}

// Utilities
const {computed: computed$g,isRef: isRef$1} = await importShared('vue');
// Composables
function useColor(colors) {
  return destructComputed(() => {
    const classes = [];
    const styles = {};
    if (colors.value.background) {
      if (isCssColor(colors.value.background)) {
        styles.backgroundColor = colors.value.background;
        if (!colors.value.text && isParsableColor(colors.value.background)) {
          const backgroundColor = parseColor(colors.value.background);
          if (backgroundColor.a == null || backgroundColor.a === 1) {
            const textColor = getForeground(backgroundColor);
            styles.color = textColor;
            styles.caretColor = textColor;
          }
        }
      } else {
        classes.push(`bg-${colors.value.background}`);
      }
    }
    if (colors.value.text) {
      if (isCssColor(colors.value.text)) {
        styles.color = colors.value.text;
        styles.caretColor = colors.value.text;
      } else {
        classes.push(`text-${colors.value.text}`);
      }
    }
    return {
      colorClasses: classes,
      colorStyles: styles
    };
  });
}
function useTextColor(props, name) {
  const colors = computed$g(() => ({
    text: isRef$1(props) ? props.value : name ? props[name] : null
  }));
  const {
    colorClasses: textColorClasses,
    colorStyles: textColorStyles
  } = useColor(colors);
  return {
    textColorClasses,
    textColorStyles
  };
}
function useBackgroundColor(props, name) {
  const colors = computed$g(() => ({
    background: isRef$1(props) ? props.value : name ? props[name] : null
  }));
  const {
    colorClasses: backgroundColorClasses,
    colorStyles: backgroundColorStyles
  } = useColor(colors);
  return {
    backgroundColorClasses,
    backgroundColorStyles
  };
}

// Utilities
const {computed: computed$f,isRef} = await importShared('vue');
// Composables
const makeRoundedProps = propsFactory({
  rounded: {
    type: [Boolean, Number, String],
    default: undefined
  },
  tile: Boolean
}, 'rounded');
function useRounded(props) {
  let name = arguments.length > 1 && arguments[1] !== undefined ? arguments[1] : getCurrentInstanceName();
  const roundedClasses = computed$f(() => {
    const rounded = isRef(props) ? props.value : props.rounded;
    const tile = isRef(props) ? props.value : props.tile;
    const classes = [];
    if (rounded === true || rounded === '') {
      classes.push(`${name}--rounded`);
    } else if (typeof rounded === 'string' || rounded === 0) {
      for (const value of String(rounded).split(' ')) {
        classes.push(`rounded-${value}`);
      }
    } else if (tile || rounded === false) {
      classes.push('rounded-0');
    }
    return classes;
  });
  return {
    roundedClasses
  };
}

// Utilities
const {h,mergeProps,Transition: Transition$1,TransitionGroup} = await importShared('vue');
const makeTransitionProps = propsFactory({
  transition: {
    type: [Boolean, String, Object],
    default: 'fade-transition',
    validator: val => val !== true
  }
}, 'transition');
const MaybeTransition = (props, _ref) => {
  let {
    slots
  } = _ref;
  const {
    transition,
    disabled,
    group,
    ...rest
  } = props;
  const {
    component = group ? TransitionGroup : Transition$1,
    ...customProps
  } = typeof transition === 'object' ? transition : {};
  return h(component, mergeProps(typeof transition === 'string' ? {
    name: disabled ? '' : transition
  } : customProps, typeof transition === 'string' ? {} : Object.fromEntries(Object.entries({
    disabled,
    group
  }).filter(_ref2 => {
    let [_, v] = _ref2;
    return v !== undefined;
  })), rest), slots);
};

// Utilities
function mounted(el, binding) {
  if (!SUPPORTS_INTERSECTION) return;
  const modifiers = binding.modifiers || {};
  const value = binding.value;
  const {
    handler,
    options
  } = typeof value === 'object' ? value : {
    handler: value,
    options: {}
  };
  const observer = new IntersectionObserver(function () {
    let entries = arguments.length > 0 && arguments[0] !== undefined ? arguments[0] : [];
    let observer = arguments.length > 1 ? arguments[1] : undefined;
    const _observe = el._observe?.[binding.instance.$.uid];
    if (!_observe) return; // Just in case, should never fire

    const isIntersecting = entries.some(entry => entry.isIntersecting);

    // If is not quiet or has already been
    // initted, invoke the user callback
    if (handler && (!modifiers.quiet || _observe.init) && (!modifiers.once || isIntersecting || _observe.init)) {
      handler(isIntersecting, entries, observer);
    }
    if (isIntersecting && modifiers.once) unmounted(el, binding);else _observe.init = true;
  }, options);
  el._observe = Object(el._observe);
  el._observe[binding.instance.$.uid] = {
    init: false,
    observer
  };
  observer.observe(el);
}
function unmounted(el, binding) {
  const observe = el._observe?.[binding.instance.$.uid];
  if (!observe) return;
  observe.observer.unobserve(el);
  delete el._observe[binding.instance.$.uid];
}
const Intersect = {
  mounted,
  unmounted
};

// Utilities
const {computed: computed$e} = await importShared('vue');
const allowedDensities = [null, 'default', 'comfortable', 'compact'];

// typeof allowedDensities[number] evalutes to any
// when generating api types for whatever reason.

// Composables
const makeDensityProps = propsFactory({
  density: {
    type: String,
    default: 'default',
    validator: v => allowedDensities.includes(v)
  }
}, 'density');
function useDensity(props) {
  let name = arguments.length > 1 && arguments[1] !== undefined ? arguments[1] : getCurrentInstanceName();
  const densityClasses = computed$e(() => {
    return `${name}--density-${props.density}`;
  });
  return {
    densityClasses
  };
}

// Utilities
const predefinedSizes = ['x-small', 'small', 'default', 'large', 'x-large'];
// Composables
const makeSizeProps = propsFactory({
  size: {
    type: [String, Number],
    default: 'default'
  }
}, 'size');
function useSize(props) {
  let name = arguments.length > 1 && arguments[1] !== undefined ? arguments[1] : getCurrentInstanceName();
  return destructComputed(() => {
    let sizeClasses;
    let sizeStyles;
    if (includes(predefinedSizes, props.size)) {
      sizeClasses = `${name}--size-${props.size}`;
    } else if (props.size) {
      sizeStyles = {
        width: convertToUnit(props.size),
        height: convertToUnit(props.size)
      };
    }
    return {
      sizeClasses,
      sizeStyles
    };
  });
}

const {createVNode:_createVNode$b} = await importShared('vue');
const {computed: computed$d,ref: ref$7,Text,toRef: toRef$2} = await importShared('vue');
const makeVIconProps = propsFactory({
  color: String,
  disabled: Boolean,
  start: Boolean,
  end: Boolean,
  icon: IconValue,
  ...makeComponentProps(),
  ...makeSizeProps(),
  ...makeTagProps({
    tag: 'i'
  }),
  ...makeThemeProps()
}, 'VIcon');
const VIcon = genericComponent()({
  name: 'VIcon',
  props: makeVIconProps(),
  setup(props, _ref) {
    let {
      attrs,
      slots
    } = _ref;
    const slotIcon = ref$7();
    const {
      themeClasses
    } = provideTheme(props);
    const {
      iconData
    } = useIcon(computed$d(() => slotIcon.value || props.icon));
    const {
      sizeClasses
    } = useSize(props);
    const {
      textColorClasses,
      textColorStyles
    } = useTextColor(toRef$2(props, 'color'));
    useRender(() => {
      const slotValue = slots.default?.();
      if (slotValue) {
        slotIcon.value = flattenFragments(slotValue).filter(node => node.type === Text && node.children && typeof node.children === 'string')[0]?.children;
      }
      const hasClick = !!(attrs.onClick || attrs.onClickOnce);
      return _createVNode$b(iconData.value.component, {
        "tag": props.tag,
        "icon": iconData.value.icon,
        "class": ['v-icon', 'notranslate', themeClasses.value, sizeClasses.value, textColorClasses.value, {
          'v-icon--clickable': hasClick,
          'v-icon--disabled': props.disabled,
          'v-icon--start': props.start,
          'v-icon--end': props.end
        }, props.class],
        "style": [!sizeClasses.value ? {
          fontSize: convertToUnit(props.size),
          height: convertToUnit(props.size),
          width: convertToUnit(props.size)
        } : undefined, textColorStyles.value, props.style],
        "role": hasClick ? 'button' : undefined,
        "aria-hidden": !hasClick,
        "tabindex": hasClick ? props.disabled ? -1 : 0 : undefined
      }, {
        default: () => [slotValue]
      });
    });
    return {};
  }
});

// Utilities
const {onBeforeUnmount: onBeforeUnmount$1,ref: ref$6,shallowRef: shallowRef$2,watch: watch$4} = await importShared('vue');
function useIntersectionObserver(callback, options) {
  const intersectionRef = ref$6();
  const isIntersecting = shallowRef$2(false);
  if (SUPPORTS_INTERSECTION) {
    const observer = new IntersectionObserver(entries => {
      isIntersecting.value = !!entries.find(entry => entry.isIntersecting);
    }, options);
    onBeforeUnmount$1(() => {
      observer.disconnect();
    });
    watch$4(intersectionRef, (newValue, oldValue) => {
      if (oldValue) {
        observer.unobserve(oldValue);
        isIntersecting.value = false;
      }
      if (newValue) observer.observe(newValue);
    }, {
      flush: 'post'
    });
  }
  return {
    intersectionRef,
    isIntersecting
  };
}

const {computed: computed$c} = await importShared('vue');
const oppositeMap = {
  center: 'center',
  top: 'bottom',
  bottom: 'top',
  left: 'right',
  right: 'left'
};
const makeLocationProps = propsFactory({
  location: String
}, 'location');
function useLocation(props) {
  let opposite = arguments.length > 1 && arguments[1] !== undefined ? arguments[1] : false;
  let offset = arguments.length > 2 ? arguments[2] : undefined;
  const {
    isRtl
  } = useRtl();
  const locationStyles = computed$c(() => {
    if (!props.location) return {};
    const {
      side,
      align
    } = parseAnchor(props.location.split(' ').length > 1 ? props.location : `${props.location} center`, isRtl.value);
    function getOffset(side) {
      return offset ? offset(side) : 0;
    }
    const styles = {};
    if (side !== 'center') {
      if (opposite) styles[oppositeMap[side]] = `calc(100% - ${getOffset(side)}px)`;else styles[side] = 0;
    }
    if (align !== 'center') {
      if (opposite) styles[oppositeMap[align]] = `calc(100% - ${getOffset(align)}px)`;else styles[align] = 0;
    } else {
      if (side === 'center') styles.top = styles.left = '50%';else {
        styles[{
          top: 'left',
          bottom: 'left',
          left: 'top',
          right: 'top'
        }[side]] = '50%';
      }
      styles.transform = {
        top: 'translateX(-50%)',
        bottom: 'translateX(-50%)',
        left: 'translateY(-50%)',
        right: 'translateY(-50%)',
        center: 'translate(-50%, -50%)'
      }[side];
    }
    return styles;
  });
  return {
    locationStyles
  };
}

const {createVNode:_createVNode$a} = await importShared('vue');
const {computed: computed$b,Transition} = await importShared('vue');
const makeVProgressLinearProps = propsFactory({
  absolute: Boolean,
  active: {
    type: Boolean,
    default: true
  },
  bgColor: String,
  bgOpacity: [Number, String],
  bufferValue: {
    type: [Number, String],
    default: 0
  },
  bufferColor: String,
  bufferOpacity: [Number, String],
  clickable: Boolean,
  color: String,
  height: {
    type: [Number, String],
    default: 4
  },
  indeterminate: Boolean,
  max: {
    type: [Number, String],
    default: 100
  },
  modelValue: {
    type: [Number, String],
    default: 0
  },
  opacity: [Number, String],
  reverse: Boolean,
  stream: Boolean,
  striped: Boolean,
  roundedBar: Boolean,
  ...makeComponentProps(),
  ...makeLocationProps({
    location: 'top'
  }),
  ...makeRoundedProps(),
  ...makeTagProps(),
  ...makeThemeProps()
}, 'VProgressLinear');
const VProgressLinear = genericComponent()({
  name: 'VProgressLinear',
  props: makeVProgressLinearProps(),
  emits: {
    'update:modelValue': value => true
  },
  setup(props, _ref) {
    let {
      slots
    } = _ref;
    const progress = useProxiedModel(props, 'modelValue');
    const {
      isRtl,
      rtlClasses
    } = useRtl();
    const {
      themeClasses
    } = provideTheme(props);
    const {
      locationStyles
    } = useLocation(props);
    const {
      textColorClasses,
      textColorStyles
    } = useTextColor(props, 'color');
    const {
      backgroundColorClasses,
      backgroundColorStyles
    } = useBackgroundColor(computed$b(() => props.bgColor || props.color));
    const {
      backgroundColorClasses: bufferColorClasses,
      backgroundColorStyles: bufferColorStyles
    } = useBackgroundColor(computed$b(() => props.bufferColor || props.bgColor || props.color));
    const {
      backgroundColorClasses: barColorClasses,
      backgroundColorStyles: barColorStyles
    } = useBackgroundColor(props, 'color');
    const {
      roundedClasses
    } = useRounded(props);
    const {
      intersectionRef,
      isIntersecting
    } = useIntersectionObserver();
    const max = computed$b(() => parseFloat(props.max));
    const height = computed$b(() => parseFloat(props.height));
    const normalizedBuffer = computed$b(() => clamp(parseFloat(props.bufferValue) / max.value * 100, 0, 100));
    const normalizedValue = computed$b(() => clamp(parseFloat(progress.value) / max.value * 100, 0, 100));
    const isReversed = computed$b(() => isRtl.value !== props.reverse);
    const transition = computed$b(() => props.indeterminate ? 'fade-transition' : 'slide-x-transition');
    const isForcedColorsModeActive = IN_BROWSER && window.matchMedia?.('(forced-colors: active)').matches;
    function handleClick(e) {
      if (!intersectionRef.value) return;
      const {
        left,
        right,
        width
      } = intersectionRef.value.getBoundingClientRect();
      const value = isReversed.value ? width - e.clientX + (right - width) : e.clientX - left;
      progress.value = Math.round(value / width * max.value);
    }
    useRender(() => _createVNode$a(props.tag, {
      "ref": intersectionRef,
      "class": ['v-progress-linear', {
        'v-progress-linear--absolute': props.absolute,
        'v-progress-linear--active': props.active && isIntersecting.value,
        'v-progress-linear--reverse': isReversed.value,
        'v-progress-linear--rounded': props.rounded,
        'v-progress-linear--rounded-bar': props.roundedBar,
        'v-progress-linear--striped': props.striped
      }, roundedClasses.value, themeClasses.value, rtlClasses.value, props.class],
      "style": [{
        bottom: props.location === 'bottom' ? 0 : undefined,
        top: props.location === 'top' ? 0 : undefined,
        height: props.active ? convertToUnit(height.value) : 0,
        '--v-progress-linear-height': convertToUnit(height.value),
        ...(props.absolute ? locationStyles.value : {})
      }, props.style],
      "role": "progressbar",
      "aria-hidden": props.active ? 'false' : 'true',
      "aria-valuemin": "0",
      "aria-valuemax": props.max,
      "aria-valuenow": props.indeterminate ? undefined : normalizedValue.value,
      "onClick": props.clickable && handleClick
    }, {
      default: () => [props.stream && _createVNode$a("div", {
        "key": "stream",
        "class": ['v-progress-linear__stream', textColorClasses.value],
        "style": {
          ...textColorStyles.value,
          [isReversed.value ? 'left' : 'right']: convertToUnit(-height.value),
          borderTop: `${convertToUnit(height.value / 2)} dotted`,
          opacity: parseFloat(props.bufferOpacity),
          top: `calc(50% - ${convertToUnit(height.value / 4)})`,
          width: convertToUnit(100 - normalizedBuffer.value, '%'),
          '--v-progress-linear-stream-to': convertToUnit(height.value * (isReversed.value ? 1 : -1))
        }
      }, null), _createVNode$a("div", {
        "class": ['v-progress-linear__background', !isForcedColorsModeActive ? backgroundColorClasses.value : undefined],
        "style": [backgroundColorStyles.value, {
          opacity: parseFloat(props.bgOpacity),
          width: props.stream ? 0 : undefined
        }]
      }, null), _createVNode$a("div", {
        "class": ['v-progress-linear__buffer', !isForcedColorsModeActive ? bufferColorClasses.value : undefined],
        "style": [bufferColorStyles.value, {
          opacity: parseFloat(props.bufferOpacity),
          width: convertToUnit(normalizedBuffer.value, '%')
        }]
      }, null), _createVNode$a(Transition, {
        "name": transition.value
      }, {
        default: () => [!props.indeterminate ? _createVNode$a("div", {
          "class": ['v-progress-linear__determinate', !isForcedColorsModeActive ? barColorClasses.value : undefined],
          "style": [barColorStyles.value, {
            width: convertToUnit(normalizedValue.value, '%')
          }]
        }, null) : _createVNode$a("div", {
          "class": "v-progress-linear__indeterminate"
        }, [['long', 'short'].map(bar => _createVNode$a("div", {
          "key": bar,
          "class": ['v-progress-linear__indeterminate', bar, !isForcedColorsModeActive ? barColorClasses.value : undefined],
          "style": barColorStyles.value
        }, null))])]
      }), slots.default && _createVNode$a("div", {
        "class": "v-progress-linear__content"
      }, [slots.default({
        value: normalizedValue.value,
        buffer: normalizedBuffer.value
      })])]
    }));
    return {};
  }
});

const {createVNode:_createVNode$9} = await importShared('vue');
const {computed: computed$a} = await importShared('vue');
// Composables
const makeLoaderProps = propsFactory({
  loading: [Boolean, String]
}, 'loader');
function useLoader(props) {
  let name = arguments.length > 1 && arguments[1] !== undefined ? arguments[1] : getCurrentInstanceName();
  const loaderClasses = computed$a(() => ({
    [`${name}--loading`]: props.loading
  }));
  return {
    loaderClasses
  };
}
function LoaderSlot(props, _ref) {
  let {
    slots
  } = _ref;
  return _createVNode$9("div", {
    "class": `${props.name}__loader`
  }, [slots.default?.({
    color: props.color,
    isActive: props.active
  }) || _createVNode$9(VProgressLinear, {
    "absolute": props.absolute,
    "active": props.active,
    "color": props.color,
    "height": "2",
    "indeterminate": true
  }, null)]);
}

const {createVNode:_createVNode$8} = await importShared('vue');
const makeVLabelProps = propsFactory({
  text: String,
  onClick: EventProp(),
  ...makeComponentProps(),
  ...makeThemeProps()
}, 'VLabel');
const VLabel = genericComponent()({
  name: 'VLabel',
  props: makeVLabelProps(),
  setup(props, _ref) {
    let {
      slots
    } = _ref;
    useRender(() => _createVNode$8("label", {
      "class": ['v-label', {
        'v-label--clickable': !!props.onClick
      }, props.class],
      "style": props.style,
      "onClick": props.onClick
    }, [props.text, slots.default?.()]));
    return {};
  }
});

const {createVNode:_createVNode$7} = await importShared('vue');
function useInputIcon(props) {
  const {
    t
  } = useLocale();
  function InputIcon(_ref) {
    let {
      name
    } = _ref;
    const localeKey = {
      prepend: 'prependAction',
      prependInner: 'prependAction',
      append: 'appendAction',
      appendInner: 'appendAction',
      clear: 'clear'
    }[name];
    const listener = props[`onClick:${name}`];
    const label = listener && localeKey ? t(`$vuetify.input.${localeKey}`, props.label ?? '') : undefined;
    return _createVNode$7(VIcon, {
      "icon": props[`${name}Icon`],
      "aria-label": label,
      "onClick": listener
    }, null);
  }
  return {
    InputIcon
  };
}

const {createVNode:_createVNode$6} = await importShared('vue');
const {computed: computed$9} = await importShared('vue');
const makeVMessagesProps = propsFactory({
  active: Boolean,
  color: String,
  messages: {
    type: [Array, String],
    default: () => []
  },
  ...makeComponentProps(),
  ...makeTransitionProps({
    transition: {
      component: VSlideYTransition,
      leaveAbsolute: true,
      group: true
    }
  })
}, 'VMessages');
const VMessages = genericComponent()({
  name: 'VMessages',
  props: makeVMessagesProps(),
  setup(props, _ref) {
    let {
      slots
    } = _ref;
    const messages = computed$9(() => wrapInArray(props.messages));
    const {
      textColorClasses,
      textColorStyles
    } = useTextColor(computed$9(() => props.color));
    useRender(() => _createVNode$6(MaybeTransition, {
      "transition": props.transition,
      "tag": "div",
      "class": ['v-messages', textColorClasses.value, props.class],
      "style": [textColorStyles.value, props.style],
      "role": "alert",
      "aria-live": "polite"
    }, {
      default: () => [props.active && messages.value.map((message, i) => _createVNode$6("div", {
        "class": "v-messages__message",
        "key": `${i}-${messages.value}`
      }, [slots.message ? slots.message({
        message
      }) : message]))]
    }));
    return {};
  }
});

const {computed: computed$8} = await importShared('vue');
// Composables
const makeFocusProps = propsFactory({
  focused: Boolean,
  'onUpdate:focused': EventProp()
}, 'focus');
function useFocus(props) {
  let name = arguments.length > 1 && arguments[1] !== undefined ? arguments[1] : getCurrentInstanceName();
  const isFocused = useProxiedModel(props, 'focused');
  const focusClasses = computed$8(() => {
    return {
      [`${name}--focused`]: isFocused.value
    };
  });
  function focus() {
    isFocused.value = true;
  }
  function blur() {
    isFocused.value = false;
  }
  return {
    focusClasses,
    isFocused,
    focus,
    blur
  };
}

const {computed: computed$7,inject,markRaw,provide,ref: ref$5,shallowRef: shallowRef$1,toRef: toRef$1,watch: watch$3} = await importShared('vue');
const FormKey = Symbol.for('vuetify:form');
function useForm() {
  return inject(FormKey, null);
}

const {computed: computed$6,nextTick: nextTick$1,onBeforeMount,onBeforeUnmount,onMounted,ref: ref$4,shallowRef,unref,watch: watch$2} = await importShared('vue');
const makeValidationProps = propsFactory({
  disabled: {
    type: Boolean,
    default: null
  },
  error: Boolean,
  errorMessages: {
    type: [Array, String],
    default: () => []
  },
  maxErrors: {
    type: [Number, String],
    default: 1
  },
  name: String,
  label: String,
  readonly: {
    type: Boolean,
    default: null
  },
  rules: {
    type: Array,
    default: () => []
  },
  modelValue: null,
  validateOn: String,
  validationValue: null,
  ...makeFocusProps()
}, 'validation');
function useValidation(props) {
  let name = arguments.length > 1 && arguments[1] !== undefined ? arguments[1] : getCurrentInstanceName();
  let id = arguments.length > 2 && arguments[2] !== undefined ? arguments[2] : getUid();
  const model = useProxiedModel(props, 'modelValue');
  const validationModel = computed$6(() => props.validationValue === undefined ? model.value : props.validationValue);
  const form = useForm();
  const internalErrorMessages = ref$4([]);
  const isPristine = shallowRef(true);
  const isDirty = computed$6(() => !!(wrapInArray(model.value === '' ? null : model.value).length || wrapInArray(validationModel.value === '' ? null : validationModel.value).length));
  const isDisabled = computed$6(() => !!(props.disabled ?? form?.isDisabled.value));
  const isReadonly = computed$6(() => !!(props.readonly ?? form?.isReadonly.value));
  const errorMessages = computed$6(() => {
    return props.errorMessages?.length ? wrapInArray(props.errorMessages).concat(internalErrorMessages.value).slice(0, Math.max(0, +props.maxErrors)) : internalErrorMessages.value;
  });
  const validateOn = computed$6(() => {
    let value = (props.validateOn ?? form?.validateOn.value) || 'input';
    if (value === 'lazy') value = 'input lazy';
    if (value === 'eager') value = 'input eager';
    const set = new Set(value?.split(' ') ?? []);
    return {
      input: set.has('input'),
      blur: set.has('blur') || set.has('input') || set.has('invalid-input'),
      invalidInput: set.has('invalid-input'),
      lazy: set.has('lazy'),
      eager: set.has('eager')
    };
  });
  const isValid = computed$6(() => {
    if (props.error || props.errorMessages?.length) return false;
    if (!props.rules.length) return true;
    if (isPristine.value) {
      return internalErrorMessages.value.length || validateOn.value.lazy ? null : true;
    } else {
      return !internalErrorMessages.value.length;
    }
  });
  const isValidating = shallowRef(false);
  const validationClasses = computed$6(() => {
    return {
      [`${name}--error`]: isValid.value === false,
      [`${name}--dirty`]: isDirty.value,
      [`${name}--disabled`]: isDisabled.value,
      [`${name}--readonly`]: isReadonly.value
    };
  });
  const vm = getCurrentInstance('validation');
  const uid = computed$6(() => props.name ?? unref(id));
  onBeforeMount(() => {
    form?.register({
      id: uid.value,
      vm,
      validate,
      reset,
      resetValidation
    });
  });
  onBeforeUnmount(() => {
    form?.unregister(uid.value);
  });
  onMounted(async () => {
    if (!validateOn.value.lazy) {
      await validate(!validateOn.value.eager);
    }
    form?.update(uid.value, isValid.value, errorMessages.value);
  });
  useToggleScope(() => validateOn.value.input || validateOn.value.invalidInput && isValid.value === false, () => {
    watch$2(validationModel, () => {
      if (validationModel.value != null) {
        validate();
      } else if (props.focused) {
        const unwatch = watch$2(() => props.focused, val => {
          if (!val) validate();
          unwatch();
        });
      }
    });
  });
  useToggleScope(() => validateOn.value.blur, () => {
    watch$2(() => props.focused, val => {
      if (!val) validate();
    });
  });
  watch$2([isValid, errorMessages], () => {
    form?.update(uid.value, isValid.value, errorMessages.value);
  });
  async function reset() {
    model.value = null;
    await nextTick$1();
    await resetValidation();
  }
  async function resetValidation() {
    isPristine.value = true;
    if (!validateOn.value.lazy) {
      await validate(!validateOn.value.eager);
    } else {
      internalErrorMessages.value = [];
    }
  }
  async function validate() {
    let silent = arguments.length > 0 && arguments[0] !== undefined ? arguments[0] : false;
    const results = [];
    isValidating.value = true;
    for (const rule of props.rules) {
      if (results.length >= +(props.maxErrors ?? 1)) {
        break;
      }
      const handler = typeof rule === 'function' ? rule : () => rule;
      const result = await handler(validationModel.value);
      if (result === true) continue;
      if (result !== false && typeof result !== 'string') {
        // eslint-disable-next-line no-console
        console.warn(`${result} is not a valid value. Rule functions must return boolean true or a string.`);
        continue;
      }
      results.push(result || '');
    }
    internalErrorMessages.value = results;
    isValidating.value = false;
    isPristine.value = silent;
    return internalErrorMessages.value;
  }
  return {
    errorMessages,
    isDirty,
    isDisabled,
    isReadonly,
    isPristine,
    isValid,
    isValidating,
    reset,
    resetValidation,
    validate,
    validationClasses
  };
}

const {resolveDirective:_resolveDirective$3,createVNode:_createVNode$5} = await importShared('vue');
const {computed: computed$5} = await importShared('vue');
const makeVInputProps = propsFactory({
  id: String,
  appendIcon: IconValue,
  centerAffix: {
    type: Boolean,
    default: true
  },
  prependIcon: IconValue,
  hideDetails: [Boolean, String],
  hideSpinButtons: Boolean,
  hint: String,
  persistentHint: Boolean,
  messages: {
    type: [Array, String],
    default: () => []
  },
  direction: {
    type: String,
    default: 'horizontal',
    validator: v => ['horizontal', 'vertical'].includes(v)
  },
  'onClick:prepend': EventProp(),
  'onClick:append': EventProp(),
  ...makeComponentProps(),
  ...makeDensityProps(),
  ...only(makeDimensionProps(), ['maxWidth', 'minWidth', 'width']),
  ...makeThemeProps(),
  ...makeValidationProps()
}, 'VInput');
const VInput = genericComponent()({
  name: 'VInput',
  props: {
    ...makeVInputProps()
  },
  emits: {
    'update:modelValue': value => true
  },
  setup(props, _ref) {
    let {
      attrs,
      slots,
      emit
    } = _ref;
    const {
      densityClasses
    } = useDensity(props);
    const {
      dimensionStyles
    } = useDimension(props);
    const {
      themeClasses
    } = provideTheme(props);
    const {
      rtlClasses
    } = useRtl();
    const {
      InputIcon
    } = useInputIcon(props);
    const uid = getUid();
    const id = computed$5(() => props.id || `input-${uid}`);
    const messagesId = computed$5(() => `${id.value}-messages`);
    const {
      errorMessages,
      isDirty,
      isDisabled,
      isReadonly,
      isPristine,
      isValid,
      isValidating,
      reset,
      resetValidation,
      validate,
      validationClasses
    } = useValidation(props, 'v-input', id);
    const slotProps = computed$5(() => ({
      id,
      messagesId,
      isDirty,
      isDisabled,
      isReadonly,
      isPristine,
      isValid,
      isValidating,
      reset,
      resetValidation,
      validate
    }));
    const messages = computed$5(() => {
      if (props.errorMessages?.length || !isPristine.value && errorMessages.value.length) {
        return errorMessages.value;
      } else if (props.hint && (props.persistentHint || props.focused)) {
        return props.hint;
      } else {
        return props.messages;
      }
    });
    useRender(() => {
      const hasPrepend = !!(slots.prepend || props.prependIcon);
      const hasAppend = !!(slots.append || props.appendIcon);
      const hasMessages = messages.value.length > 0;
      const hasDetails = !props.hideDetails || props.hideDetails === 'auto' && (hasMessages || !!slots.details);
      return _createVNode$5("div", {
        "class": ['v-input', `v-input--${props.direction}`, {
          'v-input--center-affix': props.centerAffix,
          'v-input--hide-spin-buttons': props.hideSpinButtons
        }, densityClasses.value, themeClasses.value, rtlClasses.value, validationClasses.value, props.class],
        "style": [dimensionStyles.value, props.style]
      }, [hasPrepend && _createVNode$5("div", {
        "key": "prepend",
        "class": "v-input__prepend"
      }, [slots.prepend?.(slotProps.value), props.prependIcon && _createVNode$5(InputIcon, {
        "key": "prepend-icon",
        "name": "prepend"
      }, null)]), slots.default && _createVNode$5("div", {
        "class": "v-input__control"
      }, [slots.default?.(slotProps.value)]), hasAppend && _createVNode$5("div", {
        "key": "append",
        "class": "v-input__append"
      }, [props.appendIcon && _createVNode$5(InputIcon, {
        "key": "append-icon",
        "name": "append"
      }, null), slots.append?.(slotProps.value)]), hasDetails && _createVNode$5("div", {
        "class": "v-input__details"
      }, [_createVNode$5(VMessages, {
        "id": messagesId.value,
        "active": hasMessages,
        "messages": messages.value
      }, {
        message: slots.message
      }), slots.details?.(slotProps.value)])]);
    });
    return {
      reset,
      resetValidation,
      validate,
      isValid,
      errorMessages
    };
  }
});

// Types

const Refs = Symbol('Forwarded refs');

/** Omit properties starting with P */

/** Omit keyof $props from T */

function getDescriptor(obj, key) {
  let currentObj = obj;
  while (currentObj) {
    const descriptor = Reflect.getOwnPropertyDescriptor(currentObj, key);
    if (descriptor) return descriptor;
    currentObj = Object.getPrototypeOf(currentObj);
  }
  return undefined;
}
function forwardRefs(target) {
  for (var _len = arguments.length, refs = new Array(_len > 1 ? _len - 1 : 0), _key = 1; _key < _len; _key++) {
    refs[_key - 1] = arguments[_key];
  }
  target[Refs] = refs;
  return new Proxy(target, {
    get(target, key) {
      if (Reflect.has(target, key)) {
        return Reflect.get(target, key);
      }

      // Skip internal properties
      if (typeof key === 'symbol' || key.startsWith('$') || key.startsWith('__')) return;
      for (const ref of refs) {
        if (ref.value && Reflect.has(ref.value, key)) {
          const val = Reflect.get(ref.value, key);
          return typeof val === 'function' ? val.bind(ref.value) : val;
        }
      }
    },
    has(target, key) {
      if (Reflect.has(target, key)) {
        return true;
      }

      // Skip internal properties
      if (typeof key === 'symbol' || key.startsWith('$') || key.startsWith('__')) return false;
      for (const ref of refs) {
        if (ref.value && Reflect.has(ref.value, key)) {
          return true;
        }
      }
      return false;
    },
    set(target, key, value) {
      if (Reflect.has(target, key)) {
        return Reflect.set(target, key, value);
      }

      // Skip internal properties
      if (typeof key === 'symbol' || key.startsWith('$') || key.startsWith('__')) return false;
      for (const ref of refs) {
        if (ref.value && Reflect.has(ref.value, key)) {
          return Reflect.set(ref.value, key, value);
        }
      }
      return false;
    },
    getOwnPropertyDescriptor(target, key) {
      const descriptor = Reflect.getOwnPropertyDescriptor(target, key);
      if (descriptor) return descriptor;

      // Skip internal properties
      if (typeof key === 'symbol' || key.startsWith('$') || key.startsWith('__')) return;

      // Check each ref's own properties
      for (const ref of refs) {
        if (!ref.value) continue;
        const descriptor = getDescriptor(ref.value, key) ?? ('_' in ref.value ? getDescriptor(ref.value._?.setupState, key) : undefined);
        if (descriptor) return descriptor;
      }

      // Recursive search up each ref's prototype
      for (const ref of refs) {
        const childRefs = ref.value && ref.value[Refs];
        if (!childRefs) continue;
        const queue = childRefs.slice();
        while (queue.length) {
          const ref = queue.shift();
          const descriptor = getDescriptor(ref.value, key);
          if (descriptor) return descriptor;
          const childRefs = ref.value && ref.value[Refs];
          if (childRefs) queue.push(...childRefs);
        }
      }
      return undefined;
    }
  });
}

const {withDirectives:_withDirectives$3,createVNode:_createVNode$4,vShow:_vShow$1} = await importShared('vue');
const {computed: computed$4} = await importShared('vue');
const makeVCounterProps = propsFactory({
  active: Boolean,
  disabled: Boolean,
  max: [Number, String],
  value: {
    type: [Number, String],
    default: 0
  },
  ...makeComponentProps(),
  ...makeTransitionProps({
    transition: {
      component: VSlideYTransition
    }
  })
}, 'VCounter');
const VCounter = genericComponent()({
  name: 'VCounter',
  functional: true,
  props: makeVCounterProps(),
  setup(props, _ref) {
    let {
      slots
    } = _ref;
    const counter = computed$4(() => {
      return props.max ? `${props.value} / ${props.max}` : String(props.value);
    });
    useRender(() => _createVNode$4(MaybeTransition, {
      "transition": props.transition
    }, {
      default: () => [_withDirectives$3(_createVNode$4("div", {
        "class": ['v-counter', {
          'text-error': props.max && !props.disabled && parseFloat(props.value) > parseFloat(props.max)
        }, props.class],
        "style": props.style
      }, [slots.default ? slots.default({
        counter: counter.value,
        max: props.max,
        value: props.value
      }) : counter.value]), [[_vShow$1, props.active]])]
    }));
    return {};
  }
});

const {createVNode:_createVNode$3,resolveDirective:_resolveDirective$2} = await importShared('vue');
const makeVFieldLabelProps = propsFactory({
  floating: Boolean,
  ...makeComponentProps()
}, 'VFieldLabel');
const VFieldLabel = genericComponent()({
  name: 'VFieldLabel',
  props: makeVFieldLabelProps(),
  setup(props, _ref) {
    let {
      slots
    } = _ref;
    useRender(() => _createVNode$3(VLabel, {
      "class": ['v-field-label', {
        'v-field-label--floating': props.floating
      }, props.class],
      "style": props.style,
      "aria-hidden": props.floating || undefined
    }, slots));
    return {};
  }
});

const {mergeProps:_mergeProps$2,Fragment:_Fragment$3,withDirectives:_withDirectives$2,vShow:_vShow,resolveDirective:_resolveDirective$1,createVNode:_createVNode$2} = await importShared('vue');
const {computed: computed$3,ref: ref$3,toRef,watch: watch$1} = await importShared('vue');
const allowedVariants = ['underlined', 'outlined', 'filled', 'solo', 'solo-inverted', 'solo-filled', 'plain'];
const makeVFieldProps = propsFactory({
  appendInnerIcon: IconValue,
  bgColor: String,
  clearable: Boolean,
  clearIcon: {
    type: IconValue,
    default: '$clear'
  },
  active: Boolean,
  centerAffix: {
    type: Boolean,
    default: undefined
  },
  color: String,
  baseColor: String,
  dirty: Boolean,
  disabled: {
    type: Boolean,
    default: null
  },
  error: Boolean,
  flat: Boolean,
  label: String,
  persistentClear: Boolean,
  prependInnerIcon: IconValue,
  reverse: Boolean,
  singleLine: Boolean,
  variant: {
    type: String,
    default: 'filled',
    validator: v => allowedVariants.includes(v)
  },
  'onClick:clear': EventProp(),
  'onClick:appendInner': EventProp(),
  'onClick:prependInner': EventProp(),
  ...makeComponentProps(),
  ...makeLoaderProps(),
  ...makeRoundedProps(),
  ...makeThemeProps()
}, 'VField');
const VField = genericComponent()({
  name: 'VField',
  inheritAttrs: false,
  props: {
    id: String,
    ...makeFocusProps(),
    ...makeVFieldProps()
  },
  emits: {
    'update:focused': focused => true,
    'update:modelValue': value => true
  },
  setup(props, _ref) {
    let {
      attrs,
      emit,
      slots
    } = _ref;
    const {
      themeClasses
    } = provideTheme(props);
    const {
      loaderClasses
    } = useLoader(props);
    const {
      focusClasses,
      isFocused,
      focus,
      blur
    } = useFocus(props);
    const {
      InputIcon
    } = useInputIcon(props);
    const {
      roundedClasses
    } = useRounded(props);
    const {
      rtlClasses
    } = useRtl();
    const isActive = computed$3(() => props.dirty || props.active);
    const hasLabel = computed$3(() => !props.singleLine && !!(props.label || slots.label));
    const uid = getUid();
    const id = computed$3(() => props.id || `input-${uid}`);
    const messagesId = computed$3(() => `${id.value}-messages`);
    const labelRef = ref$3();
    const floatingLabelRef = ref$3();
    const controlRef = ref$3();
    const isPlainOrUnderlined = computed$3(() => ['plain', 'underlined'].includes(props.variant));
    const {
      backgroundColorClasses,
      backgroundColorStyles
    } = useBackgroundColor(toRef(props, 'bgColor'));
    const {
      textColorClasses,
      textColorStyles
    } = useTextColor(computed$3(() => {
      return props.error || props.disabled ? undefined : isActive.value && isFocused.value ? props.color : props.baseColor;
    }));
    watch$1(isActive, val => {
      if (hasLabel.value) {
        const el = labelRef.value.$el;
        const targetEl = floatingLabelRef.value.$el;
        requestAnimationFrame(() => {
          const rect = nullifyTransforms(el);
          const targetRect = targetEl.getBoundingClientRect();
          const x = targetRect.x - rect.x;
          const y = targetRect.y - rect.y - (rect.height / 2 - targetRect.height / 2);
          const targetWidth = targetRect.width / 0.75;
          const width = Math.abs(targetWidth - rect.width) > 1 ? {
            maxWidth: convertToUnit(targetWidth)
          } : undefined;
          const style = getComputedStyle(el);
          const targetStyle = getComputedStyle(targetEl);
          const duration = parseFloat(style.transitionDuration) * 1000 || 150;
          const scale = parseFloat(targetStyle.getPropertyValue('--v-field-label-scale'));
          const color = targetStyle.getPropertyValue('color');
          el.style.visibility = 'visible';
          targetEl.style.visibility = 'hidden';
          animate(el, {
            transform: `translate(${x}px, ${y}px) scale(${scale})`,
            color,
            ...width
          }, {
            duration,
            easing: standardEasing,
            direction: val ? 'normal' : 'reverse'
          }).finished.then(() => {
            el.style.removeProperty('visibility');
            targetEl.style.removeProperty('visibility');
          });
        });
      }
    }, {
      flush: 'post'
    });
    const slotProps = computed$3(() => ({
      isActive,
      isFocused,
      controlRef,
      blur,
      focus
    }));
    function onClick(e) {
      if (e.target !== document.activeElement) {
        e.preventDefault();
      }
    }
    function onKeydownClear(e) {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault();
      e.stopPropagation();
      props['onClick:clear']?.(new MouseEvent('click'));
    }
    useRender(() => {
      const isOutlined = props.variant === 'outlined';
      const hasPrepend = !!(slots['prepend-inner'] || props.prependInnerIcon);
      const hasClear = !!(props.clearable || slots.clear);
      const hasAppend = !!(slots['append-inner'] || props.appendInnerIcon || hasClear);
      const label = () => slots.label ? slots.label({
        ...slotProps.value,
        label: props.label,
        props: {
          for: id.value
        }
      }) : props.label;
      return _createVNode$2("div", _mergeProps$2({
        "class": ['v-field', {
          'v-field--active': isActive.value,
          'v-field--appended': hasAppend,
          'v-field--center-affix': props.centerAffix ?? !isPlainOrUnderlined.value,
          'v-field--disabled': props.disabled,
          'v-field--dirty': props.dirty,
          'v-field--error': props.error,
          'v-field--flat': props.flat,
          'v-field--has-background': !!props.bgColor,
          'v-field--persistent-clear': props.persistentClear,
          'v-field--prepended': hasPrepend,
          'v-field--reverse': props.reverse,
          'v-field--single-line': props.singleLine,
          'v-field--no-label': !label(),
          [`v-field--variant-${props.variant}`]: true
        }, themeClasses.value, backgroundColorClasses.value, focusClasses.value, loaderClasses.value, roundedClasses.value, rtlClasses.value, props.class],
        "style": [backgroundColorStyles.value, props.style],
        "onClick": onClick
      }, attrs), [_createVNode$2("div", {
        "class": "v-field__overlay"
      }, null), _createVNode$2(LoaderSlot, {
        "name": "v-field",
        "active": !!props.loading,
        "color": props.error ? 'error' : typeof props.loading === 'string' ? props.loading : props.color
      }, {
        default: slots.loader
      }), hasPrepend && _createVNode$2("div", {
        "key": "prepend",
        "class": "v-field__prepend-inner"
      }, [props.prependInnerIcon && _createVNode$2(InputIcon, {
        "key": "prepend-icon",
        "name": "prependInner"
      }, null), slots['prepend-inner']?.(slotProps.value)]), _createVNode$2("div", {
        "class": "v-field__field",
        "data-no-activator": ""
      }, [['filled', 'solo', 'solo-inverted', 'solo-filled'].includes(props.variant) && hasLabel.value && _createVNode$2(VFieldLabel, {
        "key": "floating-label",
        "ref": floatingLabelRef,
        "class": [textColorClasses.value],
        "floating": true,
        "for": id.value,
        "style": textColorStyles.value
      }, {
        default: () => [label()]
      }), _createVNode$2(VFieldLabel, {
        "ref": labelRef,
        "for": id.value
      }, {
        default: () => [label()]
      }), slots.default?.({
        ...slotProps.value,
        props: {
          id: id.value,
          class: 'v-field__input',
          'aria-describedby': messagesId.value
        },
        focus,
        blur
      })]), hasClear && _createVNode$2(VExpandXTransition, {
        "key": "clear"
      }, {
        default: () => [_withDirectives$2(_createVNode$2("div", {
          "class": "v-field__clearable",
          "onMousedown": e => {
            e.preventDefault();
            e.stopPropagation();
          }
        }, [_createVNode$2(VDefaultsProvider, {
          "defaults": {
            VIcon: {
              icon: props.clearIcon
            }
          }
        }, {
          default: () => [slots.clear ? slots.clear({
            ...slotProps.value,
            props: {
              onKeydown: onKeydownClear,
              onFocus: focus,
              onBlur: blur,
              onClick: props['onClick:clear']
            }
          }) : _createVNode$2(InputIcon, {
            "name": "clear",
            "onKeydown": onKeydownClear,
            "onFocus": focus,
            "onBlur": blur
          }, null)]
        })]), [[_vShow, props.dirty]])]
      }), hasAppend && _createVNode$2("div", {
        "key": "append",
        "class": "v-field__append-inner"
      }, [slots['append-inner']?.(slotProps.value), props.appendInnerIcon && _createVNode$2(InputIcon, {
        "key": "append-icon",
        "name": "appendInner"
      }, null)]), _createVNode$2("div", {
        "class": ['v-field__outline', textColorClasses.value],
        "style": textColorStyles.value
      }, [isOutlined && _createVNode$2(_Fragment$3, null, [_createVNode$2("div", {
        "class": "v-field__outline__start"
      }, null), hasLabel.value && _createVNode$2("div", {
        "class": "v-field__outline__notch"
      }, [_createVNode$2(VFieldLabel, {
        "ref": floatingLabelRef,
        "floating": true,
        "for": id.value
      }, {
        default: () => [label()]
      })]), _createVNode$2("div", {
        "class": "v-field__outline__end"
      }, null)]), isPlainOrUnderlined.value && hasLabel.value && _createVNode$2(VFieldLabel, {
        "ref": floatingLabelRef,
        "floating": true,
        "for": id.value
      }, {
        default: () => [label()]
      })])]);
    });
    return {
      controlRef
    };
  }
});
// TODO: this is kinda slow, might be better to implicitly inherit props instead
function filterFieldProps(attrs) {
  const keys = Object.keys(VField.props).filter(k => !isOn(k) && k !== 'class' && k !== 'style');
  return pick(attrs, keys);
}

const {Fragment:_Fragment$2,withDirectives:_withDirectives$1,createVNode:_createVNode$1,mergeProps:_mergeProps$1,resolveDirective:_resolveDirective} = await importShared('vue');
const {cloneVNode,computed: computed$2,nextTick,ref: ref$2} = await importShared('vue');
const activeTypes = ['color', 'file', 'time', 'date', 'datetime-local', 'week', 'month'];
const makeVTextFieldProps = propsFactory({
  autofocus: Boolean,
  counter: [Boolean, Number, String],
  counterValue: [Number, Function],
  prefix: String,
  placeholder: String,
  persistentPlaceholder: Boolean,
  persistentCounter: Boolean,
  suffix: String,
  role: String,
  type: {
    type: String,
    default: 'text'
  },
  modelModifiers: Object,
  ...makeVInputProps(),
  ...makeVFieldProps()
}, 'VTextField');
const VTextField = genericComponent()({
  name: 'VTextField',
  directives: {
    Intersect
  },
  inheritAttrs: false,
  props: makeVTextFieldProps(),
  emits: {
    'click:control': e => true,
    'mousedown:control': e => true,
    'update:focused': focused => true,
    'update:modelValue': val => true
  },
  setup(props, _ref) {
    let {
      attrs,
      emit,
      slots
    } = _ref;
    const model = useProxiedModel(props, 'modelValue');
    const {
      isFocused,
      focus,
      blur
    } = useFocus(props);
    const counterValue = computed$2(() => {
      return typeof props.counterValue === 'function' ? props.counterValue(model.value) : typeof props.counterValue === 'number' ? props.counterValue : (model.value ?? '').toString().length;
    });
    const max = computed$2(() => {
      if (attrs.maxlength) return attrs.maxlength;
      if (!props.counter || typeof props.counter !== 'number' && typeof props.counter !== 'string') return undefined;
      return props.counter;
    });
    const isPlainOrUnderlined = computed$2(() => ['plain', 'underlined'].includes(props.variant));
    function onIntersect(isIntersecting, entries) {
      if (!props.autofocus || !isIntersecting) return;
      entries[0].target?.focus?.();
    }
    const vInputRef = ref$2();
    const vFieldRef = ref$2();
    const inputRef = ref$2();
    const isActive = computed$2(() => activeTypes.includes(props.type) || props.persistentPlaceholder || isFocused.value || props.active);
    function onFocus() {
      if (inputRef.value !== document.activeElement) {
        inputRef.value?.focus();
      }
      if (!isFocused.value) focus();
    }
    function onControlMousedown(e) {
      emit('mousedown:control', e);
      if (e.target === inputRef.value) return;
      onFocus();
      e.preventDefault();
    }
    function onControlClick(e) {
      onFocus();
      emit('click:control', e);
    }
    function onClear(e) {
      e.stopPropagation();
      onFocus();
      nextTick(() => {
        model.value = null;
        callEvent(props['onClick:clear'], e);
      });
    }
    function onInput(e) {
      const el = e.target;
      model.value = el.value;
      if (props.modelModifiers?.trim && ['text', 'search', 'password', 'tel', 'url'].includes(props.type)) {
        const caretPosition = [el.selectionStart, el.selectionEnd];
        nextTick(() => {
          el.selectionStart = caretPosition[0];
          el.selectionEnd = caretPosition[1];
        });
      }
    }
    useRender(() => {
      const hasCounter = !!(slots.counter || props.counter !== false && props.counter != null);
      const hasDetails = !!(hasCounter || slots.details);
      const [rootAttrs, inputAttrs] = filterInputAttrs(attrs);
      const {
        modelValue: _,
        ...inputProps
      } = VInput.filterProps(props);
      const fieldProps = filterFieldProps(props);
      return _createVNode$1(VInput, _mergeProps$1({
        "ref": vInputRef,
        "modelValue": model.value,
        "onUpdate:modelValue": $event => model.value = $event,
        "class": ['v-text-field', {
          'v-text-field--prefixed': props.prefix,
          'v-text-field--suffixed': props.suffix,
          'v-input--plain-underlined': isPlainOrUnderlined.value
        }, props.class],
        "style": props.style
      }, rootAttrs, inputProps, {
        "centerAffix": !isPlainOrUnderlined.value,
        "focused": isFocused.value
      }), {
        ...slots,
        default: _ref2 => {
          let {
            id,
            isDisabled,
            isDirty,
            isReadonly,
            isValid
          } = _ref2;
          return _createVNode$1(VField, _mergeProps$1({
            "ref": vFieldRef,
            "onMousedown": onControlMousedown,
            "onClick": onControlClick,
            "onClick:clear": onClear,
            "onClick:prependInner": props['onClick:prependInner'],
            "onClick:appendInner": props['onClick:appendInner'],
            "role": props.role
          }, fieldProps, {
            "id": id.value,
            "active": isActive.value || isDirty.value,
            "dirty": isDirty.value || props.dirty,
            "disabled": isDisabled.value,
            "focused": isFocused.value,
            "error": isValid.value === false
          }), {
            ...slots,
            default: _ref3 => {
              let {
                props: {
                  class: fieldClass,
                  ...slotProps
                }
              } = _ref3;
              const inputNode = _withDirectives$1(_createVNode$1("input", _mergeProps$1({
                "ref": inputRef,
                "value": model.value,
                "onInput": onInput,
                "autofocus": props.autofocus,
                "readonly": isReadonly.value,
                "disabled": isDisabled.value,
                "name": props.name,
                "placeholder": props.placeholder,
                "size": 1,
                "type": props.type,
                "onFocus": onFocus,
                "onBlur": blur
              }, slotProps, inputAttrs), null), [[_resolveDirective("intersect"), {
                handler: onIntersect
              }, null, {
                once: true
              }]]);
              return _createVNode$1(_Fragment$2, null, [props.prefix && _createVNode$1("span", {
                "class": "v-text-field__prefix"
              }, [_createVNode$1("span", {
                "class": "v-text-field__prefix__text"
              }, [props.prefix])]), slots.default ? _createVNode$1("div", {
                "class": fieldClass,
                "data-no-activator": ""
              }, [slots.default(), inputNode]) : cloneVNode(inputNode, {
                class: fieldClass
              }), props.suffix && _createVNode$1("span", {
                "class": "v-text-field__suffix"
              }, [_createVNode$1("span", {
                "class": "v-text-field__suffix__text"
              }, [props.suffix])])]);
            }
          });
        },
        details: hasDetails ? slotProps => _createVNode$1(_Fragment$2, null, [slots.details?.(slotProps), hasCounter && _createVNode$1(_Fragment$2, null, [_createVNode$1("span", null, null), _createVNode$1(VCounter, {
          "active": props.persistentCounter || isFocused.value,
          "value": counterValue.value,
          "max": max.value,
          "disabled": props.disabled
        }, slots.counter)])]) : undefined
      });
    });
    return forwardRefs({}, vInputRef, vFieldRef, inputRef);
  }
});

const _export_sfc = (sfc, props) => {
  const target = sfc.__vccOpts || sfc;
  for (const [key, val] of props) {
    target[key] = val;
  }
  return target;
};

const {resolveComponent:_resolveComponent$1,createVNode:_createVNode,toDisplayString:_toDisplayString$1,createElementVNode:_createElementVNode,openBlock:_openBlock$1,createElementBlock:_createElementBlock$1,createCommentVNode:_createCommentVNode$1,normalizeClass:_normalizeClass,renderList:_renderList$1,Fragment:_Fragment$1,vModelText:_vModelText,withDirectives:_withDirectives,createTextVNode:_createTextVNode$1,withCtx:_withCtx$1,createBlock:_createBlock$1,withModifiers:_withModifiers,Teleport:_Teleport} = await importShared('vue');


const _hoisted_1$1 = ["aria-label"];
const _hoisted_2 = { class: "jav-dir-header" };
const _hoisted_3 = { class: "jav-dir-title" };
const _hoisted_4 = {
  key: 0,
  class: "jav-dir-badge"
};
const _hoisted_5 = { class: "d-flex align-center ga-2" };
const _hoisted_6 = {
  key: 0,
  class: "jav-storage-switch"
};
const _hoisted_7 = { class: "jav-dir-toolbar" };
const _hoisted_8 = { class: "jav-dir-crumbs" };
const _hoisted_9 = ["onClick"];
const _hoisted_10 = { class: "jav-dir-list" };
const _hoisted_11 = {
  key: 0,
  class: "jav-dir-empty"
};
const _hoisted_12 = {
  key: 1,
  class: "jav-dir-empty text-error"
};
const _hoisted_13 = {
  key: 2,
  class: "jav-dir-empty"
};
const _hoisted_14 = {
  key: 3,
  class: "jav-dir-items"
};
const _hoisted_15 = ["onClick"];
const _hoisted_16 = { class: "jav-dir-name" };
const _hoisted_17 = ["onClick"];
const _hoisted_18 = { class: "jav-dir-name" };
const _hoisted_19 = { class: "jav-dir-footer" };
const _hoisted_20 = ["title"];
const _hoisted_21 = { class: "d-flex align-center ga-2" };

const {computed: computed$1,ref: ref$1,watch} = await importShared('vue');



const _sfc_main$1 = {
  __name: 'CloudDirPicker',
  props: {
  modelValue: {
    type: Boolean,
    default: false,
  },
  api: {
    type: Object,
    required: true,
  },
  storage: {
    type: String,
    default: '',
  },
  initialPath: {
    type: String,
    default: '/',
  },
  title: {
    type: String,
    default: '',
  },
  allowLocal: {
    type: Boolean,
    default: false,
  },
  includeFiles: {
    type: Boolean,
    default: false,
  },
},
  emits: ['update:modelValue', 'select'],
  setup(__props, { emit: __emit }) {

const props = __props;

const emit = __emit;

const currentPath = ref$1('/');
const activeStorage = ref$1('');
const selectedStorage = ref$1('');
const dirs = ref$1([]);
const files = ref$1([]);
const loading = ref$1(false);
const errorMsg = ref$1('');
const keyword = ref$1('');

const breadcrumbs = computed$1(() => {
  if (!currentPath.value || currentPath.value === '/') return []
  const parts = currentPath.value.split('/').filter(Boolean);
  const res = [];
  let acc = '';
  for (const part of parts) {
    acc += '/' + part;
    res.push({ name: part, path: acc });
  }
  return res
});

const filteredDirs = computed$1(() => {
  const kw = keyword.value.trim().toLowerCase();
  if (!kw) return dirs.value
  return dirs.value.filter((d) => d.name.toLowerCase().includes(kw))
});

const filteredFiles = computed$1(() => {
  const kw = keyword.value.trim().toLowerCase();
  if (!kw) return files.value
  return files.value.filter((f) => f.name.toLowerCase().includes(kw))
});

async function navigateTo(path) {
  const target = '/' + String(path || '/').replace(/^\/+|\/+$/g, '');
  const normalized = target === '/' ? '/' : target;
  currentPath.value = normalized;
  keyword.value = '';
  loading.value = true;
  errorMsg.value = '';
  try {
    const res = await props.api.get('plugin/JavAutoOrganizer/list_115_dirs', {
      params: {
        path: normalized,
        storage: selectedStorage.value || '',
        include_files: props.includeFiles ? 1 : 0,
      },
    });
    if (!res?.success) {
      throw new Error(res?.message || '读取目录失败')
    }
    if (res.storage) activeStorage.value = res.storage;
    const list = Array.isArray(res.data) ? res.data : [];
    dirs.value = list.map((p) => {
      const clean = '/' + String(p || '').replace(/^\/+|\/+$/g, '');
      const segs = clean.split('/').filter(Boolean);
      return {
        path: clean,
        name: segs[segs.length - 1] || clean,
      }
    });
    const flist = Array.isArray(res.files) ? res.files : [];
    files.value = flist.map((p) => {
      const clean = '/' + String(p || '').replace(/^\/+|\/+$/g, '');
      const segs = clean.split('/').filter(Boolean);
      return {
        path: clean,
        name: segs[segs.length - 1] || clean,
      }
    });
  } catch (err) {
    dirs.value = [];
    files.value = [];
    errorMsg.value = err?.message || '无法读取网盘目录，请检查 115 存储配置或登录状态';
  } finally {
    loading.value = false;
  }
}

function selectPath(path) {
  emit('select', path);
  emit('update:modelValue', false);
}

function close() {
  emit('update:modelValue', false);
}

function switchStorage(nextStorage) {
  selectedStorage.value = nextStorage || '';
  void navigateTo('/');
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      selectedStorage.value = props.storage && props.storage !== 'local' ? props.storage : '';
      const init = String(props.initialPath || '/').split(/[\n,]/)[0].trim();
      const startPath = init.startsWith('/') && !init.includes('{') ? init : '/';
      void navigateTo(startPath);
    }
  },
);

return (_ctx, _cache) => {
  const _component_v_icon = _resolveComponent$1("v-icon");
  const _component_v_btn = _resolveComponent$1("v-btn");
  const _component_v_progress_circular = _resolveComponent$1("v-progress-circular");

  return (_openBlock$1(), _createBlock$1(_Teleport, { to: "body" }, [
    (__props.modelValue)
      ? (_openBlock$1(), _createElementBlock$1("div", {
          key: 0,
          class: "jav-dir-backdrop",
          onClick: _withModifiers(close, ["self"])
        }, [
          _createElementVNode("div", {
            class: "jav-dir-dialog",
            role: "dialog",
            "aria-modal": "true",
            "aria-label": __props.title || '选择网盘目录'
          }, [
            _createElementVNode("div", _hoisted_2, [
              _createElementVNode("div", _hoisted_3, [
                _createVNode(_component_v_icon, {
                  icon: "mdi-folder-network-outline",
                  size: "20",
                  color: "primary"
                }),
                _createElementVNode("span", null, _toDisplayString$1(__props.title || '选择网盘目录'), 1),
                (activeStorage.value)
                  ? (_openBlock$1(), _createElementBlock$1("span", _hoisted_4, _toDisplayString$1(activeStorage.value), 1))
                  : _createCommentVNode$1("", true)
              ]),
              _createElementVNode("div", _hoisted_5, [
                (__props.allowLocal)
                  ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_6, [
                      _createElementVNode("button", {
                        type: "button",
                        class: _normalizeClass(["jav-storage-btn", { 'is-active': selectedStorage.value !== 'local' }]),
                        onClick: _cache[0] || (_cache[0] = $event => (switchStorage(props.storage || '')))
                      }, " 115网盘 ", 2),
                      _createElementVNode("button", {
                        type: "button",
                        class: _normalizeClass(["jav-storage-btn", { 'is-active': selectedStorage.value === 'local' }]),
                        onClick: _cache[1] || (_cache[1] = $event => (switchStorage('local')))
                      }, " 本地存储 ", 2)
                    ]))
                  : _createCommentVNode$1("", true),
                _createVNode(_component_v_btn, {
                  icon: "mdi-close",
                  size: "small",
                  variant: "text",
                  onClick: close
                })
              ])
            ]),
            _createElementVNode("div", _hoisted_7, [
              _createElementVNode("div", _hoisted_8, [
                _createElementVNode("button", {
                  type: "button",
                  class: _normalizeClass(["jav-crumb", { 'is-current': currentPath.value === '/' }]),
                  onClick: _cache[2] || (_cache[2] = $event => (navigateTo('/')))
                }, [
                  _createVNode(_component_v_icon, {
                    icon: "mdi-home-outline",
                    size: "15"
                  }),
                  _cache[5] || (_cache[5] = _createElementVNode("span", null, "根目录", -1))
                ], 2),
                (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(breadcrumbs.value, (seg, idx) => {
                  return (_openBlock$1(), _createElementBlock$1(_Fragment$1, {
                    key: seg.path
                  }, [
                    _cache[6] || (_cache[6] = _createElementVNode("span", { class: "jav-crumb-sep" }, "/", -1)),
                    _createElementVNode("button", {
                      type: "button",
                      class: _normalizeClass(["jav-crumb", { 'is-current': idx === breadcrumbs.value.length - 1 }]),
                      onClick: $event => (navigateTo(seg.path))
                    }, _toDisplayString$1(seg.name), 11, _hoisted_9)
                  ], 64))
                }), 128))
              ]),
              _withDirectives(_createElementVNode("input", {
                "onUpdate:modelValue": _cache[3] || (_cache[3] = $event => ((keyword).value = $event)),
                type: "text",
                class: "jav-dir-search",
                placeholder: "筛选当前目录..."
              }, null, 512), [
                [_vModelText, keyword.value]
              ])
            ]),
            _createElementVNode("div", _hoisted_10, [
              (loading.value)
                ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_11, [
                    _createVNode(_component_v_progress_circular, {
                      indeterminate: "",
                      color: "primary",
                      size: "22",
                      class: "me-2"
                    }),
                    _createElementVNode("span", null, "正在读取 " + _toDisplayString$1(currentPath.value) + " ...", 1)
                  ]))
                : (errorMsg.value)
                  ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_12, _toDisplayString$1(errorMsg.value), 1))
                  : (!filteredDirs.value.length && !filteredFiles.value.length)
                    ? (_openBlock$1(), _createElementBlock$1("div", _hoisted_13, _toDisplayString$1(dirs.value.length || files.value.length ? '没有匹配筛选关键词的内容' : '此目录下暂无子文件夹'), 1))
                    : (_openBlock$1(), _createElementBlock$1("div", _hoisted_14, [
                        (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(filteredDirs.value, (dir) => {
                          return (_openBlock$1(), _createElementBlock$1("div", {
                            key: dir.path,
                            class: "jav-dir-row"
                          }, [
                            _createElementVNode("button", {
                              type: "button",
                              class: "jav-dir-enter",
                              onClick: $event => (navigateTo(dir.path))
                            }, [
                              _createVNode(_component_v_icon, {
                                icon: "mdi-folder",
                                size: "18",
                                color: "amber",
                                class: "flex-shrink-0"
                              }),
                              _createElementVNode("span", _hoisted_16, _toDisplayString$1(dir.name), 1),
                              _createVNode(_component_v_icon, {
                                icon: "mdi-chevron-right",
                                size: "16",
                                class: "jav-dir-arrow"
                              })
                            ], 8, _hoisted_15),
                            (!__props.includeFiles)
                              ? (_openBlock$1(), _createBlock$1(_component_v_btn, {
                                  key: 0,
                                  size: "x-small",
                                  color: "primary",
                                  variant: "tonal",
                                  onClick: $event => (selectPath(dir.path))
                                }, {
                                  default: _withCtx$1(() => [...(_cache[7] || (_cache[7] = [
                                    _createTextVNode$1(" 选择 ", -1)
                                  ]))]),
                                  _: 1
                                }, 8, ["onClick"]))
                              : _createCommentVNode$1("", true)
                          ]))
                        }), 128)),
                        (_openBlock$1(true), _createElementBlock$1(_Fragment$1, null, _renderList$1(filteredFiles.value, (file) => {
                          return (_openBlock$1(), _createElementBlock$1("div", {
                            key: file.path,
                            class: "jav-dir-row"
                          }, [
                            _createElementVNode("button", {
                              type: "button",
                              class: "jav-dir-enter",
                              onClick: $event => (selectPath(file.path))
                            }, [
                              _createVNode(_component_v_icon, {
                                icon: file.name.toLowerCase().endsWith('.zip') ? 'mdi-zip-box-outline' : 'mdi-file-document-outline',
                                size: "18",
                                color: "info",
                                class: "flex-shrink-0"
                              }, null, 8, ["icon"]),
                              _createElementVNode("span", _hoisted_18, _toDisplayString$1(file.name), 1)
                            ], 8, _hoisted_17),
                            _createVNode(_component_v_btn, {
                              size: "x-small",
                              color: "primary",
                              variant: "tonal",
                              onClick: $event => (selectPath(file.path))
                            }, {
                              default: _withCtx$1(() => [...(_cache[8] || (_cache[8] = [
                                _createTextVNode$1(" 选择文件 ", -1)
                              ]))]),
                              _: 1
                            }, 8, ["onClick"])
                          ]))
                        }), 128))
                      ]))
            ]),
            _createElementVNode("div", _hoisted_19, [
              _createElementVNode("div", {
                class: "jav-dir-curpath",
                title: currentPath.value
              }, [
                _cache[9] || (_cache[9] = _createTextVNode$1(" 当前：", -1)),
                _createElementVNode("code", null, _toDisplayString$1(currentPath.value), 1)
              ], 8, _hoisted_20),
              _createElementVNode("div", _hoisted_21, [
                _createVNode(_component_v_btn, {
                  size: "small",
                  variant: "text",
                  onClick: close
                }, {
                  default: _withCtx$1(() => [...(_cache[10] || (_cache[10] = [
                    _createTextVNode$1("取消", -1)
                  ]))]),
                  _: 1
                }),
                _createVNode(_component_v_btn, {
                  size: "small",
                  color: "primary",
                  variant: "elevated",
                  "prepend-icon": "mdi-check",
                  onClick: _cache[4] || (_cache[4] = $event => (selectPath(currentPath.value)))
                }, {
                  default: _withCtx$1(() => [...(_cache[11] || (_cache[11] = [
                    _createTextVNode$1(" 选择当前目录 ", -1)
                  ]))]),
                  _: 1
                })
              ])
            ])
          ], 8, _hoisted_1$1)
        ]))
      : _createCommentVNode$1("", true)
  ]))
}
}

};
const CloudDirPicker = /*#__PURE__*/_export_sfc(_sfc_main$1, [['__scopeId',"data-v-a551cf1f"]]);

const {openBlock:_openBlock,createElementBlock:_createElementBlock,createCommentVNode:_createCommentVNode,toDisplayString:_toDisplayString,createTextVNode:_createTextVNode,Fragment:_Fragment,renderList:_renderList,resolveComponent:_resolveComponent,createBlock:_createBlock,resolveDynamicComponent:_resolveDynamicComponent,toHandlers:_toHandlers,mergeProps:_mergeProps,withCtx:_withCtx} = await importShared('vue');


const _hoisted_1 = {
  key: 0,
  class: "jav-help-badge",
  "aria-label": "说明"
};

const {computed,ref,resolveDynamicComponent} = await importShared('vue');


const _sfc_main = {
  __name: 'SchemaNode',
  props: {
  node: {
    type: Object,
    required: true,
  },
  form: {
    type: Object,
    default: () => ({}),
  },
  api: {
    type: Object,
    default: null,
  },
},
  setup(__props) {

const HTML_TAGS = new Set(['div', 'span', 'p', 'a', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'ul', 'li', 'strong', 'small', 'code', 'br', 'hr', 'img']);
const CLOUD_DIR_MODELS = new Set([
  'target_115_root',
  'dup_move_dir',
  'cloud115_watch_dirs',
  'batch_offline_target_dir',
  'batch_offline_file',
  'clean_junk_dir',
  'manual_rescrape_dir',
]);

function evalTemplate(value, model) {
  if (typeof value !== 'string' || !value.includes('{{')) return value
  const trimmed = value.trim();
  if (trimmed.startsWith('{{') && trimmed.endsWith('}}') && trimmed.indexOf('{{', 2) === -1) {
    const expr = trimmed.slice(2, -2).trim();
    try {
      const fn = new Function('model', `return (${expr})`);
      const out = fn(model);
      return out === undefined ? '' : out
    } catch {
      return value
    }
  }
  return value.replace(/\{\{([\s\S]+?)\}\}/g, (match, expr) => {
    try {
      const fn = new Function('model', `return (${expr})`);
      const out = fn(model);
      return out === undefined || out === null ? '' : String(out)
    } catch {
      return match
    }
  })
}

const props = __props;

const dirPickerOpen = ref(false);
const compName = computed(() => String(props.node?.component || 'div'));
const isTooltipComponent = computed(() => compName.value === 'VTooltip');
const isHelpIcon = computed(
  () => compName.value === 'VIcon' && props.node?.props?.icon === 'mdi-help-circle-outline',
);
const resolvedText = computed(() => evalTemplate(props.node?.text, props.form));
const modelKey = computed(() => props.node?.props?.model || '');
const isCloudDirField = computed(() => Boolean(props.api && CLOUD_DIR_MODELS.has(modelKey.value)));

const resolvedComponent = computed(() => {
  const name = compName.value;
  if (HTML_TAGS.has(name)) return name
  const hostComp = resolveDynamicComponent(name);
  if (hostComp && typeof hostComp !== 'string') return hostComp
  if (name === 'VPathField') return VTextField
  return name
});

const boundProps = computed(() => {
  const raw = { ...(props.node?.props || {}) };
  delete raw.model;

  for (const [k, v] of Object.entries(raw)) {
    if (k === 'onClick' && typeof v === 'string' && v.trim()) {
      const expr = v.trim();
      raw.onClick = () => {
        try {
          const fn = new Function('model', `const _cb = (${expr}); return typeof _cb === 'function' ? _cb() : undefined;`);
          fn(props.form);
        } catch {
          // ignore
        }
      };
      continue
    }
    if (k === 'onUpdate:modelValue' && typeof v === 'string' && v.trim()) {
      const expr = v.trim();
      raw['onUpdate:modelValue'] = (val) => {
        try {
          const fn = new Function('model', 'val', `const _cb = (${expr}); return typeof _cb === 'function' ? _cb(val) : undefined;`);
          fn(props.form, val);
        } catch {
          // ignore
        }
      };
      continue
    }
    if (typeof v === 'string' && v.includes('{{')) {
      raw[k] = evalTemplate(v, props.form);
    }
  }

  if (compName.value === 'VSwitch') {
    raw.color = '#3b82f6';
  }

  if (compName.value === 'VImg') {
    if (raw.aspectRatio === '2/3') raw.aspectRatio = 2 / 3;
    if (!raw.width) raw.width = '100%';
    if (!raw.minHeight) raw.minHeight = 120;
  }

  if (compName.value === 'VPathField') {
    const hostComp = resolveDynamicComponent('VPathField');
    if (!hostComp || typeof hostComp === 'string') {
      if (!raw.prependInnerIcon && !raw.appendInnerIcon) {
        raw.prependInnerIcon = 'mdi-folder-outline';
      }
    }
  }

  if (isCloudDirField.value && !raw.appendInnerIcon) {
    raw.appendInnerIcon = 'mdi-folder-search-outline';
  }

  if (compName.value === 'VSelect' || compName.value === 'VCombobox') {
    raw.menuProps = { zIndex: 9999, ...(raw.menuProps || {}) };
  }

  if (isTooltipComponent.value) {
    if (raw.zIndex === undefined) raw.zIndex = 9999;
    raw.contentClass = 'jav-help-tooltip';
    delete raw.text;
  }

  if (modelKey.value) {
    raw.modelValue = props.form[modelKey.value];
  }
  return raw
});

const modelEvents = computed(() => {
  const events = {};
  const key = modelKey.value;
  if (key) {
    events['update:modelValue'] = (val) => {
      props.form[key] = val;
    };
  }
  if (isCloudDirField.value) {
    events['click:appendInner'] = (e) => {
      e?.stopPropagation?.();
      dirPickerOpen.value = true;
    };
  }
  return events
});

function onDirSelected(path) {
  const key = modelKey.value;
  if (!key) return
  props.form[key] = path;
}

return (_ctx, _cache) => {
  const _component_SchemaNode = _resolveComponent("SchemaNode", true);

  return (_openBlock(), _createElementBlock(_Fragment, null, [
    (isHelpIcon.value)
      ? (_openBlock(), _createElementBlock("span", _hoisted_1, "?"))
      : (_openBlock(), _createBlock(_resolveDynamicComponent(resolvedComponent.value), _mergeProps({ key: 1 }, boundProps.value, _toHandlers(modelEvents.value)), {
          default: _withCtx(() => [
            (resolvedText.value)
              ? (_openBlock(), _createElementBlock(_Fragment, { key: 0 }, [
                  _createTextVNode(_toDisplayString(resolvedText.value), 1)
                ], 64))
              : _createCommentVNode("", true),
            (Array.isArray(__props.node.content))
              ? (_openBlock(true), _createElementBlock(_Fragment, { key: 1 }, _renderList(__props.node.content, (child, idx) => {
                  return (_openBlock(), _createBlock(_component_SchemaNode, {
                    key: idx,
                    node: child,
                    form: __props.form,
                    api: __props.api
                  }, null, 8, ["node", "form", "api"]))
                }), 128))
              : _createCommentVNode("", true)
          ]),
          _: 1
        }, 16)),
    (isCloudDirField.value && __props.api)
      ? (_openBlock(), _createBlock(CloudDirPicker, {
          key: 2,
          modelValue: dirPickerOpen.value,
          "onUpdate:modelValue": _cache[0] || (_cache[0] = $event => ((dirPickerOpen).value = $event)),
          api: __props.api,
          storage: modelKey.value === 'batch_offline_file' ? 'local' : String(__props.form.cloud115_storage || __props.form.target_storage || ''),
          "initial-path": String(__props.form[modelKey.value] || '/'),
          title: String(__props.node?.props?.label || '选择网盘目录'),
          "allow-local": modelKey.value === 'manual_rescrape_dir' || modelKey.value === 'dup_move_dir' || modelKey.value === 'batch_offline_file',
          "include-files": modelKey.value === 'batch_offline_file',
          onSelect: onDirSelected
        }, null, 8, ["modelValue", "api", "storage", "initial-path", "title", "allow-local", "include-files"]))
      : _createCommentVNode("", true)
  ], 64))
}
}

};

export { _export_sfc as _, _sfc_main as a };
