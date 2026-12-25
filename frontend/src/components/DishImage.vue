<script setup lang="ts">
import { computed } from 'vue'

import { gradientFor, imageSrcset, imageUrl } from '@/api/media'

/**
 * The picture of a dish or a stall.
 *
 * With a photo it is an `<img>` that is lazy, decoded off the main thread
 * and served in two sizes, inside a box of a fixed ratio so the text around
 * it never jumps while the picture loads.
 *
 * Without a photo it is a gradient drawn inline: no request at all, so
 * there is nothing to wait for.
 *
 * There is no way to open it fullscreen -- that is deliberate.
 */
const props = withDefaults(
  defineProps<{
    src?: string | null
    alt?: string
    /** The id the placeholder colour is picked from. */
    id?: number | null
    /** The name, used when there is no id. */
    seed?: string
    /** The shape of the box. */
    ratio?: 'square' | 'photo' | 'wide'
    /** Fill the parent instead of taking a ratio of your own. */
    fill?: boolean
    rounded?: string
  }>(),
  { src: null, alt: '', id: null, seed: '', ratio: 'photo', fill: false, rounded: 'rounded-card' },
)

const gradient = computed(() => gradientFor(props.id, props.seed || props.alt || 'OrderUp'))
const gradientId = computed(() => `g-${Math.random().toString(36).slice(2, 9)}`)

const ratioClass = computed(
  () =>
    ({
      square: 'aspect-square',
      photo: 'aspect-[4/3]',
      wide: 'aspect-[16/9]',
    })[props.ratio],
)

/**
 * The box. When it fills its parent it takes no ratio of its own: an aspect
 * ratio on a box with all four offsets set makes the browser use the ratio
 * instead of filling, and the picture comes out narrower than the screen.
 */
const rootClasses = computed(() =>
  props.fill
    ? 'absolute inset-0 size-full overflow-hidden bg-ink-100'
    : `relative overflow-hidden bg-ink-100 ${ratioClass.value} ${props.rounded}`,
)

const large = computed(() => imageUrl(props.src, 960))
const srcset = computed(() => imageSrcset(props.src))
</script>

<template>
  <div :class="rootClasses">
    <img
      v-if="src"
      :src="large"
      :srcset="srcset"
      sizes="(max-width: 640px) 50vw, (max-width: 1024px) 33vw, 380px"
      :alt="alt"
      loading="lazy"
      decoding="async"
      width="960"
      height="720"
      class="size-full object-cover"
    />

    <!--
      The svg is positioned rather than sized: an svg with a viewBox has an
      intrinsic ratio, so a height would make the width shrink to that ratio
      instead of filling the box.
    -->
    <svg
      v-else
      viewBox="0 0 400 300"
      preserveAspectRatio="xMidYMid slice"
      class="absolute inset-0 size-full"
      role="img"
      :aria-label="alt"
    >
      <defs>
        <linearGradient :id="gradientId" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" :stop-color="gradient.from" />
          <stop offset="100%" :stop-color="gradient.to" />
        </linearGradient>
      </defs>
      <rect width="400" height="300" :fill="`url(#${gradientId})`" />
      <circle cx="330" cy="52" r="70" fill="#ffffff" opacity="0.16" />
      <circle cx="70" cy="268" r="52" fill="#ffffff" opacity="0.12" />
    </svg>
  </div>
</template>
