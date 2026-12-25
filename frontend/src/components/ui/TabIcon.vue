<script setup lang="ts">
/** The four tab icons, drawn inline so the bundle carries no icon package. */
defineProps<{ name: 'home' | 'cart' | 'orders' | 'me' }>()
</script>

<template>
  <svg
    class="size-5"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.8"
    aria-hidden="true"
  >
    <template v-if="name === 'home'">
      <path d="M3 10.5 12 3l9 7.5" stroke-linecap="round" stroke-linejoin="round" />
      <path d="M5.5 9.5V20h13V9.5" stroke-linecap="round" stroke-linejoin="round" />
    </template>

    <template v-else-if="name === 'cart'">
      <path
        d="M3 4h2l2.4 11.2a2 2 0 0 0 2 1.6h7.7a2 2 0 0 0 2-1.5L21 8H6"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <circle cx="10" cy="20" r="1.2" />
      <circle cx="18" cy="20" r="1.2" />
    </template>

    <template v-else-if="name === 'orders'">
      <path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3Z" stroke-linejoin="round" />
      <path d="M9 8h6M9 12h6" stroke-linecap="round" />
    </template>

    <template v-else>
      <circle cx="12" cy="8" r="3.5" />
      <path d="M4.5 20a7.5 7.5 0 0 1 15 0" stroke-linecap="round" />
    </template>
  </svg>
</template>
