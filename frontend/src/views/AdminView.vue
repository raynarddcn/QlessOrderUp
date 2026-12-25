<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api } from '@/api/client'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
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

interface AdminStall {
  id: number
  name_en: string
  name_zh: string
  is_active: boolean
  pause_orders: boolean
}

interface AdminCanteen {
  id: number
  name_en: string
  name_zh: string
  is_active: boolean
  stalls: AdminStall[]
}

interface NoShowEvent {
  id: number
  ticket_id: number
  user_id: number
  user_email: string
  user_name: string
  reported_by: string
  reason: string
  is_active: boolean
  created_at: string | null
}

interface AdminUser {
  id: number
  email: string
  name: string
  role: string
  cash_banned: boolean
  no_show_count: number
  is_active: boolean
}

const i18n = useI18nStore()

const tab = ref<'vendors' | 'canteens' | 'no-shows'>('vendors')
const applications = ref<VendorApplication[]>([])
const canteens = ref<AdminCanteen[]>([])
const noShows = ref<NoShowEvent[]>([])
const users = ref<AdminUser[]>([])
const email = ref('')
const error = ref<string | null>(null)
const busy = ref(false)

const newCanteen = ref({ name_en: '', name_zh: '' })
const newStall = ref({ canteen_id: null as number | null, name_en: '', name_zh: '' })

const TONE: Record<string, 'warning' | 'success' | 'neutral'> = {
  pending: 'warning',
  approved: 'success',
  rejected: 'neutral',
}

async function load(): Promise<void> {
  try {
    const [vendorList, canteenList, noShowList, userList] = await Promise.all([
      api.get<VendorApplication[]>('/api/admin/vendor-applications'),
      api.get<AdminCanteen[]>('/api/admin/canteens'),
      api.get<NoShowEvent[]>('/api/admin/no-shows'),
      api.get<AdminUser[]>('/api/admin/users'),
    ])
    applications.value = vendorList
    canteens.value = canteenList
    noShows.value = noShowList
    users.value = userList
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
}

function revertNoShow(id: number): void {
  void run(() => api.post(`/api/admin/no-shows/${id}/revert`))
}

function liftBan(userId: number): void {
  void run(() => api.post(`/api/admin/users/${userId}/lift-cash-ban`))
}

async function run(action: () => Promise<unknown>): Promise<void> {
  error.value = null
  busy.value = true
  try {
    await action()
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

function addApplication(): void {
  if (!email.value) return
  void run(async () => {
    await api.post('/api/admin/vendor-applications', { email: email.value })
    email.value = ''
  })
}

function setStatus(id: number, status: VendorApplication['status']): void {
  void run(() => api.patch(`/api/admin/vendor-applications/${id}`, { status }))
}

function addCanteen(): void {
  if (!newCanteen.value.name_en.trim()) return
  void run(async () => {
    await api.post('/api/admin/canteens', {
      name_en: newCanteen.value.name_en.trim(),
      name_zh: newCanteen.value.name_zh.trim() || newCanteen.value.name_en.trim(),
    })
    newCanteen.value = { name_en: '', name_zh: '' }
  })
}

function addStall(): void {
  if (!newStall.value.canteen_id || !newStall.value.name_en.trim()) return
  void run(async () => {
    await api.post('/api/admin/stalls', {
      canteen_id: newStall.value.canteen_id,
      name_en: newStall.value.name_en.trim(),
      name_zh: newStall.value.name_zh.trim() || newStall.value.name_en.trim(),
    })
    newStall.value = { canteen_id: newStall.value.canteen_id, name_en: '', name_zh: '' }
  })
}

function togglePause(stall: AdminStall): void {
  void run(() =>
    api.patch(`/api/admin/stalls/${stall.id}`, { pause_orders: !stall.pause_orders }),
  )
}

onMounted(load)
</script>

<template>
  <section class="space-y-5">
    <PageHeader :title="i18n.t('nav.admin')" />

    <!-- The tabs -->
    <div class="flex gap-1 rounded-xl bg-ink-100 p-1">
      <button
        class="flex-1 rounded-lg px-3 py-2 text-sm font-medium transition"
        :class="tab === 'vendors' ? 'bg-white text-ink-900 shadow-sm' : 'text-ink-600'"
        @click="tab = 'vendors'"
      >
        {{ i18n.t('admin.vendors') }}
      </button>
      <button
        class="flex-1 rounded-lg px-3 py-2 text-sm font-medium transition"
        :class="tab === 'canteens' ? 'bg-white text-ink-900 shadow-sm' : 'text-ink-600'"
        @click="tab = 'canteens'"
      >
        {{ i18n.t('admin.canteens') }}
      </button>
      <button
        class="flex-1 rounded-lg px-3 py-2 text-sm font-medium transition"
        :class="tab === 'no-shows' ? 'bg-white text-ink-900 shadow-sm' : 'text-ink-600'"
        @click="tab = 'no-shows'"
      >
        {{ i18n.t('admin.noShows') }}
      </button>
    </div>

    <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{{ error }}</p>

    <!-- The vendors -->
    <template v-if="tab === 'vendors'">
      <div class="card p-4">
        <div class="flex flex-wrap items-end gap-3">
          <div class="min-w-48 flex-1">
            <AppInput v-model="email" type="email" :label="i18n.t('admin.email')" />
          </div>
          <AppButton :loading="busy" :disabled="!email" @click="addApplication">
            {{ i18n.t('admin.addVendor') }}
          </AppButton>
        </div>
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
    </template>

    <!-- The catalogue -->
    <template v-else-if="tab === 'canteens'">
      <div class="card p-4">
        <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('admin.addCanteen') }}</h2>
        <div class="mt-3 flex flex-wrap items-end gap-3">
          <div class="min-w-40 flex-1">
            <AppInput v-model="newCanteen.name_en" :label="i18n.t('vendor.dishName')" />
          </div>
          <div class="min-w-32 flex-1">
            <AppInput v-model="newCanteen.name_zh" :label="i18n.t('vendor.chineseName')" />
          </div>
          <AppButton :loading="busy" :disabled="!newCanteen.name_en.trim()" @click="addCanteen">
            {{ i18n.t('common.save') }}
          </AppButton>
        </div>
      </div>

      <div class="card p-4">
        <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('admin.addStall') }}</h2>
        <div class="mt-3 flex flex-wrap items-end gap-3">
          <div class="min-w-36 flex-1">
            <AppSelect v-model="newStall.canteen_id" :label="i18n.t('nav.canteens')">
              <option v-for="canteen in canteens" :key="canteen.id" :value="canteen.id">
                {{ i18n.pick(canteen.name_en, canteen.name_zh) }}
              </option>
            </AppSelect>
          </div>
          <div class="min-w-36 flex-1">
            <AppInput v-model="newStall.name_en" :label="i18n.t('vendor.dishName')" />
          </div>
          <div class="min-w-28 flex-1">
            <AppInput v-model="newStall.name_zh" :label="i18n.t('vendor.chineseName')" />
          </div>
          <AppButton
            :loading="busy"
            :disabled="!newStall.canteen_id || !newStall.name_en.trim()"
            @click="addStall"
          >
            {{ i18n.t('common.save') }}
          </AppButton>
        </div>
      </div>

      <div v-for="canteen in canteens" :key="canteen.id" class="card p-4">
        <h3 class="text-sm font-semibold text-ink-900">
          {{ i18n.pick(canteen.name_en, canteen.name_zh) }}
        </h3>

        <ul v-if="canteen.stalls.length" class="mt-3 space-y-2">
          <li
            v-for="stall in canteen.stalls"
            :key="stall.id"
            class="flex items-center justify-between gap-3 rounded-xl border border-ink-100 px-3 py-2.5"
          >
            <span class="min-w-0 truncate text-sm text-ink-800">
              {{ i18n.pick(stall.name_en, stall.name_zh) }}
            </span>
            <button
              class="shrink-0 rounded-full px-2 py-0.5 text-xs font-medium transition"
              :class="
                stall.pause_orders
                  ? 'bg-amber-100 text-amber-800'
                  : 'bg-emerald-100 text-emerald-700'
              "
              @click="togglePause(stall)"
            >
              {{ stall.pause_orders ? i18n.t('vendor.pauseOrders') : i18n.t('catalog.open') }}
            </button>
          </li>
        </ul>

        <p v-else class="mt-2 text-sm text-ink-500">{{ i18n.t('state.noStalls.title') }}</p>
      </div>

      <EmptyState
        v-if="canteens.length === 0"
        :title="i18n.t('state.noCanteens.title')"
        :description="i18n.t('state.noCanteens.description')"
        icon="🍜"
      />
    </template>

    <!-- The no-shows and the cash bans -->
    <template v-else>
      <div class="card overflow-hidden">
        <h2 class="bg-ink-50 px-4 py-3 text-sm font-semibold text-ink-700">
          {{ i18n.t('admin.noShows') }}
        </h2>
        <table class="w-full text-sm">
          <tbody>
            <tr v-if="noShows.length === 0">
              <td>
                <EmptyState
                  :title="i18n.t('state.noNoShows.title')"
                  :description="i18n.t('state.noNoShows.description')"
                  icon="✅"
                />
              </td>
            </tr>
            <tr v-for="event in noShows" :key="event.id" class="border-t border-ink-100">
              <td class="px-4 py-3">
                <p class="font-medium text-ink-800">{{ event.user_name || event.user_email }}</p>
                <p class="text-xs text-ink-500">{{ event.reason || '—' }}</p>
              </td>
              <td class="px-4 py-3">
                <AppBadge :tone="event.is_active ? 'danger' : 'neutral'">
                  {{ event.is_active ? i18n.t('admin.active') : i18n.t('admin.reverted') }}
                </AppBadge>
              </td>
              <td class="px-4 py-3 text-right">
                <AppButton
                  v-if="event.is_active"
                  size="sm"
                  variant="secondary"
                  @click="revertNoShow(event.id)"
                >
                  {{ i18n.t('admin.revert') }}
                </AppButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="card overflow-hidden">
        <h2 class="bg-ink-50 px-4 py-3 text-sm font-semibold text-ink-700">
          {{ i18n.t('admin.customers') }}
        </h2>
        <table class="w-full text-sm">
          <tbody>
            <tr v-for="user in users" :key="user.id" class="border-t border-ink-100">
              <td class="px-4 py-3">
                <p class="font-medium text-ink-800">{{ user.name || user.email }}</p>
                <p class="text-xs text-ink-500">{{ user.email }}</p>
              </td>
              <td class="px-4 py-3">
                <AppBadge :tone="user.cash_banned ? 'danger' : 'neutral'">
                  {{
                    user.cash_banned
                      ? i18n.t('admin.cashBanned')
                      : i18n.t('admin.noShowCount', { count: user.no_show_count })
                  }}
                </AppBadge>
              </td>
              <td class="px-4 py-3 text-right">
                <AppButton
                  v-if="user.cash_banned"
                  size="sm"
                  variant="secondary"
                  @click="liftBan(user.id)"
                >
                  {{ i18n.t('admin.liftBan') }}
                </AppButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>
