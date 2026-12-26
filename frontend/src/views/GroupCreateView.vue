<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { api } from '@/api/client'
import type { Canteen, GroupMode } from '@/api/types'
import AppButton from '@/components/ui/AppButton.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useGroupStore } from '@/stores/groups'
import { useI18nStore } from '@/stores/i18n'
/**
 * Start a group order: pick the stall, the collection time and who pays.
 */
const router = useRouter()
const i18n = useI18nStore()
const groups = useGroupStore()

interface Slot {
  id: number
  slot_start: string
  free_slots: number
}

const canteens = ref<Canteen[]>([])
const canteenId = ref<number | null>(null)
const stallId = ref<number | null>(null)
const slots = ref<Slot[]>([])
const chosenSlot = ref<number | null>(null)
const mode = ref<GroupMode>('individual')
const busy = ref(false)
const error = ref<string | null>(null)

const stalls = computed(() => {
  const canteen = canteens.value.find((entry) => entry.id === canteenId.value)
  return canteen?.stalls ?? []
})

async function loadSlots(): Promise<void> {
  slots.value = []
  chosenSlot.value = null
  if (!stallId.value) return
  const list = await api.get<Slot[]>(`/api/catalog/stalls/${stallId.value}/slots`)
  // Only the next few times are offered: the list runs for days, and a
  // group is made for the near future.
  slots.value = list.slice(0, 8)
  const first = slots.value.find((slot) => slot.free_slots > 0)
  if (first) chosenSlot.value = first.id
}

watch(stallId, loadSlots)
watch(canteenId, (next) => {
  stallId.value = canteens.value.find((entry) => entry.id === next)?.stalls[0]?.id ?? null
})

function formatTime(iso: string): string {
  return new Date(iso).toLocaleTimeString(i18n.isZh ? 'zh-TW' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

async function create(): Promise<void> {
  if (!chosenSlot.value) return
  busy.value = true
  error.value = null
  try {
    const group = await groups.create(chosenSlot.value, mode.value)
    await router.push(`/groups/${group.code}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  try {
    canteens.value = await api.get<Canteen[]>('/api/catalog/canteens')
    canteenId.value = canteens.value[0]?.id ?? null
    stallId.value = canteens.value[0]?.stalls[0]?.id ?? null
    await loadSlots()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
})
</script>

<template>
  <section class="space-y-5">
    <PageHeader
      :title="i18n.t('group.start')"
      :description="i18n.t('group.startHint')"
    />

    <!-- The stall -->
    <div class="card p-4">
      <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('group.whichCanteen') }}</h2>

      <div v-if="stalls.length" class="mt-3 space-y-3">
        <div>
          <div class="mt-1 flex flex-wrap gap-2">
            <button
              v-for="canteen in canteens"
              :key="canteen.id"
              class="min-h-11 max-w-full break-words rounded-xl border px-3 py-2 text-sm font-medium transition"
              :class="
                canteen.id === canteenId
                  ? 'border-brand-600 bg-brand-50 text-brand-900'
                  : 'border-ink-200 text-ink-700 hover:bg-ink-50'
              "
              @click="canteenId = canteen.id"
            >
              {{ i18n.pick(canteen.name_en, canteen.name_zh) }}
            </button>
          </div>
        </div>

        <div>
          <p class="text-xs font-medium text-ink-500">{{ i18n.t('group.whichStall') }}</p>
          <div class="mt-1 flex flex-wrap gap-2">
            <button
              v-for="stall in stalls"
              :key="stall.id"
              class="min-h-11 max-w-full break-words rounded-xl border px-3 py-2 text-sm font-medium transition"
              :class="
                stall.id === stallId
                  ? 'border-brand-600 bg-brand-50 text-brand-900'
                  : 'border-ink-200 text-ink-700 hover:bg-ink-50'
              "
              @click="stallId = stall.id"
            >
              {{ i18n.pick(stall.name_en, stall.name_zh) }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- The collection time -->
    <div class="card p-4">
      <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('group.pickupTime') }}</h2>
      <p class="mt-1 text-sm text-ink-500">{{ i18n.t('group.pickupTimeHint') }}</p>

      <!--
        The chips wrap rather than scroll sideways: a phone screen is
        narrow, and a row that scrolls out of sight hides the times.
      -->
      <div v-if="slots.length" class="mt-3 flex flex-wrap gap-2">
        <button
          v-for="slot in slots"
          :key="slot.id"
          class="min-h-11 rounded-xl border px-3 py-2 text-sm transition"
          :class="
            chosenSlot === slot.id
              ? 'border-brand-600 bg-brand-50 font-medium text-brand-800'
              : slot.free_slots > 0
                ? 'border-ink-200 text-ink-700 hover:bg-ink-50'
                : 'border-ink-100 bg-ink-50 text-ink-300 line-through'
          "
          :disabled="slot.free_slots <= 0"
          @click="chosenSlot = slot.id"
        >
          {{ formatTime(slot.slot_start) }}
        </button>
      </div>
      <p v-else class="mt-2 text-sm text-ink-500">{{ i18n.t('catalog.closed') }}</p>
    </div>

    <!-- Who pays -->
    <div class="card p-4">
      <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('group.mode') }}</h2>
      <p class="mt-1 text-sm text-ink-500">{{ i18n.t('group.modeHint') }}</p>

      <div class="mt-3 grid grid-cols-2 gap-2">
        <button
          class="rounded-xl border p-3 text-left transition"
          :class="
            mode === 'individual'
              ? 'border-brand-600 bg-brand-50'
              : 'border-ink-200 hover:bg-ink-50'
          "
          @click="mode = 'individual'"
        >
          <span class="block text-sm font-medium text-ink-900">
            {{ i18n.t('group.mode.individual') }}
          </span>
        </button>
        <button
          class="rounded-xl border p-3 text-left transition"
          :class="
            mode === 'host_pays' ? 'border-brand-600 bg-brand-50' : 'border-ink-200 hover:bg-ink-50'
          "
          @click="mode = 'host_pays'"
        >
          <span class="block text-sm font-medium text-ink-900">
            {{ i18n.t('group.mode.hostPays') }}
          </span>
        </button>
      </div>
    </div>

    <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
      {{ error }}
    </p>

    <AppButton
      size="lg"
      block
      :loading="busy"
      :disabled="!chosenSlot"
      @click="create"
    >
      {{ i18n.t('group.create') }}
    </AppButton>

    <RouterLink to="/me" class="block text-center text-sm text-ink-500 hover:underline">
      {{ i18n.t('common.cancel') }}
    </RouterLink>
  </section>
</template>
