<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import { useGroupStore } from '@/stores/groups'
import { useI18nStore } from '@/stores/i18n'
import { useRealtimeStore } from '@/stores/realtime'
import { useSessionStore } from '@/stores/session'

/** The profile: who you are, and the things you can change. */
const session = useSessionStore()
const realtime = useRealtimeStore()
const i18n = useI18nStore()
const groups = useGroupStore()
const router = useRouter()

const user = computed(() => session.user)

async function signOut(): Promise<void> {
  await session.signOut()
  await router.push('/signin')
}

onMounted(async () => {
  await groups.load()
})
</script>

<template>
  <section class="space-y-4">
    <!-- Who you are -->
    <div class="card p-5">
      <h2 class="text-lg font-semibold text-ink-900">{{ user?.name || user?.email }}</h2>
      <p class="mt-0.5 text-[15px] text-ink-500">{{ user?.email }}</p>
      <p class="mt-2 inline-flex rounded-full bg-brand-50 px-2.5 py-1 text-xs font-medium text-brand-700">
        {{ user?.role }}
      </p>
    </div>

    <!-- The language -->
    <div class="card p-5">
      <h3 class="text-sm font-semibold text-ink-900">{{ i18n.t('common.language') }}</h3>
      <div class="mt-3 flex gap-2">
        <button
          class="min-h-11 flex-1 rounded-xl border px-4 py-2 text-sm font-medium transition"
          :class="
            !i18n.isZh
              ? 'border-brand-600 bg-brand-600 text-white'
              : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
          "
          @click="i18n.setLang('en')"
        >
          English
        </button>
        <button
          class="min-h-11 flex-1 rounded-xl border px-4 py-2 text-sm font-medium transition"
          :class="
            i18n.isZh
              ? 'border-brand-600 bg-brand-600 text-white'
              : 'border-ink-200 bg-white text-ink-700 hover:bg-ink-50'
          "
          @click="i18n.setLang('zh_TW')"
        >
          中文
        </button>
      </div>
    </div>

    <!-- Your cash status -->
    <div class="card p-5">
      <h3 class="text-sm font-semibold text-ink-900">{{ i18n.t('me.cash') }}</h3>
      <p
        class="mt-2 text-[15px]"
        :class="user?.cash_banned ? 'text-rose-700' : 'text-ink-600'"
      >
        {{
          user?.cash_banned
            ? i18n.t('me.cashBlocked')
            : i18n.t('me.cashAllowed', { count: user?.no_show_count ?? 0 })
        }}
      </p>
    </div>

    <!-- Your group orders -->
    <div class="card p-5">
      <div class="flex items-start justify-between gap-3">
        <h3 class="text-sm font-semibold text-ink-900">{{ i18n.t('me.groups') }}</h3>
        <RouterLink
          to="/groups/new"
          class="shrink-0 rounded-lg border border-ink-200 px-3 py-1.5 text-sm font-medium text-ink-700 transition hover:bg-ink-50"
        >
          {{ i18n.t('group.start') }}
        </RouterLink>
      </div>

      <ul v-if="groups.groups.length" class="mt-3 space-y-2">
        <li v-for="group in groups.groups" :key="group.code">
          <RouterLink
            :to="`/groups/${group.code}`"
            class="flex min-h-11 items-center justify-between gap-3 rounded-xl border border-ink-100 px-3 py-2 transition hover:bg-ink-50"
          >
            <span class="min-w-0">
              <span class="block truncate text-[15px] font-medium text-ink-900">
                {{ i18n.pick(group.stall_name_en, group.stall_name_zh) }}
              </span>
              <span class="block truncate text-xs text-ink-500">
                {{ i18n.pick(group.canteen_name_en, group.canteen_name_zh) }}
                ·
                {{ i18n.t('group.members', { count: group.member_count }) }}
              </span>
            </span>
            <AppBadge
              :tone="group.is_open ? 'success' : group.status === 'completed' ? 'info' : 'neutral'"
            >
              {{ i18n.t(`group.status.${group.status}`) }}
            </AppBadge>
          </RouterLink>
        </li>
      </ul>
      <p v-else class="mt-2 text-[15px] text-ink-500">
        {{ i18n.t('group.noneHint') }}
      </p>
    </div>

    <!-- The connection -->
    <div class="card p-5">
      <h3 class="text-sm font-semibold text-ink-900">{{ i18n.t('me.connection') }}</h3>
      <p class="mt-2 text-[15px]" :class="realtime.connected ? 'text-emerald-700' : 'text-ink-500'">
        {{ i18n.t(realtime.connected ? 'me.connected' : 'me.disconnected') }}
      </p>
    </div>

    <!-- Out -->
    <AppButton variant="secondary" block @click="signOut">
      {{ i18n.t('nav.signOut') }}
    </AppButton>
  </section>
</template>
