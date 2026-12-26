<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { api } from '@/api/client'
import type { Group } from '@/api/types'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useLineBrowser } from '@/composables/useLineBrowser'
import { useMoney } from '@/composables/useMoney'
import { useGroupStore } from '@/stores/groups'
import { useI18nStore } from '@/stores/i18n'
import { useRealtimeStore } from '@/stores/realtime'
import type { CartView } from '@/stores/cart'

/**
 * The group order page: who is in it, when it has to be paid for, and the
 * link to share with the others.
 */
const route = useRoute()
const router = useRouter()
const i18n = useI18nStore()
const groups = useGroupStore()
const realtime = useRealtimeStore()
const { format } = useMoney()
const { isLine, externalUrl } = useLineBrowser()

const code = computed(() => String(route.params.code ?? '').toUpperCase())
const group = ref<Group | null>(null)
const cart = ref<CartView | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)
const copied = ref(false)
const activeMember = ref<number | null>(null)
const paymentMethod = ref<'linepay' | 'cash'>('linepay')

let ticker: number | undefined

async function load(): Promise<void> {
  const loaded = await groups.fetch(code.value)
  group.value = loaded
  if (loaded?.is_member) await loadCart()
}

/** The group cart of the signed-in member. */
async function loadCart(): Promise<void> {
  try {
    cart.value = await api.get<CartView>(`/api/groups/${code.value}/cart`)
  } catch {
    cart.value = null
  }
}

async function join(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    await groups.join(code.value)
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function leave(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    await groups.leave(code.value)
    await router.push('/me')
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function cancel(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    await groups.cancel(code.value)
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function repay(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    await groups.repay(code.value)
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function checkout(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    const order = await api.post<{ code: string; payment_url?: string }>(
      `/api/groups/${code.value}/checkout`,
      { payment_method: paymentMethod.value },
    )
    if (order.payment_url) {
      // Out to LINE Pay, and back to the receipt.
      window.location.href = order.payment_url
      return
    }
    // Cash: the order is confirmed and the receipt is waiting.
    await router.push(`/orders/${order.code}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function share(): Promise<void> {
  const url = groups.shareUrl(code.value)
  try {
    await navigator.clipboard.writeText(url)
    copied.value = true
    window.setTimeout(() => (copied.value = false), 2500)
  } catch {
    // The clipboard is not always allowed; the link is on the page anyway.
    copied.value = false
  }
}

/** How long the group is still open, as a countdown. */
const secondsLeft = ref(0)

const countdownLabel = computed(() => {
  const total = secondsLeft.value
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const seconds = total % 60
  if (hours > 0) {
    return `${hours}h ${String(minutes).padStart(2, '0')}m`
  }
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
})

const pickupLabel = computed(() => {
  if (!group.value?.pickup_at) return ''
  return new Date(group.value.pickup_at).toLocaleString(
    i18n.isZh ? 'zh-TW' : 'en-GB',
    { weekday: 'short', hour: '2-digit', minute: '2-digit' },
  )
})

const deadlineLabel = computed(() => {
  if (!group.value?.deadline_at) return ''
  return new Date(group.value.deadline_at).toLocaleString(i18n.isZh ? 'zh-TW' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
  })
})

const isHostPays = computed(() => group.value?.mode === 'host_pays')

/** The member whose tab is showing. */
const shown = computed(() => {
  if (!group.value) return null
  const members = group.value.members
  if (activeMember.value === null) {
    return members.find((member) => member.is_viewer) ?? members[0] ?? null
  }
  return members.find((member) => member.user_id === activeMember.value) ?? null
})

watch(group, (value) => {
  if (value) {
    secondsLeft.value = value.seconds_left
    const viewer = value.members.find((member) => member.is_viewer)
    if (viewer) activeMember.value = viewer.user_id
  }
})

// The group changes when somebody joins or pays, so the page follows
// along without the customer having to reload it.
let stopListening: (() => void) | null = null

onMounted(async () => {
  await load()
  const started = performance.now()
  ticker = window.setInterval(() => {
    if (group.value) {
      const elapsed = Math.floor((performance.now() - started) / 1000)
      secondsLeft.value = Math.max(group.value.seconds_left - elapsed, 0)
    }
  }, 1000)

  stopListening = realtime.on((payload) => {
    if (payload.event !== 'group.updated') return
    if (payload.data.code !== code.value) return
    void load()
  })
})

onUnmounted(() => {
  window.clearInterval(ticker)
  stopListening?.()
})
</script>

<template>
  <section class="space-y-5 pb-24">
    <PageHeader
      :title="group ? i18n.pick(group.stall_name_en, group.stall_name_zh) : i18n.t('group.title')"
      :description="group ? i18n.pick(group.canteen_name_en, group.canteen_name_zh) : ''"
    >
      <AppButton v-if="group" variant="secondary" size="sm" @click="share">
        {{ copied ? i18n.t('group.copied') : i18n.t('group.share') }}
      </AppButton>
    </PageHeader>

    <EmptyState
      v-if="!group && !groups.loading"
      :title="i18n.t('state.error.title')"
      :description="i18n.t('group.notFound')"
      icon="🔗"
    >
      <RouterLink
        to="/me"
        class="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white"
      >
        {{ i18n.t('group.myGroups') }}
      </RouterLink>
    </EmptyState>

    <template v-if="group">
      <!-- The collection time and the deadline -->
      <div class="card p-4">
        <div class="flex items-start justify-between gap-3">
          <p class="text-sm text-ink-600">{{ i18n.t('group.collectTogether') }}</p>
          <AppBadge :tone="isHostPays ? 'brand' : 'info'">
            {{ isHostPays ? i18n.t('group.mode.hostPays') : i18n.t('group.mode.individual') }}
          </AppBadge>
        </div>

        <dl class="mt-4 grid grid-cols-2 gap-3 text-sm">
          <div class="rounded-xl bg-ink-50 px-3 py-2">
            <dt class="text-xs text-ink-500">{{ i18n.t('group.pickup') }}</dt>
            <dd class="mt-0.5 font-medium text-ink-900">{{ pickupLabel }}</dd>
          </div>
          <div class="rounded-xl bg-ink-50 px-3 py-2">
            <dt class="text-xs text-ink-500">{{ i18n.t('group.deadline') }}</dt>
            <dd class="mt-0.5 font-medium text-ink-900">{{ deadlineLabel }}</dd>
          </div>
        </dl>

        <!-- The countdown -->
        <div
          v-if="group.is_open"
          class="mt-3 flex items-center justify-between rounded-xl bg-brand-50 px-3 py-2"
        >
          <span class="text-sm text-brand-800">{{ i18n.t('group.timeLeft') }}</span>
          <span class="font-mono text-sm font-semibold tabular-nums text-brand-900">
            {{ countdownLabel }}
          </span>
        </div>
        <p v-else class="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-800">
          {{ i18n.t('group.closed') }}
        </p>

        <!-- The code, so it can be read out loud -->
        <p class="mt-3 text-center text-xs text-ink-500">
          {{ i18n.t('group.codeLabel') }}
          <span class="font-mono font-semibold text-ink-800">{{ group.code }}</span>
        </p>
      </div>

      <!-- LINE's browser cannot sign in with Google -->
      <p
        v-if="isLine"
        class="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-800"
      >
        <a :href="externalUrl(`/groups/${group.code}`)" class="font-medium underline">
          {{ i18n.t('auth.openExternal') }}
        </a>
      </p>

      <!-- Joining -->
      <div v-if="!group.is_member" class="card p-4">
        <p class="text-[15px] text-ink-600">{{ i18n.t('group.joinHint') }}</p>
        <AppButton block class="mt-3" :loading="busy" @click="join">
          {{ i18n.t('group.join') }}
        </AppButton>
      </div>

      <!-- The members -->
      <div class="card p-4">
        <h2 class="text-sm font-semibold text-ink-900">
          {{ i18n.t('group.members', { count: group.member_count }) }}
        </h2>

        <!-- In my-treat mode there is a tab per person -->
        <div
          v-if="isHostPays && group.members.length > 1"
          class="-mx-1 mt-3 flex gap-2 overflow-x-auto px-1 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        >
          <button
            v-for="member in group.members"
            :key="member.user_id"
            class="min-h-11 shrink-0 rounded-full border px-4 py-2 text-sm font-medium transition"
            :class="
              activeMember === member.user_id
                ? 'border-brand-600 bg-brand-600 text-white'
                : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
            "
            @click="activeMember = member.user_id"
          >
            {{ member.name }}
          </button>
        </div>

        <!--
          What the person on the tab owes. With only one member the list
          below says it already, so the panel is left out.
        -->
        <div v-if="shown && (isHostPays && group.members.length > 1)" class="mt-3 rounded-xl bg-ink-50 p-3">
          <div class="flex items-baseline justify-between gap-3">
            <p class="min-w-0 truncate text-sm font-medium text-ink-900">
              {{ shown.name }}
              <span v-if="shown.is_host" class="text-xs text-ink-500">
                · {{ i18n.t('group.host') }}
              </span>
            </p>
            <p class="shrink-0 text-sm font-semibold tabular-nums text-ink-900">
              {{ format(shown.owed_twd) }}
            </p>
          </div>

          <ul v-if="shown.items.length" class="mt-2 space-y-1">
            <li
              v-for="item in shown.items"
              :key="`${item.name_en}-${item.quantity}`"
              class="flex items-baseline justify-between gap-3 text-sm text-ink-600"
            >
              <span class="min-w-0 truncate">
                {{ item.quantity }} × {{ i18n.pick(item.name_en, item.name_zh) }}
              </span>
              <span class="shrink-0 tabular-nums">{{ format(item.line_total_twd) }}</span>
            </li>
          </ul>

          <!-- The tick: the member says they have paid the host back -->
          <button
            v-if="isHostPays && shown.is_viewer && shown.status === 'paid'"
            class="mt-3 flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border px-3 py-2 text-sm font-medium transition"
            :class="
              shown.repaid_at
                ? 'border-emerald-300 bg-emerald-50 text-emerald-800'
                : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
            "
            :disabled="busy"
            @click="repay"
          >
            <span aria-hidden="true">{{ shown.repaid_at ? '✓' : '○' }}</span>
            {{ shown.repaid_at ? i18n.t('group.repaid') : i18n.t('group.markRepaid') }}
          </button>
        </div>

        <!-- The list, so everyone can see who has paid -->
        <ul class="mt-3 space-y-2">
          <li
            v-for="member in group.members"
            :key="member.user_id"
            class="flex items-center justify-between gap-3 text-sm"
          >
            <span class="min-w-0 truncate text-ink-700">
              {{ member.name }}
              <span v-if="member.is_host" class="text-xs text-ink-500">
                · {{ i18n.t('group.host') }}
              </span>
            </span>
            <span class="flex shrink-0 items-center gap-2">
              <span v-if="member.owed_twd" class="tabular-nums text-ink-600">
                {{ format(member.owed_twd) }}
              </span>
              <span
                v-if="isHostPays && member.repaid_at"
                class="text-xs font-medium text-emerald-700"
              >
                {{ i18n.t('group.repaidShort') }}
              </span>
              <AppBadge
                :tone="
                  member.status === 'paid'
                    ? 'success'
                    : member.status === 'excluded'
                      ? 'danger'
                      : 'neutral'
                "
              >
                {{
                  member.status === 'paid'
                    ? i18n.t('group.paid')
                    : member.status === 'excluded'
                      ? i18n.t('group.excluded')
                      : i18n.t('group.notPaid')
                }}
              </AppBadge>
            </span>
          </li>
        </ul>
      </div>

      <!-- What I have put in -->
      <div v-if="group.is_member" class="card p-4">
        <h2 class="text-sm font-semibold text-ink-900">{{ i18n.t('group.yourOrder') }}</h2>

        <ul v-if="cart?.items.length" class="mt-3 space-y-1">
          <li
            v-for="item in cart.items"
            :key="item.id"
            class="flex items-baseline justify-between gap-3 text-sm text-ink-700"
          >
            <span class="min-w-0 truncate">
              {{ item.quantity }} × {{ i18n.pick(item.name_en, item.name_zh) }}
            </span>
            <span class="shrink-0 tabular-nums text-ink-600">{{ format(item.line_total_twd) }}</span>
          </li>
        </ul>
        <p v-else class="mt-2 text-sm text-ink-500">{{ i18n.t('group.nothingYet') }}</p>

        <div class="mt-4 flex items-center justify-between gap-3">
          <p class="text-sm text-ink-600">
            {{ i18n.t('common.total') }}
            <span class="font-semibold tabular-nums text-ink-900">
              {{ format(cart?.total_twd ?? 0) }}
            </span>
          </p>
          <RouterLink
            v-if="group.stall_id"
            :to="{ path: `/stalls/${group.stall_id}`, query: { group: group.code } }"
            class="rounded-xl border border-ink-200 px-3 py-2 text-sm font-medium text-ink-700 hover:bg-ink-50"
          >
            {{ i18n.t('group.addDishes') }}
          </RouterLink>
        </div>
      </div>

      <!-- The total of the group, in my-treat mode -->
      <div v-if="isHostPays" class="card p-4">
        <div class="flex items-baseline justify-between gap-3">
          <p class="text-sm text-ink-600">{{ i18n.t('group.groupTotal') }}</p>
          <p class="text-lg font-semibold tabular-nums text-ink-900">
            {{ format(group.owed_total_twd) }}
          </p>
        </div>
        <p class="mt-2 text-xs text-ink-500">{{ i18n.t('group.repayHint') }}</p>
      </div>

      <p v-if="error" class="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">
        {{ error }}
      </p>

      <!-- The buttons -->
      <div class="space-y-2">
        <!-- How to pay: LINE Pay, or cash at the counter -->
        <div v-if="group.can_pay" class="grid grid-cols-2 gap-2">
          <button
            class="rounded-xl border p-3 text-left transition"
            :class="
              paymentMethod === 'linepay'
                ? 'border-brand-600 bg-brand-50'
                : 'border-ink-200 hover:bg-ink-50'
            "
            @click="paymentMethod = 'linepay'"
          >
            <span class="block text-sm font-medium text-ink-900">LINE Pay</span>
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
            <span class="block text-sm font-medium text-ink-900">
              {{ i18n.t('checkout.cash') }}
            </span>
          </button>
        </div>

        <AppButton
          v-if="group.can_pay"
          size="lg"
          block
          :loading="busy"
          @click="checkout"
        >
          {{ isHostPays ? i18n.t('group.payForAll') : i18n.t('group.payMyShare') }}
        </AppButton>

        <div class="flex gap-2">
          <AppButton
            v-if="group.is_member && group.status === 'open'"
            variant="secondary"
            class="flex-1"
            :loading="busy"
            @click="leave"
          >
            {{ i18n.t('group.leave') }}
          </AppButton>

          <AppButton
            v-if="group.can_cancel"
            variant="danger"
            class="flex-1"
            :loading="busy"
            @click="cancel"
          >
            {{ i18n.t('group.cancel') }}
          </AppButton>
        </div>
      </div>
    </template>
  </section>
</template>
