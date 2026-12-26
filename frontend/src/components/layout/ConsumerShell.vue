<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import AppTabBar from '@/components/ui/AppTabBar.vue'
import { useCartStore } from '@/stores/cart'
import { useI18nStore } from '@/stores/i18n'
import { useSessionStore } from '@/stores/session'
import { usePageTitle } from '@/composables/usePageTitle'

/**
 * The page shell every consumer page uses.
 *
 * The top bar is 56 px and full width; the content is centred at 960 px
 * from 768 px and full width below that; the cart bar and the tab bar are
 * fixed at the bottom, above the safe area.
 */
const props = withDefaults(
  defineProps<{
    /** `tabs` (the consumer pages), `plain` (sign-in, payment) or `staff`. */
    variant?: 'tabs' | 'plain' | 'staff'
    /** The title in the top bar. Empty on the stall page: the banner names it. */
    title?: string
    /** Show the cart bar (the canteen and stall pages). */
    cartBar?: boolean
  }>(),
  { variant: 'tabs', title: '', cartBar: false },
)

const route = useRoute()
const router = useRouter()
const cart = useCartStore()
const i18n = useI18nStore()
const session = useSessionStore()
const { pageTitle } = usePageTitle()

/**
 * The title in the top bar. A page may name it itself -- the vendor pages
 * name the **canteen** instead of the screen.
 */
const titleText = computed(() => pageTitle.value || i18n.t(props.title))

const emit = defineEmits<{ openCart: [] }>()

const isHome = computed(() => route.path === '/')

/** The sign-in pages show the app name, not a back arrow. */
const showLogo = computed(() => isHome.value || route.meta.logo === true)

/** The language you switch *to*. */
const languageButton = computed(() => (i18n.isZh ? 'EN' : '中'))

function goBack(): void {
  if (window.history.length > 1) router.back()
  else router.push('/')
}

async function signOut(): Promise<void> {
  await session.signOut()
  await router.push('/signin')
}

const cartLabel = computed(() =>
  cart.isEmpty
    ? i18n.t('cart.emptyBar')
    : i18n.t('cart.bar', {
        count: cart.itemCount,
        total: cart.total.toLocaleString('en-US'),
      }),
)
</script>

<template>
  <div class="min-h-[100dvh]">
    <!-- The top bar -->
    <header
      class="sticky top-0 z-30 border-b border-ink-200 bg-white/95 backdrop-blur"
      :style="{ paddingTop: 'env(safe-area-inset-top)' }"
    >
      <div class="mx-auto flex h-14 max-w-[960px] items-center justify-between gap-3 px-4">
        <RouterLink
          v-if="showLogo"
          to="/"
          class="text-lg font-semibold tracking-tight text-brand-700"
        >
          {{ i18n.t('app.name') }}
        </RouterLink>

        <div v-else class="flex min-w-0 items-center gap-2">
          <!--
            The staff pages have no back arrow: going back would take a
            vendor out of the app. They get a sign-out button instead.
          -->
          <button
            v-if="variant === 'staff'"
            type="button"
            class="flex h-11 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-sm font-medium text-ink-700 transition hover:bg-ink-100"
            @click="signOut"
          >
            <svg
              class="size-4"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              aria-hidden="true"
            >
              <path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3" stroke-linecap="round" />
              <path d="M10 17l-5-5 5-5M5 12h11" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
            {{ i18n.t('nav.signOut') }}
          </button>
          <button
            v-else
            type="button"
            class="-ml-2 flex size-11 shrink-0 items-center justify-center rounded-lg text-ink-700 transition hover:bg-ink-100"
            :aria-label="i18n.t('common.back')"
            @click="goBack"
          >
            <svg
              class="size-5"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              aria-hidden="true"
            >
              <path d="M15 5l-7 7 7 7" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </button>
          <h1 v-if="title" class="truncate text-base font-semibold text-ink-900">
            {{ titleText }}
          </h1>
        </div>

        <button
          type="button"
          class="flex h-11 shrink-0 items-center rounded-lg px-3 text-sm font-semibold text-ink-700 transition hover:bg-ink-100"
          :aria-label="i18n.t('common.language')"
          @click="i18n.setLang(i18n.isZh ? 'en' : 'zh_TW')"
        >
          {{ languageButton }}
        </button>
      </div>
    </header>

    <!-- The banner, edge to edge -->
    <slot name="banner" />

    <!-- The content -->
    <main
      class="mx-auto w-full max-w-[960px] px-4"
      :class="variant === 'tabs' ? 'pb-32 pt-4' : 'pb-8 pt-4'"
    >
      <slot />
    </main>

    <!-- The cart bar, above the tab bar -->
    <div
      v-if="cartBar"
      class="fixed inset-x-0 z-40 mx-auto max-w-[960px] px-4"
      :style="{ bottom: 'calc(3.75rem + env(safe-area-inset-bottom))' }"
    >
      <button
        type="button"
        class="flex w-full items-center justify-between gap-3 rounded-2xl bg-ink-900 px-4 py-3 text-white shadow-lift transition hover:bg-ink-800"
        @click="emit('openCart')"
      >
        <span class="text-sm font-medium">{{ cartLabel }}</span>
        <span v-if="!cart.isEmpty" class="text-base font-semibold tabular-nums">
          NT${{ cart.total.toLocaleString('en-US') }}
        </span>
      </button>
    </div>

    <!-- The tab bar -->
    <AppTabBar v-if="variant === 'tabs'" />
  </div>
</template>
