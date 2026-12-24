<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api } from '@/api/client'
import AppBadge from '@/components/ui/AppBadge.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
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
  <section class="space-y-5">
    <PageHeader :title="i18n.t('app.name')" :description="i18n.t('app.tagline')" />

    <div class="card p-5">
      <h2 class="text-sm font-semibold uppercase tracking-wide text-ink-500">
        {{ i18n.t('nav.status') }}
      </h2>

      <p v-if="error" class="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>

      <dl v-else-if="health" class="mt-4 grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        <div>
          <dt class="text-ink-500">API</dt>
          <dd class="mt-1">
            <AppBadge :tone="health.status === 'ok' ? 'success' : 'danger'">{{ health.status }}</AppBadge>
          </dd>
        </div>
        <div>
          <dt class="text-ink-500">Env</dt>
          <dd class="mt-1 font-medium text-ink-800">{{ health.env }}</dd>
        </div>
        <div>
          <dt class="text-ink-500">Google OAuth</dt>
          <dd class="mt-1">
            <AppBadge :tone="health.google_oauth_configured ? 'success' : 'neutral'">
              {{ health.google_oauth_configured ? 'configured' : 'not set' }}
            </AppBadge>
          </dd>
        </div>
        <div>
          <dt class="text-ink-500">LINE Pay</dt>
          <dd class="mt-1">
            <AppBadge :tone="health.line_pay_configured ? 'success' : 'neutral'">
              {{ health.line_pay_configured ? 'configured' : 'not set' }}
            </AppBadge>
          </dd>
        </div>
      </dl>

      <p v-else class="mt-3 text-sm text-ink-500">{{ i18n.t('common.loading') }}</p>
    </div>
  </section>
</template>
