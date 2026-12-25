<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import AppButton from '@/components/ui/AppButton.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import { useI18nStore } from '@/stores/i18n'
import { useSessionStore, type Role } from '@/stores/session'

const i18n = useI18nStore()
const session = useSessionStore()
const router = useRouter()
const route = useRoute()

const email = ref('student@gapp.nthu.edu.tw')
const role = ref<Role>('consumer')
const error = ref<string | null>(null)

const oauthError = computed(() => {
  const code = route.query.error
  if (typeof code !== 'string' || !code) return null
  if (code === 'not_a_vendor') return i18n.t('auth.notAVendor')
  if (code === 'not_allowed') return i18n.t('auth.rejected')

  const detail = route.query.detail
  const reason = typeof detail === 'string' && detail ? `: ${detail}` : ''
  return `${i18n.t('auth.failed')}${reason}`
})

const landing: Record<Role, string> = {
  consumer: '/',
  vendor: '/vendor',
  admin: '/admin',
}

async function devSignIn(): Promise<void> {
  error.value = null
  try {
    await session.devSignIn(email.value, role.value)
    const next = route.query.next
    await router.push(typeof next === 'string' ? next : landing[session.user?.role ?? 'consumer'])
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
}
</script>

<template>
  <section class="mx-auto max-w-sm space-y-4 py-4">
    <div class="card p-6">
      <h1 class="text-xl font-semibold tracking-tight text-ink-900">
        {{ i18n.t('auth.signInWithGoogle') }}
      </h1>
      <p class="mt-1 text-sm text-ink-500">{{ i18n.t('app.tagline') }}</p>

      <p
        v-if="oauthError"
        class="mt-4 rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700"
      >
        {{ oauthError }}
      </p>

      <AppButton
        block
        size="lg"
        class="mt-5"
        :disabled="!session.config?.google_oauth_configured"
        @click="session.signInWithGoogle()"
      >
        {{ i18n.t('auth.signInWithGoogle') }}
      </AppButton>

      <p
        v-if="session.config && !session.config.google_oauth_configured"
        class="mt-2 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800"
      >
        {{ i18n.t('auth.googleNotConfigured') }}
      </p>

      <!-- The vendor door is on its own page. -->
      <RouterLink
        to="/vendor/signin"
        class="mt-4 block text-center text-sm font-medium text-brand-700 hover:underline"
      >
        {{ i18n.t('auth.vendorLink') }}
      </RouterLink>
    </div>

    <div v-if="session.config?.dev_login_enabled" class="card p-6">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-ink-500">
        {{ i18n.t('auth.demoTitle') }}
      </h2>
      <p class="mt-1 text-xs text-ink-500">{{ i18n.t('auth.demoHint') }}</p>

      <div class="mt-4 space-y-3">
        <label class="block">
          <span class="mb-1 block text-xs font-medium text-ink-600">{{ i18n.t('admin.email') }}</span>
          <input
            v-model="email"
            type="email"
            class="w-full rounded-xl border border-ink-200 px-3 py-2.5 text-sm transition focus:border-brand-500 focus:outline-none"
          />
        </label>

        <AppSelect v-model="role" :label="i18n.t('auth.role')">
          <option value="consumer">{{ i18n.t('auth.role.consumer') }}</option>
          <option value="vendor">{{ i18n.t('auth.role.vendor') }}</option>
          <option value="admin">{{ i18n.t('auth.role.admin') }}</option>
        </AppSelect>
      </div>

      <p v-if="error" class="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>

      <AppButton block size="lg" class="mt-4" :loading="session.loading" @click="devSignIn">
        {{ i18n.t('nav.signIn') }}
      </AppButton>
    </div>
  </section>
</template>
