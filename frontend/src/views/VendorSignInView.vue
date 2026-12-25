<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import AppButton from '@/components/ui/AppButton.vue'
import { useI18nStore } from '@/stores/i18n'
import { useSessionStore } from '@/stores/session'

/**
 * The vendor door.
 *
 * A vendor does not have an NTHU account, so they sign in here, through
 * the second Google client. The address still has to be on the vendor
 * whitelist: an administrator approves it in Admin -> Vendor approvals.
 */
const i18n = useI18nStore()
const session = useSessionStore()
const route = useRoute()

const errorMessage = computed(() => {
  const code = route.query.error
  if (typeof code !== 'string' || !code) return ''
  if (code === 'not_a_vendor') return i18n.t('auth.notAVendor')
  if (code === 'not_allowed') return i18n.t('auth.rejected')

  // Anything else is Google's own wording -- show it rather than a vague
  // "it did not work".
  const detail = route.query.detail
  const reason = typeof detail === 'string' && detail ? `: ${detail}` : ''
  return `${i18n.t('auth.failed')}${reason}`
})

function signIn(): void {
  window.location.href = '/api/auth/google/vendor/login'
}
</script>

<template>
  <section class="mx-auto max-w-sm space-y-4 py-4">
    <div class="card p-6">
      <h1 class="text-xl font-semibold tracking-tight text-ink-900">
        {{ i18n.t('auth.signInAsVendor') }}
      </h1>
      <p class="mt-1.5 text-[15px] text-ink-600">{{ i18n.t('auth.vendorHint') }}</p>

      <p
        v-if="errorMessage"
        class="mt-4 rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700"
      >
        {{ errorMessage }}
      </p>

      <AppButton
        block
        size="lg"
        class="mt-5"
        :disabled="!session.config?.google_oauth_configured"
        @click="signIn"
      >
        {{ i18n.t('auth.signInWithGoogle') }}
      </AppButton>

      <p
        v-if="session.config && !session.config.google_oauth_configured"
        class="mt-2 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800"
      >
        {{ i18n.t('auth.googleNotConfigured') }}
      </p>

      <RouterLink
        to="/signin"
        class="mt-4 block text-center text-sm font-medium text-brand-700 hover:underline"
      >
        {{ i18n.t('common.back') }}
      </RouterLink>
    </div>
  </section>
</template>
