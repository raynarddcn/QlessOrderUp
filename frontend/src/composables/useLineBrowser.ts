import { computed } from 'vue'

/**
 * LINE's in-app browser cannot sign in with Google, so a link that is
 * shared into LINE has to ask it to open in the real browser instead.
 *
 * The trick is the `openExternalBrowser=1` parameter: LINE reads it and
 * hands the page to the system browser.
 */
export function useLineBrowser() {
  const agent = typeof navigator === 'undefined' ? '' : navigator.userAgent

  /** Whether the page is running inside LINE. */
  const isLine = computed(() => /Line\//i.test(agent))

  /** The same address, with the parameter LINE needs. */
  function externalUrl(path: string): string {
    const url = new URL(path, window.location.origin)
    url.searchParams.set('openExternalBrowser', '1')
    return url.toString()
  }

  return { isLine, externalUrl }
}
