<script setup lang="ts">
import { onMounted } from 'vue'
import { RouterView } from 'vue-router'

import { useI18nStore } from '@/stores/i18n'
import { useRealtimeStore } from '@/stores/realtime'
import { useSessionStore } from '@/stores/session'

const i18n = useI18nStore()
const session = useSessionStore()
const realtime = useRealtimeStore()

onMounted(async () => {
  await i18n.load(i18n.lang)
  await session.loadConfig()
  await session.loadUser()
  realtime.connect()
})
</script>

<template>
  <div class="min-h-screen">
    <header class="sticky top-0 z-10 border-b border-slate-200 bg-white/90 backdrop-blur">
      <div class="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
        <RouterLink to="/" class="text-lg font-semibold tracking-tight text-teal-700">
          {{ i18n.t('app.name') }}
        </RouterLink>

        <nav class="flex items-center gap-3 text-sm">
          <span
            class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium"
            :class="realtime.connected ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-200 text-slate-500'"
          >
            <span class="size-1.5 rounded-full bg-current" />
            {{ realtime.connected ? 'live' : 'offline' }}
          </span>

          <button
            class="rounded-lg border border-slate-300 px-2.5 py-1 font-medium hover:bg-slate-50"
            @click="i18n.setLang(i18n.isZh ? 'en' : 'zh_TW')"
          >
            {{ i18n.isZh ? 'EN' : '中文' }}
          </button>
        </nav>
      </div>
    </header>

    <main class="mx-auto max-w-5xl px-4 py-6">
      <RouterView />
    </main>
  </div>
</template>
