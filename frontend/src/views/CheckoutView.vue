<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { api } from '@/api/client'
import AppButton from '@/components/ui/AppButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useMoney } from '@/composables/useMoney'
import { useCartStore } from '@/stores/cart'
import { useI18nStore } from '@/stores/i18n'
import { useSessionStore } from '@/stores/session'

interface Slot {
  id: number
  slot_start: string
  capacity: number
  free_slots: number
  is_closed: boolean
}

const i18n = useI18nStore()
const cart = useCartStore()
const session = useSessionStore()
const router = useRouter()
const { format } = useMoney()

const slots = ref<Record<number, Slot[]>>({})
const chosenSlots = ref<Record<number, number>>({})
const paymentMethod = ref<'linepay' | 'cash'>('linepay')
const busy = ref(false)
const error = ref<string | null>(null)
const countdown = ref(0)
let ticker: number | undefined

// Without LINE Pay credentials there is nothing to redirect to, so cash is
// the way to try the flow.
const linePayReady = computed(() => session.config?.line_pay_configured ?? false)

const stallIds = computed(() => [...new Set(cart.items.map((item) => item.stall_id))])

const grouped = computed(() => {
  const groups = new Map<number, { stallId: number; items: typeof cart.items }>()
  for (const item of cart.items) {
    if (!groups.has(item.stall_id)) groups.set(item.stall_id, { stallId: item.stall_id, items: [] })
    groups.get(item.stall_id)!.items.push(item)
  }
  return [...groups.values()]
})

const canPay = computed(
  () => cart.items.length > 0 && stallIds.value.every((stallId) => chosenSlots.value[stallId]),
)

function formatTime(iso: string): string {
  const date = new Date(iso)
  return date.toLocaleTimeString(i18n.isZh ? 'zh-TW' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

function startCountdown(seconds: number): void {
  countdown.value = seconds
  window.clearInterval(ticker)
  ticker = window.setInterval(() => {
    countdown.value = Math.max(countdown.value - 1, 0)
  }, 1000)
}

const countdownLabel = computed(() => {
  const minutes = Math.floor(countdown.value / 60)
  const seconds = countdown.value % 60
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
})

async function loadSlots(): Promise<void> {
  for (const stallId of stallIds.value) {
    const list = await api.get<Slot[]>(`/api/catalog/stalls/${stallId}/slots`)
    slots.value[stallId] = list
    if (!chosenSlots.value[stallId] && list.length) {
      const first = list.find((slot) => slot.free_slots > 0) ?? list[0]
      chosenSlots.value[stallId] = first.id
    }
  }
}

async function pay(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    const slotIds: Record<string, number> = {}
    for (const [stallId, slotId] of Object.entries(chosenSlots.value)) {
      slotIds[String(stallId)] = slotId
    }

    const order = await api.post<{ code: string; payment_url?: string }>('/api/orders', {
      payment_method: paymentMethod.value,
      slot_ids: slotIds,
    })

    if (order.payment_url) {
      // Out to LINE Pay, and back to the receipt.
      window.location.href = order.payment_url
      return
    }

    await cart.load()
    await router.push(`/orders/${order.code}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  await cart.load()
  if (cart.isEmpty) return
  // Without LINE Pay credentials, cash is the way to try the flow.
  if (!linePayReady.value) paymentMethod.value = 'cash'
  await loadSlots()
  startCountdown(10 * 60)
})

onUnmounted(() => window.clearInterval(ticker))
</script>

<template>
  <section class="space-y-5 pb-24">
    <PageHeader :title="i18n.t('checkout.title')" :description="i18n.t('checkout.subtitle')" />

    <EmptyState
      v-if="!cart.loading && cart.isEmpty"
      :title="i18n.t('cart.empty')"
      :description="i18n.t('cart.emptyHint')"
      icon="🛒"
    />

    <template v-else>
      <!-- The pickup times -->
      <div class="card p-4">
        <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('checkout.when') }}</h2>

        <div v-for="group in grouped" :key="group.stallId" class="mt-3">
          <p class="text-xs font-medium text-ink-500">
            {{ i18n.t('checkout.pickupFor') }}
          </p>
          <div class="-mx-1 mt-2 flex gap-2 overflow-x-auto px-1 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
            <button
              v-for="slot in slots[group.stallId] ?? []"
              :key="slot.id"
              class="shrink-0 rounded-xl border px-3 py-2 text-sm transition"
              :class="
                chosenSlots[group.stallId] === slot.id
                  ? 'border-brand-600 bg-brand-50 font-medium text-brand-800'
                  : slot.free_slots > 0
                    ? 'border-ink-200 text-ink-700 hover:bg-ink-50'
                    : 'border-ink-100 bg-ink-50 text-ink-300 line-through'
              "
              :disabled="slot.free_slots <= 0"
              @click="chosenSlots[group.stallId] = slot.id"
            >
              {{ formatTime(slot.slot_start) }}
            </button>
          </div>
        </div>
      </div>

      <!-- What is being ordered -->
      <div class="card p-4">
        <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('checkout.what') }}</h2>

        <div v-for="group in grouped" :key="group.stallId" class="mt-3 space-y-2">
          <div class="flex items-baseline justify-between">
            <p class="text-xs font-medium text-ink-500">{{ i18n.t('checkout.stallTicket') }}</p>
            <p class="text-xs tabular-nums text-ink-500">
              {{ format(group.items.reduce((sum, item) => sum + item.line_total_twd, 0)) }}
            </p>
          </div>
          <div
            v-for="item in group.items"
            :key="item.id"
            class="flex items-baseline justify-between gap-3 text-sm"
          >
            <span class="min-w-0 truncate text-ink-700">
              {{ item.quantity }} × {{ i18n.pick(item.name_en, item.name_zh) }}
            </span>
            <span class="shrink-0 tabular-nums text-ink-600">{{ format(item.line_total_twd) }}</span>
          </div>
        </div>
      </div>

      <!-- How it is paid -->
      <div class="card p-4">
        <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('checkout.how') }}</h2>

        <div class="mt-3 grid grid-cols-2 gap-2">
          <button
            class="rounded-xl border p-3 text-left transition"
            :class="
              paymentMethod === 'linepay'
                ? 'border-brand-600 bg-brand-50'
                : 'border-ink-200 hover:bg-ink-50'
            "
            :disabled="!linePayReady"
            @click="paymentMethod = 'linepay'"
          >
            <span class="block text-sm font-medium text-ink-900">LINE Pay</span>
            <span class="mt-0.5 block text-xs text-ink-500">
              {{ linePayReady ? i18n.t('checkout.linePay') : i18n.t('checkout.linePayMissing') }}
            </span>
          </button>

          <button
            class="rounded-xl border p-3 text-left transition"
            :class="
              paymentMethod === 'cash'
                ? 'border-brand-600 bg-brand-50'
                : 'border-ink-200 hover:bg-ink-50'
            "
            @click="paymentMethod = 'cash'"
          >
            <span class="block text-sm font-medium text-ink-900">{{ i18n.t('checkout.cash') }}</span>
            <span class="mt-0.5 block text-xs text-ink-500">{{ i18n.t('checkout.cashHint') }}</span>
          </button>
        </div>

        <p class="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800">
          {{ i18n.t('checkout.finalWarning') }}
        </p>

        <p v-if="error" class="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
          {{ error }}
        </p>
      </div>
    </template>

    <!-- The total and the button, pinned at the bottom -->
    <div
      v-if="!cart.isEmpty"
      class="fixed inset-x-0 bottom-0 z-40 mx-auto max-w-6xl px-4 pb-[max(1rem,var(--safe-bottom))]"
    >
      <div
        class="flex items-center gap-4 rounded-2xl bg-white px-4 py-3 shadow-lift ring-1 ring-ink-200"
      >
        <div class="min-w-0">
          <p class="text-xs text-ink-500">{{ i18n.t('common.total') }}</p>
          <p class="text-lg font-semibold tabular-nums text-ink-900">{{ format(cart.total) }}</p>
          <p class="text-[11px] tabular-nums text-ink-400">
            {{ i18n.t('checkout.heldFor', { time: countdownLabel }) }}
          </p>
        </div>
        <AppButton size="lg" class="flex-1" :loading="busy" :disabled="!canPay" @click="pay">
          {{ i18n.t('checkout.pay', { total: format(cart.total) }) }}
        </AppButton>
      </div>
    </div>
  </section>
</template>
