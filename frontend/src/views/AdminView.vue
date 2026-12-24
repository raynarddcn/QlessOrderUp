<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api } from '@/api/client'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppInput from '@/components/ui/AppInput.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useI18nStore } from '@/stores/i18n'

interface VendorApplication {
  id: number
  email: string
  stall_id: number | null
  status: 'pending' | 'approved' | 'rejected'
  note: string
  created_at: string | null
}

const i18n = useI18nStore()

const applications = ref<VendorApplication[]>([])
const email = ref('')
const error = ref<string | null>(null)
const busy = ref(false)

const TONE: Record<string, 'warning' | 'success' | 'neutral'> = {
  pending: 'warning',
  approved: 'success',
  rejected: 'neutral',
}

async function load(): Promise<void> {
  try {
    applications.value = await api.get<VendorApplication[]>('/api/admin/vendor-applications')
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
}

async function addApplication(): Promise<void> {
  error.value = null
  busy.value = true
  try {
    await api.post('/api/admin/vendor-applications', { email: email.value })
    email.value = ''
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function setStatus(id: number, status: VendorApplication['status']): Promise<void> {
  error.value = null
  try {
    await api.patch(`/api/admin/vendor-applications/${id}`, { status })
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
}

onMounted(load)
</script>

<template>
  <section class="space-y-5">
    <PageHeader :title="i18n.t('admin.vendors')" />

    <div class="card p-4">
      <div class="flex flex-wrap items-end gap-3">
        <div class="min-w-48 flex-1">
          <AppInput v-model="email" type="email" :label="i18n.t('admin.email')" />
        </div>
        <AppButton :loading="busy" :disabled="!email" @click="addApplication">
          {{ i18n.t('admin.addVendor') }}
        </AppButton>
      </div>

      <p v-if="error" class="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>
    </div>

    <div class="card overflow-hidden">
      <table class="w-full text-sm">
        <thead class="bg-ink-50 text-left text-xs uppercase tracking-wide text-ink-500">
          <tr>
            <th class="px-4 py-3">{{ i18n.t('admin.email') }}</th>
            <th class="hidden px-4 py-3 sm:table-cell">{{ i18n.t('common.status') }}</th>
            <th class="px-4 py-3 text-right">{{ i18n.t('common.confirm') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="applications.length === 0">
            <td colspan="3">
              <EmptyState
                :title="i18n.t('state.noApplications.title')"
                :description="i18n.t('state.noApplications.description')"
                icon="📋"
              />
            </td>
          </tr>
          <tr v-for="application in applications" :key="application.id" class="border-t border-ink-100">
            <td class="px-4 py-3 font-medium text-ink-800">{{ application.email }}</td>
            <td class="hidden px-4 py-3 sm:table-cell">
              <AppBadge :tone="TONE[application.status]">
                {{ i18n.t(`admin.status.${application.status}`) }}
              </AppBadge>
            </td>
            <td class="px-4 py-3">
              <div class="flex justify-end gap-2">
                <AppButton size="sm" variant="secondary" @click="setStatus(application.id, 'approved')">
                  {{ i18n.t('admin.approve') }}
                </AppButton>
                <AppButton size="sm" variant="ghost" @click="setStatus(application.id, 'rejected')">
                  {{ i18n.t('admin.reject') }}
                </AppButton>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
