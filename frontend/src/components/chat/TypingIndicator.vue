<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <p class="flex items-end gap-1 text-gray-400">
    <span class="sr-only">{{ t('chat.writing') }}</span>
    <span
      aria-hidden="true"
      class="motion-safe:animate-pulse"
      data-testid="typing-label"
    >{{ t('chat.purring') }}</span>
    <span
      aria-hidden="true"
      class="mb-1.5 flex gap-1"
    >
      <span
        v-for="dot in 3"
        :key="dot"
        class="typing-dot h-1 w-1 rounded-full bg-accent"
        :style="{ animationDelay: `${(dot - 1) * 150}ms` }"
      />
    </span>
  </p>
</template>

<style scoped>
@media (prefers-reduced-motion: no-preference) {
  .typing-dot {
    animation: typing-dot 1s ease-in-out infinite;
  }
}

@keyframes typing-dot {
  0%,
  60%,
  100% {
    transform: translateY(0);
    opacity: 0.4;
  }
  30% {
    transform: translateY(-4px);
    opacity: 1;
  }
}
</style>
