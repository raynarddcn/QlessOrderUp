<script setup lang="ts">
import { computed, onMounted, onUnmounted } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'

import { useCatalogStore } from '@/stores/catalog'
import { useI18nStore } from '@/stores/i18n'
import { useRealtimeStore } from '@/stores/realtime'
import { useSessionStore } from '@/stores/session'

const i18n = useI18nStore()
const session = useSessionStore()
const realtime = useRealtimeStore()
const catalog = useCatalogStore()
const router = useRouter()

const homeFor = computed(() => {
  switch (session.user?.role) {
    case 'admin':
      return '/admin'
    case 'vendor':
      return '/vendor'
    default:
      return '/'
  }
})

async function signOut(): Promise<void> {
  await session.signOut()
  await router.push('/signin')
}

// A vendor changes the menu; the customer view has to follow along.
let stopListening: (() => void) | null = null

onMounted(async () => {
  await i18n.load(i18n.lang)
  await session.loadConfig()
  await session.loadUser()
  realtime.connect()

  stopListening = realtime.on((payload) => {
    if (payload.event === 'menu.updated') void catalog.refresh()
  })
})

onUnmounted(() => stopListening?.())
</script>

<template>
  <div class="min-h-screen">
    <header class="sticky top-0 z-10 border-b border-slate-200 bg-white/90 backdrop-blur">
      <div class="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-3">
        <RouterLink :to="homeFor" class="text-lg font-semibold tracking-tight text-teal-700">
          {{ i18n.t('app.name') }}
        </RouterLink>

        <nav class="flex items-center gap-3 text-sm">
          <RouterLink to="/" class="hidden text-slate-600 hover:text-teal-700 sm:inline">
            {{ i18n.t('nav.canteens') }}
          </RouterLink>
          <RouterLink
            v-if="session.user?.role === 'vendor'"
            to="/vendor"
            class="hidden text-slate-600 hover:text-teal-700 sm:inline"
          >
            {{ i18n.t('vendor.menu') }}
          </RouterLink>
          <RouterLink
            v-if="session.user?.role === 'admin'"
            to="/admin"
            class="hidden text-slate-600 hover:text-teal-700 sm:inline"
          >
            {{ i18n.t('nav.admin') }}
          </RouterLink>

          <span
            class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium"
            :class="realtime.connected ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-200 text-slate-500'"
            :title="realtime.connected ? 'Live updates connected' : 'Live updates disconnected'"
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

          <template v-if="session.user">
            <span class="hidden text-slate-500 sm:inline">{{ session.user.email }}</span>
            <span class="rounded-full bg-teal-50 px-2 py-0.5 text-xs font-medium text-teal-700">
              {{ session.user.role }}
            </span>
            <button
              class="rounded-lg border border-slate-300 px-2.5 py-1 font-medium hover:bg-slate-50"
              @click="signOut"
            >
              {{ i18n.t('nav.signOut') }}
            </button>
          </template>
          <RouterLink
            v-else
            to="/signin"
            class="rounded-lg bg-teal-700 px-3 py-1.5 font-medium text-white hover:bg-teal-800"
          >
            {{ i18n.t('nav.signIn') }}
          </RouterLink>
        </nav>
      </div>
    </header>

    <main class="mx-auto max-w-5xl px-4 py-6">
      <RouterView />
    </main>
  </div>
</template>
