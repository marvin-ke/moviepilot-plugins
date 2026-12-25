import { onBeforeUnmount, onMounted, ref } from 'vue'

function detectHostTheme() {
  if (typeof document === 'undefined') return 'dark'
  const root = document.documentElement
  const shellTheme = root.dataset?.mpShellTheme
  if (shellTheme === 'light' || shellTheme === 'dark') return shellTheme
  if (document.body?.classList?.contains('v-theme--light') || root.classList?.contains('v-theme--light')) {
    return 'light'
  }
  if (document.body?.classList?.contains('v-theme--dark') || root.classList?.contains('v-theme--dark')) {
    return 'dark'
  }
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  }
  return 'dark'
}

function detectIsShell() {
  if (typeof document === 'undefined') return false
  const root = document.documentElement
  return Boolean(root.dataset?.mpShellPlatform || root.dataset?.mpShellSurface || root.dataset?.mpShellViewport)
}

export function useHostEnv() {
  const themeOverride = ref(null)
  const hostTheme = ref(detectHostTheme())
  const isShell = ref(detectIsShell())
  let observer = null

  function sync() {
    hostTheme.value = detectHostTheme()
    isShell.value = detectIsShell()
  }

  onMounted(() => {
    sync()
    if (typeof MutationObserver !== 'undefined' && typeof document !== 'undefined') {
      observer = new MutationObserver(sync)
      observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-mp-shell-theme', 'data-mp-shell-platform', 'data-mp-shell-surface', 'data-mp-shell-viewport'] })
      if (document.body) {
        observer.observe(document.body, { attributes: true, attributeFilter: ['class'] })
      }
    }
  })

  onBeforeUnmount(() => {
    observer?.disconnect()
    observer = null
  })

  return {
    themeOverride,
    hostTheme,
    isShell,
  }
}
