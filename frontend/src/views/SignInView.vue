<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useI18nStore } from '@/stores/i18n'
import { useSessionStore, type Role } from '@/stores/session'

const i18n = useI18nStore()
const session = useSessionStore()
const router = useRouter()
const route = useRoute()

const email = ref('student@gapp.nthu.edu.tw')
const role = ref<Role>('consumer')
const error = ref<string | null>(null)

// The backend sends the browser back here with ?error=... when the Google
// round trip fails (declined consent, a stale state, a rejected address).
const oauthError = computed(() => {
  const value = route.query.error
  return typeof value === 'string' && value ? value : null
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
    await router.push(landing[session.user?.role ?? 'consumer'])
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
}
</script>

<template>
  <section class="mx-auto max-w-md space-y-6">
    <div class="card p-6">
      <p
        v-if="oauthError"
        class="mb-4 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700"
      >
        Google sign-in did not complete: {{ oauthError }}
      </p>

      <h1 class="text-xl font-semibold tracking-tight">{{ i18n.t('nav.signIn') }}</h1>
      <p class="mt-1 text-sm text-slate-600">
        Students and staff sign in with their NTHU account. Vendors use the address their
        administrator approved.
      </p>

      <button
        class="mt-4 w-full rounded-xl bg-slate-900 px-4 py-3 font-medium text-white transition hover:bg-slate-700 disabled:opacity-50"
        :disabled="!session.config?.google_oauth_configured"
        @click="session.signInWithGoogle()"
      >
        {{ i18n.t('auth.signInWithGoogle') }}
      </button>

      <p
        v-if="session.config && !session.config.google_oauth_configured"
        class="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800"
      >
        Google OAuth is not configured on this server yet (set GOOGLE_CLIENT_ID and
        GOOGLE_CLIENT_SECRET in .env).
      </p>
    </div>

    <div v-if="session.config?.dev_login_enabled" class="card p-6">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-slate-500">Demo login</h2>
      <p class="mt-1 text-xs text-slate-500">
        Local sign-in for the demo. It follows the same role rules as Google: an approved
        vendor address becomes a vendor, an administrator address becomes an administrator.
      </p>

      <label class="mt-4 block text-sm font-medium" for="dev-email">Email</label>
      <input
        id="dev-email"
        v-model="email"
        type="email"
        class="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
      />

      <label class="mt-3 block text-sm font-medium" for="dev-role">Role</label>
      <select
        id="dev-role"
        v-model="role"
        class="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
      >
        <option value="consumer">Consumer</option>
        <option value="vendor">Vendor</option>
        <option value="admin">Admin</option>
      </select>

      <p v-if="error" class="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>

      <button
        class="mt-4 w-full rounded-xl bg-teal-700 px-4 py-3 font-medium text-white transition hover:bg-teal-800 disabled:opacity-50"
        :disabled="session.loading"
        @click="devSignIn"
      >
        {{ session.loading ? i18n.t('common.loading') : 'Sign in' }}
      </button>
    </div>
  </section>
</template>
