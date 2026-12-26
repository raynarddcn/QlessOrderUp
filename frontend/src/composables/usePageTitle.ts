import { ref } from 'vue'

/**
 * The title in the top bar.
 *
 * A page can name it itself -- the vendor pages name the **canteen**
 * instead of the screen. It is a plain reactive value rather than
 * `route.meta`, because the route's meta object is not reactive in Vue
 * Router and the bar would not follow the change.
 */
const pageTitle = ref('')

export function usePageTitle() {
  function setTitle(value: string): void {
    pageTitle.value = value
  }

  function clearTitle(): void {
    pageTitle.value = ''
  }

  return { pageTitle, setTitle, clearTitle }
}
