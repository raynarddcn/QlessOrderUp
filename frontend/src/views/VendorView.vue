<script setup lang="ts">
import { useSessionStore } from '@/stores/session'

const session = useSessionStore()
</script>

<template>
  <section class="card p-6">
    <h1 class="text-xl font-semibold tracking-tight">Vendor</h1>
    <p class="mt-1 text-sm text-slate-600">
      Signed in as {{ session.user?.email }}.
    </p>
    <p class="mt-4 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-600">
      The order queue and menu management arrive in milestone M2 and M4.
    </p>
  </section>
</template>
