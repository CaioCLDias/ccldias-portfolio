<script setup lang="ts">
export interface TimelineEntry {
  key: string
  title: string
  subtitle: string
  period: string
  text: string
}

defineProps<{ entries: TimelineEntry[] }>()
</script>

<template>
  <ol class="timeline">
    <li
      v-for="entry in entries"
      :key="entry.key"
      class="timeline-item"
    >
      <h3 class="text-2xl font-bold text-gray-50">
        {{ entry.title }}
      </h3>
      <p class="text-lg">
        {{ entry.subtitle }}
      </p>
      <p class="font-mono text-sm text-gray-400">
        {{ entry.period }}
      </p>
      <p
        v-if="entry.text"
        class="mt-1 text-lg text-gray-100"
      >
        {{ entry.text }}
      </p>
    </li>
  </ol>
</template>

<style scoped>
.timeline {
  @apply my-5 space-y-5;
}
.timeline-item {
  @apply relative border-l-2 border-accent pl-10;
}
.timeline-item::before {
  content: '';
  @apply absolute -left-[7px] top-1 h-3 w-3 rounded-full bg-accent;
}
</style>
