<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

/** A black hole with a spinning accretion disk that pulls binary digits in. Decorative only:
 * it pauses off screen and in hidden tabs, and stays still for reduced motion. */
interface Digit {
  angle: number
  radius: number
  speed: number
  bit: '0' | '1'
}

const HORIZON = 38
const DIGITS = 30

const svg = ref<SVGSVGElement>()
const digits = ref<Digit[]>(Array.from({ length: DIGITS }, (_, i) => spawn(i)))
const running = ref(false)
let frame = 0
let last = 0
let onScreen = false
let observer: IntersectionObserver | undefined

function spawn(seed = Math.random() * DIGITS): Digit {
  const r = Math.abs(Math.sin(seed * 12.9898) * 43758.5453) % 1
  return {
    angle: r * Math.PI * 2,
    radius: HORIZON + 10 + ((seed * 37) % 130),
    speed: 0.6 + r * 0.8,
    bit: r < 0.5 ? '0' : '1',
  }
}

function x(d: Digit): number {
  return Math.cos(d.angle) * d.radius
}

function y(d: Digit): number {
  return Math.sin(d.angle) * d.radius * 0.42 + 4
}

/** 0 at the event horizon, 1 far away: digits shrink and dim as they fall in. */
function depth(d: Digit): number {
  return Math.max(0, Math.min(1, (d.radius - HORIZON) / 120))
}

function step(now: number): void {
  const dt = Math.min(50, now - (last || now))
  last = now
  for (const d of digits.value) {
    d.angle += dt * 0.0009 * d.speed * (160 / d.radius)
    d.radius -= dt * 0.012 * d.speed * (1 + (160 - d.radius) / 80)
    if (d.radius < HORIZON) Object.assign(d, spawn(), { radius: 150 + Math.random() * 30 })
  }
  frame = requestAnimationFrame(step)
}

function update(): void {
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  const shouldRun = onScreen && !document.hidden && !reduced
  if (shouldRun === running.value) return
  running.value = shouldRun
  if (shouldRun) {
    last = 0
    frame = requestAnimationFrame(step)
  } else {
    cancelAnimationFrame(frame)
  }
}

onMounted(() => {
  document.addEventListener('visibilitychange', update)
  if (typeof IntersectionObserver === 'undefined' || !svg.value) return
  observer = new IntersectionObserver(([entry]) => {
    onScreen = entry?.isIntersecting ?? false
    update()
  })
  observer.observe(svg.value)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  document.removeEventListener('visibilitychange', update)
  cancelAnimationFrame(frame)
})
</script>

<template>
  <svg
    ref="svg"
    aria-hidden="true"
    viewBox="-150 -100 300 200"
    class="black-hole"
    :class="{ 'is-running': running }"
  >
    <text
      v-for="(d, i) in digits"
      :key="i"
      :x="x(d).toFixed(1)"
      :y="y(d).toFixed(1)"
      :font-size="(5 + depth(d) * 7).toFixed(1)"
      :opacity="(0.15 + depth(d) * 0.85).toFixed(2)"
      :fill="depth(d) < 0.25 ? '#f5b83d' : '#76808b'"
      font-family="'JetBrains Mono Variable', monospace"
      text-anchor="middle"
    >{{ d.bit }}</text>
    <g transform="scale(1,0.28)">
      <g class="spin slow"><circle
        r="120"
        fill="none"
        stroke="#f5b83d"
        stroke-width="2"
        stroke-dasharray="4 14"
        opacity="0.35"
      /></g>
      <g class="spin"><circle
        r="92"
        fill="none"
        stroke="#f5b83d"
        stroke-width="6"
        stroke-dasharray="30 10 8 12"
        opacity="0.6"
      /></g>
      <g class="spin"><circle
        r="68"
        fill="none"
        stroke="#ffc95c"
        stroke-width="5"
        stroke-dasharray="60 8 20 6"
        opacity="0.9"
      /></g>
    </g>
    <circle
      r="40"
      fill="none"
      stroke="#ffc95c"
      stroke-width="1.2"
      opacity="0.8"
    />
    <circle
      r="38"
      fill="#000"
    />
    <g transform="scale(1,0.28)">
      <path
        d="M-92 0 A92 92 0 0 1 92 0"
        fill="none"
        stroke="#ffc95c"
        stroke-width="6"
        opacity="0.9"
      />
    </g>
  </svg>
</template>

<style scoped>
.spin {
  transform-origin: 0 0;
  animation: spin 6s linear infinite paused;
}

.spin.slow {
  animation-duration: 10s;
  animation-direction: reverse;
}

.is-running .spin {
  animation-play-state: running;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
