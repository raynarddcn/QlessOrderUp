<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api } from '@/api/client'

interface VendorApplication {
  id: number
  email: string
  stall_id: number | null
  status: 'pending' | 'approved' | 'rejected'
  note: string
  created_at: string | null
}

const applications = ref<VendorApplication[]>([])
const email = ref('')
const error = ref<string | null>(null)
const busy = ref(false)

const STATUS_STYLE: Record<VendorApplication['status'], string> = {
  pending: 'bg-amber-100 text-amber-800',
  approved: 'bg-emerald-100 text-emerald-800',
  rejected: 'bg-slate-200 text-slate-600',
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
  <section class="space-y-6">
    <div class="card p-6">
      <h1 class="text-xl font-semibold tracking-tight">Vendor approvals</h1>
      <p class="mt-1 text-sm text-slate-600">
        Vendors do not have a school address, so an administrator approves them here. An
        approved address signs in with the vendor role.
      </p>

      <div class="mt-4 flex gap-2">
        <input
          v-model="email"
          type="email"
          placeholder="vendor@example.com"
          class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
        />
        <button
          class="shrink-0 rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white transition hover:bg-teal-800 disabled:opacity-50"
          :disabled="busy || !email"
          @click="addApplication"
        >
          Add
        </button>
      </div>

      <p v-if="error" class="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>
    </div>

    <div class="card overflow-hidden">
      <table class="w-full text-sm">
        <thead class="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th class="px-4 py-3">Email</th>
            <th class="px-4 py-3">Status</th>
            <th class="px-4 py-3 text-right">Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="applications.length === 0">
            <td class="px-4 py-6 text-center text-slate-500" colspan="3">
              No vendor applications yet.
            </td>
          </tr>
          <tr v-for="application in applications" :key="application.id" class="border-t">
            <td class="px-4 py-3 font-medium">{{ application.email }}</td>
            <td class="px-4 py-3">
              <span class="rounded-full px-2 py-0.5 text-xs font-medium" :class="STATUS_STYLE[application.status]">
                {{ application.status }}
              </span>
            </td>
            <td class="px-4 py-3 text-right">
              <button
                class="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium hover:bg-slate-50"
                @click="setStatus(application.id, 'approved')"
              >
                Approve
              </button>
              <button
                class="ml-2 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium hover:bg-slate-50"
                @click="setStatus(application.id, 'rejected')"
              >
                Reject
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
