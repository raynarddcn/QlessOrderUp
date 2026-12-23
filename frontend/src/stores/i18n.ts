import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { api } from '@/api/client'

export type Lang = 'en' | 'zh_TW'

const FALLBACK: Record<string, string> = {
  'app.name': 'OrderUp',
  'app.tagline': 'Order food ahead, skip the queue.',
  'common.loading': 'Loading...',
  'common.error': 'Something went wrong.',
  'common.language': 'Language',
  'nav.home': 'Home',
  'nav.canteens': 'Canteens',
  'nav.orders': 'My Orders',
  'nav.cart': 'Cart',
  'nav.vendor': 'Vendor',
  'nav.admin': 'Admin',
  'nav.signIn': 'Sign in',
  'nav.signOut': 'Sign out',
}

/**
 * UI strings come from the backend rather than from an i18n package, which
 * keeps the JavaScript payload small (the repository has to stay above 50%
 * Python by byte count).
 */
export const useI18nStore = defineStore('i18n', () => {
  const lang = ref<Lang>((localStorage.getItem('orderup.lang') as Lang) || 'en')
  const strings = ref<Record<string, string>>({ ...FALLBACK })

  const t = (key: string, params?: Record<string, string | number>): string => {
    let value = strings.value[key] ?? FALLBACK[key] ?? key
    if (params) {
      for (const [name, replacement] of Object.entries(params)) {
        value = value.replace(`{${name}}`, String(replacement))
      }
    }
    return value
  }

  async function load(language: Lang): Promise<void> {
    const bundle = await api.get<Record<string, string>>(`/api/i18n/${language}`)
    strings.value = { ...FALLBACK, ...bundle }
  }

  async function setLang(next: Lang): Promise<void> {
    lang.value = next
    localStorage.setItem('orderup.lang', next)
    document.documentElement.lang = next
    await load(next)
  }

  const isZh = computed(() => lang.value === 'zh_TW')

  /** Pick the right language out of a bilingual record. */
  function pick(nameEn: string, nameZh: string): string {
    return lang.value === 'zh_TW' ? nameZh : nameEn
  }

  return { lang, strings, t, pick, load, setLang, isZh }
})
