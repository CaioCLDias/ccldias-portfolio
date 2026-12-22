<script setup lang="ts">
/**
 * A section heading with a line of code above it, such as `@featured` or `def experience():`.
 * The code is decoration: screen readers hear only the heading.
 */
withDefaults(defineProps<{ code: string; id?: string; level?: 'h1' | 'h2' }>(), { id: undefined, level: 'h2' })
</script>

<template>
  <div class="mb-4">
    <p
      aria-hidden="true"
      class="mb-1 select-none font-mono text-sm text-accent/80"
    >
      {{ code }}
    </p>
    <component
      :is="level"
      :id="id"
      class="font-bold text-gray-50"
      :class="level === 'h1' ? 'text-4xl md:text-5xl' : 'text-3xl'"
    >
      <slot />
    </component>
  </div>
</template>
