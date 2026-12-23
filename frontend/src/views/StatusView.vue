<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api } from '@/api/client'
import { useI18nStore } from '@/stores/i18n'

interface Health {
  status: string
  app: string
  env: string
  google_oauth_configured: boolean
  line_pay_configured: boolean
  dev_login_enabled: boolean
}

const i18n = useI18nStore()
const health = ref<Health | null>(null)
const error = ref<string | null>(null)

onMounted(async () => {
  try {
    health.value = await api.get<Health>('/api/health')
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
})
</script>

<template>
  <section class="space-y-6">
    <div class="card p-6">
      <h1 class="text-2xl font-semibold tracking-tight">{{ i18n.t('app.name') }}</h1>
      <p class="mt-1 text-slate-600">{{ i18n.t('app.tagline') }}</p>
    </div>

    <div class="card p-6">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-slate-500">
        {{ i18n.isZh ? '系統狀態' : 'System status' }}
      </h2>

      <p v-if="error" class="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>

      <dl v-else-if="health" class="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        <div>
          <dt class="text-slate-500">API</dt>
          <dd class="font-medium text-emerald-700">{{ health.status }}</dd>
        </div>
        <div>
          <dt class="text-slate-500">Env</dt>
          <dd class="font-medium">{{ health.env }}</dd>
        </div>
        <div>
          <dt class="text-slate-500">Google OAuth</dt>
          <dd class="font-medium">{{ health.google_oauth_configured ? 'configured' : 'not set' }}</dd>
        </div>
        <div>
          <dt class="text-slate-500">LINE Pay</dt>
          <dd class="font-medium">{{ health.line_pay_configured ? 'configured' : 'not set' }}</dd>
        </div>
      </dl>

      <p v-else class="mt-3 text-sm text-slate-500">{{ i18n.t('common.loading') }}</p>
    </div>
  </section>
</template>
