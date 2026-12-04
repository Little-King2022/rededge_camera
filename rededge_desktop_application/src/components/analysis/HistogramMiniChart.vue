<template>
  <div ref="wrapRef" class="hist-mini-wrap" :style="{ '--hist-accent': color }">
    <template v-if="bars.length > 0">
      <svg
        :width="svgWidth"
        :height="height"
        :viewBox="`0 0 ${svgWidth} ${height}`"
        class="hist-svg"
        @mouseleave="hoveredIdx = -1"
      >
        <defs>
          <linearGradient :id="gradId" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" :stop-color="color" stop-opacity="0.88" />
            <stop offset="100%" :stop-color="color" stop-opacity="0.32" />
          </linearGradient>
        </defs>

        <!-- Baseline & subtle horizontal guide -->
        <line
          :x1="pad.left"
          :y1="pad.top + plotH / 2"
          :x2="svgWidth - pad.right"
          :y2="pad.top + plotH / 2"
          stroke="#edf2ef"
          stroke-dasharray="3 3"
          stroke-width="1"
        />
        <line
          :x1="pad.left"
          :y1="pad.top + plotH"
          :x2="svgWidth - pad.right"
          :y2="pad.top + plotH"
          stroke="#d8e2dc"
          stroke-width="1"
        />

        <!-- Histogram bars -->
        <g v-for="(bar, idx) in bars" :key="idx">
          <rect
            :x="bar.x"
            :y="bar.y"
            :width="bar.w"
            :height="bar.h"
            :rx="Math.min(2.5, bar.w / 2)"
            :fill="hoveredIdx === idx ? color : `url(#${gradId})`"
            :opacity="hoveredIdx === -1 || hoveredIdx === idx ? 1 : 0.55"
            class="hist-bar"
          />
          <!-- Invisible full-height hit target for smooth hover -->
          <rect
            :x="bar.hitX"
            :y="pad.top"
            :width="bar.hitW"
            :height="plotH"
            fill="transparent"
            style="cursor: crosshair"
            @mouseenter="hoveredIdx = idx"
          />
        </g>

        <!-- Mean vertical dashed line -->
        <g v-if="meanX !== null">
          <line
            :x1="meanX"
            :y1="pad.top - 2"
            :x2="meanX"
            :y2="pad.top + plotH"
            stroke="#d97706"
            stroke-width="1.6"
            stroke-dasharray="4 3"
          />
          <circle :cx="meanX" :cy="pad.top + 3" r="3" fill="#d97706" />
          <text
            :x="meanLabelAnchor.x"
            :y="pad.top + 9"
            :text-anchor="meanLabelAnchor.anchor"
            fill="#b45309"
            font-size="10.5"
            font-weight="600"
          >
            均值 {{ formatNum(mean) }}
          </text>
        </g>

        <!-- X-axis min / mid / max labels -->
        <text
          :x="pad.left"
          :y="height - 4"
          text-anchor="start"
          fill="#7b8e84"
          font-size="10.5"
        >
          {{ formatNum(domainMin) }}{{ unit ? ` ${unit}` : '' }}
        </text>
        <text
          :x="pad.left + plotW / 2"
          :y="height - 4"
          text-anchor="middle"
          fill="#94a39b"
          font-size="10"
        >
          {{ formatNum((domainMin + domainMax) / 2) }}
        </text>
        <text
          :x="svgWidth - pad.right"
          :y="height - 4"
          text-anchor="end"
          fill="#7b8e84"
          font-size="10.5"
        >
          {{ formatNum(domainMax) }}{{ unit ? ` ${unit}` : '' }}
        </text>
      </svg>

      <!-- Floating Hover Tooltip -->
      <div
        v-if="hoveredBar"
        class="hist-tooltip"
        :style="tooltipStyle"
      >
        <div class="hist-tt-range">
          区间: [{{ formatNum(hoveredBar.low) }}, {{ formatNum(hoveredBar.high) }})
        </div>
        <div class="hist-tt-count">
          像元数: <strong>{{ hoveredBar.count.toLocaleString() }}</strong>
          <span class="hist-tt-pct">({{ hoveredBar.pct }}%)</span>
        </div>
      </div>
    </template>

    <div v-else class="hist-empty" :style="{ height: `${height}px` }">
      <span>暂无像元分布直方图数据</span>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'

const props = defineProps({
  histogram: {
    type: Object,
    default: null
  },
  mean: {
    type: Number,
    default: null
  },
  color: {
    type: String,
    default: '#2d6a4f'
  },
  height: {
    type: Number,
    default: 118
  },
  unit: {
    type: String,
    default: ''
  }
})

const gradId = `histGrad_${Math.random().toString(36).slice(2, 9)}`
const wrapRef = ref(null)
const containerWidth = ref(340)
const hoveredIdx = ref(-1)

let resizeObserver = null

onMounted(() => {
  if (wrapRef.value) {
    const w = wrapRef.value.clientWidth
    if (w > 80) containerWidth.value = w
    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver((entries) => {
        for (const entry of entries) {
          const nw = Math.floor(entry.contentRect.width)
          if (nw > 80) containerWidth.value = nw
        }
      })
      resizeObserver.observe(wrapRef.value)
    }
  }
})

onBeforeUnmount(() => {
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
})

const pad = { top: 16, right: 10, bottom: 20, left: 10 }
const svgWidth = computed(() => Math.max(160, containerWidth.value))
const plotW = computed(() => Math.max(80, svgWidth.value - pad.left - pad.right))
const plotH = computed(() => Math.max(40, props.height - pad.top - pad.bottom))

const normalizedBins = computed(() => {
  const counts = Array.isArray(props.histogram?.counts) ? props.histogram.counts : []
  const bins = Array.isArray(props.histogram?.bins) ? props.histogram.bins : []
  if (counts.length === 0 || bins.length === 0) return []

  const total = counts.reduce((acc, v) => acc + (Number(v) || 0), 0) || 1
  const n = counts.length
  const list = []

  for (let i = 0; i < n; i++) {
    const c = Math.max(0, Number(counts[i]) || 0)
    let low = Number(bins[i])
    let high = i + 1 < bins.length ? Number(bins[i + 1]) : low
    if (!Number.isFinite(low)) low = i
    if (!Number.isFinite(high)) high = low + 1
    if (bins.length === counts.length && n > 1) {
      const step = i < n - 1 ? (Number(bins[i + 1]) - low) : (low - Number(bins[i - 1]))
      high = low + (Number.isFinite(step) ? step : 0)
    }
    list.push({
      low,
      high,
      count: c,
      pct: ((c / total) * 100).toFixed(1)
    })
  }
  return list
})

const domainMin = computed(() => {
  if (normalizedBins.value.length === 0) return 0
  return normalizedBins.value[0].low
})

const domainMax = computed(() => {
  if (normalizedBins.value.length === 0) return 1
  return normalizedBins.value[normalizedBins.value.length - 1].high
})

const bars = computed(() => {
  const items = normalizedBins.value
  if (items.length === 0) return []
  const maxCount = Math.max(...items.map(d => d.count), 1)
  const stepW = plotW.value / items.length
  const gap = stepW > 8 ? 2 : 1
  const barW = Math.max(1.5, stepW - gap)

  return items.map((item, idx) => {
    const ratio = item.count / maxCount
    const h = item.count > 0 ? Math.max(2, ratio * (plotH.value - 8)) : 0
    const hitX = pad.left + idx * stepW
    return {
      ...item,
      x: hitX + gap / 2,
      y: pad.top + plotH.value - h,
      w: barW,
      h,
      hitX,
      hitW: stepW
    }
  })
})

const meanX = computed(() => {
  const m = Number(props.mean)
  if (!Number.isFinite(m) || normalizedBins.value.length === 0) return null
  const min = domainMin.value
  const max = domainMax.value
  if (max <= min) return pad.left + plotW.value / 2
  const clamped = Math.max(min, Math.min(max, m))
  return pad.left + ((clamped - min) / (max - min)) * plotW.value
})

const meanLabelAnchor = computed(() => {
  if (meanX.value === null) return { x: 0, anchor: 'start' }
  if (meanX.value > svgWidth.value - 88) {
    return { x: meanX.value - 5, anchor: 'end' }
  }
  return { x: meanX.value + 5, anchor: 'start' }
})

const hoveredBar = computed(() => {
  if (hoveredIdx.value < 0 || hoveredIdx.value >= bars.value.length) return null
  return bars.value[hoveredIdx.value]
})

const tooltipStyle = computed(() => {
  const b = hoveredBar.value
  if (!b) return {}
  const centerX = b.x + b.w / 2
  const flipLeft = centerX > svgWidth.value * 0.62
  return {
    left: flipLeft ? 'auto' : `${Math.max(6, centerX + 8)}px`,
    right: flipLeft ? `${Math.max(6, svgWidth.value - centerX + 8)}px` : 'auto',
    top: '6px'
  }
})

function formatNum(val) {
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  if (Math.abs(n) >= 100) return n.toFixed(1)
  if (Math.abs(n) >= 10) return n.toFixed(2)
  return n.toFixed(3)
}
</script>

<style scoped>
.hist-mini-wrap {
  position: relative;
  width: 100%;
  user-select: none;
}

.hist-svg {
  display: block;
  width: 100%;
  overflow: visible;
}

.hist-bar {
  transition: opacity 0.14s ease, fill 0.14s ease;
}

.hist-tooltip {
  position: absolute;
  z-index: 20;
  pointer-events: none;
  background: rgba(22, 36, 29, 0.92);
  color: #ffffff;
  padding: 5px 9px;
  border-radius: 6px;
  font-size: 11.5px;
  line-height: 1.45;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.16);
  white-space: nowrap;
}

.hist-tt-range {
  color: #b7e4c7;
  font-family: 'SFMono-Regular', Consolas, monospace;
  font-size: 11px;
}

.hist-tt-pct {
  color: rgba(255, 255, 255, 0.72);
  margin-left: 4px;
}

.hist-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px dashed var(--agy-border);
  border-radius: 8px;
  background: var(--agy-surface-subtle);
  color: var(--agy-text-muted);
  font-size: 12px;
}
</style>
