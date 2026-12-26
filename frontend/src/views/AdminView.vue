<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { api } from '@/api/client'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppDialog from '@/components/ui/AppDialog.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useI18nStore } from '@/stores/i18n'

/**
 * The administrator's screen.
 *
 * The **canteens are fixed** -- NTHU has three -- so the administrator
 * works with the stalls inside them: adding one, hiding one while it is
 * being renovated, and removing one that is gone.
 *
 * The **vendor accounts** are the addresses that may sign in as a vendor.
 * Each one belongs to a stall, so two vendors can work in different stalls.
 */
interface AdminStall {
  id: number
  name_en: string
  name_zh: string
  is_active: boolean
  hidden: boolean
  pause_orders: boolean
}

interface AdminCanteen {
  id: number
  name_en: string
  name_zh: string
  desc_en: string
  desc_zh: string
  stalls: AdminStall[]
}

interface VendorAccount {
  id: number
  email: string
  stall_id: number | null
  stall_name_en: string | null
  stall_name_zh: string | null
  has_signed_in: boolean
}

interface NoShowEvent {
  id: number
  user_email: string
  user_name: string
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
}

const i18n = useI18nStore()

const tab = ref<'vendors' | 'stalls' | 'no-shows'>('vendors')
const canteens = ref<AdminCanteen[]>([])
const accounts = ref<VendorAccount[]>([])
const noShows = ref<NoShowEvent[]>([])
const users = ref<AdminUser[]>([])
const error = ref<string | null>(null)
const busy = ref(false)

/* --- Adding a vendor account --- */
const newEmail = ref('')
const newStallId = ref<number | ''>('')

/* --- Editing a vendor account --- */
const editing = ref<VendorAccount | null>(null)
const editStallId = ref<number | ''>('')

/* --- Adding a stall --- */
const addingStall = ref(false)
const newStall = ref({ canteen_id: null as number | null, name_en: '', name_zh: '' })

/* --- Confirming a deletion --- */
const deleting = ref<{ kind: 'vendor' | 'stall'; id: number; label: string } | null>(null)

/* --- Looking at a menu --- */
interface AdminMenuCategory {
  name_en: string
  name_zh: string
  items: { name_en: string; name_zh: string; price_twd: number }[]
}

const viewing = ref<{ stall: AdminStall; menu: AdminMenuCategory[] } | null>(null)

/** Every stall, with its canteen, for the drop-downs. */
const stallOptions = computed(() =>
  canteens.value.flatMap((canteen) =>
    canteen.stalls.map((stall) => ({
      id: stall.id,
      label: `${i18n.pick(canteen.name_en, canteen.name_zh)} · ${i18n.pick(stall.name_en, stall.name_zh)}`,
    })),
  ),
)

async function load(): Promise<void> {
  try {
    const [canteenList, accountList, noShowList, userList] = await Promise.all([
      api.get<AdminCanteen[]>('/api/admin/canteens'),
      api.get<VendorAccount[]>('/api/admin/vendor-accounts'),
      api.get<NoShowEvent[]>('/api/admin/no-shows'),
      api.get<AdminUser[]>('/api/admin/users'),
    ])
    canteens.value = canteenList
    accounts.value = accountList
    noShows.value = noShowList
    users.value = userList
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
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

function addAccount(): void {
  if (!newEmail.value.trim()) return
  void run(async () => {
    await api.post('/api/admin/vendor-accounts', {
      email: newEmail.value.trim(),
      stall_id: newStallId.value === '' ? null : newStallId.value,
    })
    newEmail.value = ''
    newStallId.value = ''
  })
}

function openEdit(account: VendorAccount): void {
  editing.value = account
  editStallId.value = account.stall_id ?? ''
}

function saveEdit(): void {
  if (!editing.value) return
  const id = editing.value.id
  const stallId = editStallId.value === '' ? null : editStallId.value
  editing.value = null
  void run(() =>
    api.patch(`/api/admin/vendor-accounts/${id}`, { stall_id: stallId }),
  )
}

function confirmDelete(): void {
  const target = deleting.value
  if (!target) return
  deleting.value = null
  void run(() =>
    target.kind === 'vendor'
      ? api.delete(`/api/admin/vendor-accounts/${target.id}`)
      : api.delete(`/api/admin/stalls/${target.id}`),
  )
}

function addStall(): void {
  if (!newStall.value.canteen_id || !newStall.value.name_en.trim()) return
  void run(async () => {
    await api.post('/api/admin/stalls', {
      canteen_id: newStall.value.canteen_id,
      name_en: newStall.value.name_en.trim(),
      name_zh: newStall.value.name_zh.trim() || newStall.value.name_en.trim(),
    })
    newStall.value = { canteen_id: null, name_en: '', name_zh: '' }
    addingStall.value = false
  })
}

function toggleHidden(stall: AdminStall): void {
  void run(() =>
    api.patch(`/api/admin/stalls/${stall.id}`, { hidden: !stall.hidden }),
  )
}

async function viewMenu(stall: AdminStall): Promise<void> {
  const menu = await api.get<AdminMenuCategory[]>(`/api/admin/stalls/${stall.id}/menu`)
  viewing.value = { stall, menu }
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
        {{ i18n.t('admin.vendorAccounts') }}
      </button>
      <button
        class="flex-1 rounded-lg px-3 py-2 text-sm font-medium transition"
        :class="tab === 'stalls' ? 'bg-white text-ink-900 shadow-sm' : 'text-ink-600'"
        @click="tab = 'stalls'"
      >
        {{ i18n.t('admin.stalls') }}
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

    <!-- --- The vendor accounts --- -->
    <template v-if="tab === 'vendors'">
      <div class="card p-4">
        <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('admin.addVendorAccount') }}</h2>
        <div class="mt-3 grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
          <AppInput v-model="newEmail" type="email" :label="i18n.t('admin.vendorEmail')" />
          <AppSelect v-model="newStallId" :label="i18n.t('admin.stall')">
            <option value="">{{ i18n.t('admin.noStall') }}</option>
            <option v-for="option in stallOptions" :key="option.id" :value="option.id">
              {{ option.label }}
            </option>
          </AppSelect>
          <div class="flex items-end">
            <AppButton :loading="busy" :disabled="!newEmail.trim()" @click="addAccount">
              {{ i18n.t('common.save') }}
            </AppButton>
          </div>
        </div>
      </div>

      <div class="card overflow-hidden">
        <table class="w-full text-sm">
          <thead class="bg-ink-50 text-left text-xs uppercase tracking-wide text-ink-500">
            <tr>
              <th class="px-4 py-3">{{ i18n.t('admin.vendorEmail') }}</th>
              <th class="px-4 py-3">{{ i18n.t('admin.stall') }}</th>
              <th class="px-4 py-3 text-right">{{ i18n.t('common.confirm') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="accounts.length === 0">
              <td colspan="3">
                <EmptyState
                  :title="i18n.t('state.noApplications.title')"
                  :description="i18n.t('state.noApplications.description')"
                  icon="👤"
                />
              </td>
            </tr>
            <tr v-for="account in accounts" :key="account.id" class="border-t border-ink-100">
              <td class="px-4 py-3">
                <p class="font-medium text-ink-800">{{ account.email }}</p>
                <p v-if="account.has_signed_in" class="text-xs text-ink-500">
                  {{ i18n.t('admin.hasSignedIn') }}
                </p>
              </td>
              <td class="px-4 py-3 text-ink-700">
                {{
                  account.stall_id
                    ? i18n.pick(account.stall_name_en ?? '', account.stall_name_zh ?? '')
                    : i18n.t('admin.noStall')
                }}
              </td>
              <td class="px-4 py-3">
                <div class="flex justify-end gap-2">
                  <AppButton size="sm" variant="secondary" @click="openEdit(account)">
                    {{ i18n.t('admin.edit') }}
                  </AppButton>
                  <AppButton
                    size="sm"
                    variant="ghost"
                    @click="deleting = { kind: 'vendor', id: account.id, label: account.email }"
                  >
                    {{ i18n.t('common.remove') }}
                  </AppButton>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <!-- --- The stalls --- -->
    <template v-else-if="tab === 'stalls'">
      <div class="card p-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <p class="text-sm text-ink-600">{{ i18n.t('admin.canteensFixed') }}</p>
          <AppButton size="sm" @click="addingStall = !addingStall">
            {{ i18n.t('admin.addStall') }}
          </AppButton>
        </div>

        <div v-if="addingStall" class="mt-3 grid gap-3 sm:grid-cols-3">
          <AppSelect v-model="newStall.canteen_id" :label="i18n.t('admin.stallLocation')">
            <option v-for="canteen in canteens" :key="canteen.id" :value="canteen.id">
              {{ i18n.pick(canteen.name_en, canteen.name_zh) }}
            </option>
          </AppSelect>
          <AppInput v-model="newStall.name_en" :label="i18n.t('admin.stallName')" />
          <AppInput v-model="newStall.name_zh" :label="i18n.t('admin.stallChineseName')" />
          <div class="sm:col-span-3 flex justify-end gap-2">
            <AppButton variant="secondary" size="sm" @click="addingStall = false">
              {{ i18n.t('common.cancel') }}
            </AppButton>
            <AppButton size="sm" :loading="busy" @click="addStall">
              {{ i18n.t('common.save') }}
            </AppButton>
          </div>
        </div>
      </div>

      <div v-for="canteen in canteens" :key="canteen.id" class="card p-4">
        <h2 class="text-lg font-semibold tracking-tight text-ink-900">
          {{ i18n.pick(canteen.name_en, canteen.name_zh) }}
        </h2>
        <p v-if="i18n.pick(canteen.desc_en, canteen.desc_zh)" class="mt-0.5 text-[15px] text-ink-500">
          {{ i18n.pick(canteen.desc_en, canteen.desc_zh) }}
        </p>

        <ul class="mt-3 space-y-2">
          <li
            v-for="stall in canteen.stalls"
            :key="stall.id"
            class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-ink-100 px-3 py-2.5"
          >
            <div class="min-w-0">
              <p class="truncate font-medium text-ink-800">
                {{ i18n.pick(stall.name_en, stall.name_zh) }}
              </p>
              <p v-if="stall.hidden" class="mt-0.5 text-xs text-amber-700">
                {{ i18n.t('admin.hiddenFromCustomers') }}
              </p>
            </div>

            <div class="flex shrink-0 flex-wrap gap-2">
              <AppButton size="sm" variant="ghost" @click="viewMenu(stall)">
                {{ i18n.t('admin.viewMenu') }}
              </AppButton>
              <AppButton size="sm" variant="secondary" @click="toggleHidden(stall)">
                {{ i18n.t(stall.hidden ? 'admin.showStall' : 'admin.hideStall') }}
              </AppButton>
              <AppButton
                size="sm"
                variant="ghost"
                @click="
                  deleting = {
                    kind: 'stall',
                    id: stall.id,
                    label: i18n.pick(stall.name_en, stall.name_zh),
                  }
                "
              >
                {{ i18n.t('common.remove') }}
              </AppButton>
            </div>
          </li>
        </ul>
      </div>
    </template>

    <!-- --- The no-shows and the customers --- -->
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
                <p class="text-xs text-ink-400">{{ event.reason || '—' }}</p>
              </td>
              <td class="px-4 py-3">
                <AppBadge :tone="event.is_active ? 'danger' : 'neutral'">
                  {{ i18n.t(event.is_active ? 'admin.active' : 'admin.reverted') }}
                </AppBadge>
              </td>
              <td class="px-4 py-3 text-right">
                <AppButton
                  v-if="event.is_active"
                  size="sm"
                  variant="secondary"
                  @click="run(() => api.post(`/api/admin/no-shows/${event.id}/revert`))"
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
                <p class="text-xs text-ink-400">{{ user.email }}</p>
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
                  @click="run(() => api.post(`/api/admin/users/${user.id}/lift-cash-ban`))"
                >
                  {{ i18n.t('admin.liftBan') }}
                </AppButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <!-- The edit a vendor's stall -->
    <AppDialog
      :open="editing !== null"
      :title="i18n.t('admin.editVendor')"
      @close="editing = null"
    >
      <template #actions="{ close }">
        <AppButton variant="secondary" size="sm" @click="close()">
          {{ i18n.t('common.cancel') }}
        </AppButton>
        <AppButton size="sm" @click="saveEdit">{{ i18n.t('common.save') }}</AppButton>
      </template>

      <div class="space-y-3">
        <p class="text-sm text-ink-600">{{ editing?.email }}</p>
        <AppSelect v-model="editStallId" :label="i18n.t('admin.stall')">
          <option value="">{{ i18n.t('admin.noStall') }}</option>
          <option v-for="option in stallOptions" :key="option.id" :value="option.id">
            {{ option.label }}
          </option>
        </AppSelect>
      </div>
    </AppDialog>

    <!-- Confirming a deletion -->
    <AppDialog
      :open="deleting !== null"
      :title="i18n.t('admin.deleteConfirm')"
      :description="deleting?.label"
      @close="deleting = null"
    >
      <template #actions="{ close }">
        <AppButton variant="secondary" size="sm" @click="close()">
          {{ i18n.t('common.cancel') }}
        </AppButton>
        <AppButton variant="danger" size="sm" @click="confirmDelete">
          {{ i18n.t('common.remove') }}
        </AppButton>
      </template>
    </AppDialog>

    <!-- Looking at a menu -->
    <AppDialog
      :open="viewing !== null"
      :title="viewing ? i18n.pick(viewing.stall.name_en, viewing.stall.name_zh) : ''"
      @close="viewing = null"
    >
      <div v-if="viewing" class="max-h-80 space-y-3 overflow-y-auto">
        <div v-for="category in viewing.menu" :key="category.name_en">
          <p class="text-xs font-semibold uppercase tracking-wide text-ink-500">
            {{ i18n.pick(category.name_en, category.name_zh) }}
          </p>
          <ul class="mt-1 space-y-1">
            <li
              v-for="(item, index) in category.items"
              :key="index"
              class="flex items-baseline justify-between gap-3 text-sm"
            >
              <span class="text-ink-700">{{ i18n.pick(item.name_en, item.name_zh) }}</span>
              <span class="shrink-0 tabular-nums text-ink-500">NT${{ item.price_twd }}</span>
            </li>
          </ul>
        </div>
        <p v-if="viewing.menu.length === 0" class="text-sm text-ink-500">
          {{ i18n.t('state.noDishes.title') }}
        </p>
      </div>
    </AppDialog>
  </section>
</template>
