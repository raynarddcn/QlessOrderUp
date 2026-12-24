import { createPinia } from 'pinia'
import { createApp } from 'vue'

import App from './App.vue'
import { router } from './router'
import { useI18nStore } from './stores/i18n'
import './style.css'

// The string catalogue is fetched before the app is mounted, so the first
// paint is already in the right language and nothing flashes.
async function start(): Promise<void> {
  const app = createApp(App)
  const pinia = createPinia()
  app.use(pinia)
  app.use(router)

  const i18n = useI18nStore(pinia)
  try {
    await i18n.load(i18n.lang)
  } catch {
    // The shell still renders with the small fallback set.
  }

  app.mount('#app')
}

void start()
