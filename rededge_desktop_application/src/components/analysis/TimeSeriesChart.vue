<template>
  <div ref="containerRef" class="ts-chart-wrap">
    <template v-if="hasAnyPoints">
      <svg
        :width="svgWidth"
        :height="height"
        :viewBox="`0 0 ${svgWidth} ${height}`"
        class="ts-svg"
        @mousemove="handleMouseMove"
        @mouseleave="handleMouseLeave"
        @click="handleSvgClick"
      >
        <defs>
          <clipPath :id="clipId">
            <rect :x="pad.left - 8" :y="pad.top - 8" :width="plotW + 16" :height="plotH + 16" />
          </clipPath>
        </defs>

        <!-- Plot background subtle tint -->
        <rect
          :x="pad.left"
          :y="pad.top"
          :width="plotW"
          :height="plotH"
          rx="6"
          fill="#fbfdfc"
        />

        <!-- Y-axis gridlines & labels -->
        <g v-for="(tick, tIdx) in yTicks" :key="`y-${tIdx}`">
          <line
            :x1="pad.left"
            :y1="tick.y"
            :x2="svgWidth - pad.right"
            :y2="tick.y"
            :stroke="tIdx === 0 ? '#cfdbd4' : '#e8efeb'"
            :stroke-dasharray="tIdx === 0 ? 'none' : '4 3'"
            stroke-width="1"
          />
          <text
            :x="pad.left - 10"
            :y="tick.y + 4"
            text-anchor="end"
            fill="#64786e"
            font-size="11"
            class="ts-num-text"
          >
            {{ tick.label }}
          </text>
        </g>

        <!-- Growth stage vertical dashed markers & pill badges -->
        <template v-if="showStageLabels">
          <g v-for="marker in stageMarkers" :key="`st-${marker.slotIdx}`">
            <line
              :x1="marker.x"
              :y1="pad.top"
              :x2="marker.x"
              :y2="pad.top + plotH"
              stroke="#95d5b2"
              stroke-width="1.2"
              stroke-dasharray="3 3"
              opacity="0.85"
            />
            <g :transform="`translate(${marker.pillX}, ${pad.top - 22})`">
              <rect
                :x="-marker.pillW / 2"
                y="0"
                :width="marker.pillW"
                height="18"
                rx="9"
                fill="#e9f5ee"
                stroke="#b7e4c7"
                stroke-width="1"
              />
              <text
                x="0"
                y="12.5"
                text-anchor="middle"
                fill="#1f5c41"
                font-size="10.5"
                font-weight="600"
              >
                {{ marker.stage }}
              </text>
            </g>
          </g>
        </template>

        <!-- Clipped Data Layer: Std Confidence Bands + Series Curves -->
        <g :clip-path="`url(#${clipId})`">
          <template v-for="s in plottedSeries" :key="`band-${s.id}`">
            <!-- Multi-point translucent mean ± std polygon -->
            <polygon
              v-if="showStdBand && s.stdPolygon"
              :points="s.stdPolygon"
              :fill="s.color"
              fill-opacity="0.13"
            />
            <polyline
              v-if="showStdBand && s.upperLine"
              :points="s.upperLine"
              fill="none"
              :stroke="s.color"
              stroke-opacity="0.3"
              stroke-width="1"
              stroke-dasharray="3 3"
            />
            <polyline
              v-if="showStdBand && s.lowerLine"
              :points="s.lowerLine"
              fill="none"
              :stroke="s.color"
              stroke-opacity="0.3"
              stroke-width="1"
              stroke-dasharray="3 3"
            />

            <!-- Single-point error bar when series has only 1 point with std -->
            <g v-if="showStdBand && s.singleErrorBar">
              <line
                :x1="s.singleErrorBar.x"
                :y1="s.singleErrorBar.yTop"
                :x2="s.singleErrorBar.x"
                :y2="s.singleErrorBar.yBot"
                :stroke="s.color"
                stroke-width="1.8"
                stroke-opacity="0.55"
              />
              <line
                :x1="s.singleErrorBar.x - 6"
                :y1="s.singleErrorBar.yTop"
                :x2="s.singleErrorBar.x + 6"
                :y2="s.singleErrorBar.yTop"
                :stroke="s.color"
                stroke-width="1.8"
                stroke-opacity="0.55"
              />
              <line
                :x1="s.singleErrorBar.x - 6"
                :y1="s.singleErrorBar.yBot"
                :x2="s.singleErrorBar.x + 6"
                :y2="s.singleErrorBar.yBot"
                :stroke="s.color"
                stroke-width="1.8"
                stroke-opacity="0.55"
              />
            </g>

            <!-- Smooth Catmull-Rom / cubic path or crisp polyline -->
            <path
              v-if="s.smoothPath"
              :d="s.smoothPath"
              fill="none"
              :stroke="s.color"
              stroke-width="2.6"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </template>
        </g>

        <!-- Hover Vertical Crosshair -->
        <line
          v-if="activeSlot"
          :x1="activeSlot.x"
          :y1="pad.top"
          :x2="activeSlot.x"
          :y2="pad.top + plotH"
          stroke="#2d6a4f"
          stroke-width="1.3"
          stroke-dasharray="4 3"
          opacity="0.65"
        />

        <!-- Data Point Nodes -->
        <g v-for="s in plottedSeries" :key="`pts-${s.id}`">
          <g
            v-for="pt in s.plottedPoints"
            :key="`pt-${s.id}-${pt.slotIdx}`"
            class="ts-node-group"
            @click.stop="emit('select-point', pt.raw)"
          >
            <!-- Hover halo -->
            <circle
              v-if="hoveredSlotIdx === pt.slotIdx"
              :cx="pt.x"
              :cy="pt.y"
              r="9"
              :fill="s.color"
              fill-opacity="0.18"
            />
            <circle
              :cx="pt.x"
              :cy="pt.y"
              :r="hoveredSlotIdx === pt.slotIdx ? 5.2 : 4"
              fill="#ffffff"
              :stroke="s.color"
              :stroke-width="hoveredSlotIdx === pt.slotIdx ? 2.8 : 2.2"
            />
          </g>
        </g>

        <!-- X-axis date + stage labels -->
        <g v-for="slot in visibleXSlots" :key="`x-${slot.idx}`">
          <line
            :x1="slot.x"
            :y1="pad.top + plotH"
            :x2="slot.x"
            :y2="pad.top + plotH + 5"
            stroke="#b8c9bf"
            stroke-width="1"
          />
          <text
            :x="slot.x"
            :y="pad.top + plotH + 19"
            text-anchor="middle"
            :fill="hoveredSlotIdx === slot.idx ? '#16241d' : '#52665b'"
            :font-weight="hoveredSlotIdx === slot.idx ? '600' : '500'"
            font-size="11"
            class="ts-num-text"
          >
            {{ formatShortDate(slot.date) }}
          </text>
          <text
            v-if="slot.stage"
            :x="slot.x"
            :y="pad.top + plotH + 34"
            text-anchor="middle"
            fill="#7b8e84"
            font-size="10"
          >
            {{ truncateStage(slot.stage) }}
          </text>
        </g>

        <!-- Y-Axis Unit Label (top-left) -->
        <text
          v-if="primaryUnitLabel"
          :x="pad.left - 8"
          :y="pad.top - 10"
          text-anchor="end"
          fill="#7b8e84"
          font-size="10.5"
        >
          {{ primaryUnitLabel }}
        </text>
      </svg>

      <!-- Rich Floating HTML Tooltip Card -->
      <div
        v-if="activeSlot && activeTooltipItems.length > 0"
        class="ts-tooltip-card"
        :style="tooltipPosStyle"
      >
        <div class="ts-tt-header">
          <span class="ts-tt-date">{{ activeSlot.date }}</span>
          <span v-if="activeSlot.stage" class="ts-tt-stage">{{ activeSlot.stage }}</span>
        </div>

        <div class="ts-tt-body">
          <div
            v-for="item in activeTooltipItems"
            :key="item.seriesId"
            class="ts-tt-row"
          >
            <div class="ts-tt-series-line">
              <span class="ts-tt-dot" :style="{ background: item.color }" />
              <span class="ts-tt-name">{{ item.seriesName }}</span>
              <span
                v-if="item.deltaPct !== null"
                class="ts-tt-delta"
                :class="item.deltaPct > 0.05 ? 'up' : (item.deltaPct < -0.05 ? 'down' : 'flat')"
              >
                环比 {{ item.deltaPct >= 0 ? '+' : '' }}{{ item.deltaPct.toFixed(1) }}%
              </span>
            </div>

            <div class="ts-tt-metrics">
              <span class="ts-tt-main-val">
                {{ formatMetric(item.point.mean) }}
                <small v-if="hasFinite(item.point.std)">± {{ formatMetric(item.point.std) }}</small>
                <small v-if="item.unit">{{ item.unit }}</small>
              </span>
              <span v-if="hasFinite(item.point.cv)" class="ts-tt-sub">
                CV {{ formatCvPct(item.point.cv) }}
              </span>
              <span v-if="hasFinite(item.point.vegetationRatio)" class="ts-tt-sub">
                覆盖 {{ formatVegPct(item.point.vegetationRatio) }}
              </span>
            </div>
          </div>
        </div>

        <div class="ts-tt-foot">点击观测节点可检视该期成果详情</div>
      </div>
    </template>

    <!-- Crisp Empty State -->
    <div v-else class="ts-empty-state" :style="{ height: `${height}px` }">
      <svg width="64" height="48" viewBox="0 0 64 48" fill="none">
        <rect x="4" y="6" width="56" height="36" rx="6" stroke="#cfdbd4" stroke-dasharray="3 3" />
        <path
          d="M12 32 L24 22 L36 26 L52 14"
          stroke="#95d5b2"
          stroke-width="2.4"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <circle cx="12" cy="32" r="3" fill="#52b788" />
        <circle cx="24" cy="22" r="3" fill="#52b788" />
        <circle cx="36" cy="26" r="3" fill="#52b788" />
        <circle cx="52" cy="14" r="3" fill="#2d6a4f" />
      </svg>
      <div class="ts-empty-title">当前筛选条件下暂无时序观测点</div>
      <div class="ts-empty-sub">请选择已有归档记录的地块与指标，或通过光谱计算器 / 手动录入新增期次</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'

const props = defineProps({
  seriesList: {
    type: Array,
    default: () => []
  },
  showStdBand: {
    type: Boolean,
    default: true
  },
  showStageLabels: {
    type: Boolean,
    default: true
  },
  height: {
    type: Number,
    default: 300
  }
})

const emit = defineEmits(['select-point'])

const clipId = `tsClip_${Math.random().toString(36).slice(2, 9)}`
const containerRef = ref(null)
const containerWidth = ref(720)
const hoveredSlotIdx = ref(-1)
const mouseY = ref(0)

let resizeObserver = null

onMounted(() => {
  if (containerRef.value) {
    const w = containerRef.value.clientWidth
    if (w > 120) containerWidth.value = w
    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver((entries) => {
        for (const entry of entries) {
          const nw = Math.floor(entry.contentRect.width)
          if (nw > 120) containerWidth.value = nw
        }
      })
      resizeObserver.observe(containerRef.value)
    }
  }
})

onBeforeUnmount(() => {
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
})

const pad = computed(() => ({
  top: props.showStageLabels ? 34 : 18,
  right: 24,
  bottom: 44,
  left: 56
}))

const svgWidth = computed(() => Math.max(260, containerWidth.value))
const plotW = computed(() => Math.max(120, svgWidth.value - pad.value.left - pad.value.right))
const plotH = computed(() => Math.max(90, props.height - pad.value.top - pad.value.bottom))

function hasFinite(v) {
  return v !== null && v !== undefined && v !== '' && Number.isFinite(Number(v))
}

// Sanitize & chronologically sort points per series, assigning slot keys
const sanitizedSeries = computed(() => {
  return (props.seriesList || [])
    .map((s, sIdx) => {
      const validPts = (s.points || [])
        .filter(pt => pt && hasFinite(pt.mean))
        .map(pt => ({
          ...pt,
          mean: Number(pt.mean),
          std: hasFinite(pt.std) ? Math.max(0, Number(pt.std)) : null,
          dateStr: String(pt.date || '').trim() || '未知日期'
        }))
        .sort((a, b) => a.dateStr.localeCompare(b.dateStr) || ((a.id || 0) - (b.id || 0)))

      // Disambiguate if the exact same series has multiple records on the same date
      const dateCount = new Map()
      const keyedPts = validPts.map(pt => {
        const c = (dateCount.get(pt.dateStr) || 0) + 1
        dateCount.set(pt.dateStr, c)
        const slotKey = c === 1 ? pt.dateStr : `${pt.dateStr}__#${c}`
        return { ...pt, slotKey }
      })

      return {
        id: s.id ?? `s-${sIdx}`,
        name: s.name || `序列 ${sIdx + 1}`,
        color: s.color || '#2d6a4f',
        unit: s.unit || '',
        points: keyedPts
      }
    })
    .filter(s => s.points.length > 0)
})

const hasAnyPoints = computed(() => sanitizedSeries.value.length > 0)

const primaryUnitLabel = computed(() => {
  const units = [...new Set(sanitizedSeries.value.map(s => s.unit).filter(Boolean))]
  return units.length === 1 ? units[0] : ''
})

// Unified chronological X-axis slots
const xSlots = computed(() => {
  const slotMap = new Map()
  for (const s of sanitizedSeries.value) {
    for (const pt of s.points) {
      if (!slotMap.has(pt.slotKey)) {
        slotMap.set(pt.slotKey, {
          key: pt.slotKey,
          date: pt.dateStr,
          stage: pt.growthStage || ''
        })
      } else if (!slotMap.get(pt.slotKey).stage && pt.growthStage) {
        slotMap.get(pt.slotKey).stage = pt.growthStage
      }
    }
  }

  const sorted = [...slotMap.values()].sort((a, b) => a.key.localeCompare(b.key))
  const n = sorted.length
  const innerMargin = Math.min(36, plotW.value * 0.08)
  const usableW = Math.max(20, plotW.value - innerMargin * 2)

  return sorted.map((item, idx) => {
    const x = n === 1
      ? pad.value.left + plotW.value / 2
      : pad.value.left + innerMargin + (idx / (n - 1)) * usableW
    return { ...item, idx, x }
  })
})

const visibleXSlots = computed(() => {
  const all = xSlots.value
  const maxTicks = Math.max(3, Math.floor(plotW.value / 86))
  if (all.length <= maxTicks) return all
  const step = Math.ceil(all.length / maxTicks)
  return all.filter((_, idx) => idx % step === 0 || idx === all.length - 1)
})

// Stage markers (deduplicated consecutive stages + collision avoidance)
const stageMarkers = computed(() => {
  const markers = []
  let prevStage = ''
  let lastX = -999

  for (const slot of xSlots.value) {
    const st = String(slot.stage || '').trim()
    if (!st || st === prevStage) continue
    prevStage = st
    if (slot.x - lastX < 68) continue
    const pillW = Math.max(48, st.length * 11 + 16)
    const minX = pad.value.left + pillW / 2
    const maxX = svgWidth.value - pad.value.right - pillW / 2
    const pillX = Math.max(minX, Math.min(maxX, slot.x))
    markers.push({
      slotIdx: slot.idx,
      x: slot.x,
      pillX,
      pillW,
      stage: st
    })
    lastX = slot.x
  }
  return markers
})

// Nice Y-Axis Domain & Ticks
function computeNiceScale(minVal, maxVal, tickCount = 5) {
  let lo = minVal
  let hi = maxVal
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) {
    lo = 0
    hi = 1
  }
  if (Math.abs(hi - lo) < 1e-6) {
    const padDelta = Math.max(0.08, Math.abs(lo) * 0.12)
    lo -= padDelta
    hi += padDelta
  } else {
    const span = hi - lo
    lo -= span * 0.08
    hi += span * 0.1
  }

  const rawStep = (hi - lo) / Math.max(2, tickCount - 1)
  const mag = Math.pow(10, Math.floor(Math.log10(Math.max(rawStep, 1e-9))))
  const residual = rawStep / mag
  let niceMult = 1
  if (residual > 5) niceMult = 10
  else if (residual > 2.5) niceMult = 5
  else if (residual > 2) niceMult = 2.5
  else if (residual > 1) niceMult = 2
  const step = niceMult * mag

  const niceMin = Math.floor(lo / step) * step
  const niceMax = Math.ceil(hi / step) * step
  const ticks = []
  for (let v = niceMin; v <= niceMax + step * 0.25; v += step) {
    ticks.push(Number(v.toFixed(8)))
    if (ticks.length > 12) break
  }
  return { min: ticks[0], max: ticks[ticks.length - 1], step, ticks }
}

const yScaleInfo = computed(() => {
  let minV = Infinity
  let maxV = -Infinity
  for (const s of sanitizedSeries.value) {
    for (const pt of s.points) {
      const lo = props.showStdBand && pt.std !== null ? pt.mean - pt.std : pt.mean
      const hi = props.showStdBand && pt.std !== null ? pt.mean + pt.std : pt.mean
      if (lo < minV) minV = lo
      if (hi > maxV) maxV = hi
    }
  }
  return computeNiceScale(minV, maxV, 5)
})

function valToY(val) {
  const { min, max } = yScaleInfo.value
  const span = Math.max(1e-9, max - min)
  const ratio = (val - min) / span
  return pad.value.top + plotH.value - ratio * plotH.value
}

const yTicks = computed(() => {
  const { ticks, step } = yScaleInfo.value
  const decimals = step >= 1 ? (Number.isInteger(step) ? 0 : 1) : (step >= 0.1 ? 2 : 3)
  return ticks.map(v => ({
    value: v,
    y: valToY(v),
    label: v.toFixed(decimals)
  }))
})

// Smooth monotone-safe cubic bezier SVG path
function buildSmoothPath(pts) {
  if (pts.length === 0) return ''
  if (pts.length === 1) return ''
  if (pts.length === 2) {
    return `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)} L ${pts[1].x.toFixed(1)} ${pts[1].y.toFixed(1)}`
  }
  let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i === 0 ? 0 : i - 1]
    const p1 = pts[i]
    const p2 = pts[i + 1]
    const p3 = pts[i + 2 < pts.length ? i + 2 : i + 1]

    const cp1x = p1.x + (p2.x - p0.x) / 6
    const cp2x = p2.x - (p3.x - p1.x) / 6
    const minY = Math.min(p1.y, p2.y)
    const maxY = Math.max(p1.y, p2.y)
    const cp1y = Math.max(minY, Math.min(maxY, p1.y + (p2.y - p0.y) / 6))
    const cp2y = Math.max(minY, Math.min(maxY, p2.y - (p3.y - p1.y) / 6))

    d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`
  }
  return d
}

const plottedSeries = computed(() => {
  const slotIndexByKey = new Map(xSlots.value.map(sl => [sl.key, sl]))

  return sanitizedSeries.value.map(s => {
    const plottedPoints = s.points.map((pt, idx) => {
      const sl = slotIndexByKey.get(pt.slotKey)
      const prevPt = idx > 0 ? s.points[idx - 1] : null
      let deltaPct = null
      if (prevPt && Math.abs(prevPt.mean) > 1e-6) {
        deltaPct = ((pt.mean - prevPt.mean) / Math.abs(prevPt.mean)) * 100
      }

      const stdVal = pt.std ?? 0
      return {
        slotIdx: sl.idx,
        x: sl.x,
        y: valToY(pt.mean),
        yUpper: valToY(pt.mean + stdVal),
        yLower: valToY(pt.mean - stdVal),
        hasStd: pt.std !== null && pt.std > 0,
        deltaPct,
        raw: pt
      }
    })

    let stdPolygon = ''
    let upperLine = ''
    let lowerLine = ''
    let singleErrorBar = null

    if (plottedPoints.some(p => p.hasStd)) {
      if (plottedPoints.length >= 2) {
        const up = plottedPoints.map(p => `${p.x.toFixed(1)},${p.yUpper.toFixed(1)}`)
        const dn = [...plottedPoints].reverse().map(p => `${p.x.toFixed(1)},${p.yLower.toFixed(1)}`)
        stdPolygon = [...up, ...dn].join(' ')
        upperLine = up.join(' ')
        lowerLine = plottedPoints.map(p => `${p.x.toFixed(1)},${p.yLower.toFixed(1)}`).join(' ')
      } else if (plottedPoints.length === 1 && plottedPoints[0].hasStd) {
        singleErrorBar = {
          x: plottedPoints[0].x,
          yTop: plottedPoints[0].yUpper,
          yBot: plottedPoints[0].yLower
        }
      }
    }

    return {
      ...s,
      plottedPoints,
      smoothPath: buildSmoothPath(plottedPoints),
      stdPolygon,
      upperLine,
      lowerLine,
      singleErrorBar
    }
  })
})

const activeSlot = computed(() => {
  if (hoveredSlotIdx.value < 0 || hoveredSlotIdx.value >= xSlots.value.length) return null
  return xSlots.value[hoveredSlotIdx.value]
})

const activeTooltipItems = computed(() => {
  if (!activeSlot.value) return []
  const idx = activeSlot.value.idx
  const items = []
  for (const s of plottedSeries.value) {
    const found = s.plottedPoints.find(p => p.slotIdx === idx)
    if (found) {
      items.push({
        seriesId: s.id,
        seriesName: s.name,
        color: s.color,
        unit: s.unit,
        point: found.raw,
        y: found.y,
        deltaPct: found.deltaPct
      })
    }
  }
  return items
})

const tooltipPosStyle = computed(() => {
  if (!activeSlot.value) return {}
  const x = activeSlot.value.x
  const flipLeft = x > svgWidth.value * 0.56
  const topPx = Math.max(12, Math.min(props.height - 135, mouseY.value - 24))
  return {
    left: flipLeft ? 'auto' : `${Math.round(x + 14)}px`,
    right: flipLeft ? `${Math.round(svgWidth.value - x + 14)}px` : 'auto',
    top: `${Math.round(topPx)}px`
  }
})

function handleMouseMove(e) {
  if (!xSlots.value.length || !containerRef.value) return
  const rect = containerRef.value.getBoundingClientRect()
  const mx = e.clientX - rect.left
  const my = e.clientY - rect.top
  mouseY.value = my

  if (mx < pad.value.left - 24 || mx > svgWidth.value - pad.value.right + 24) {
    hoveredSlotIdx.value = -1
    return
  }

  let bestIdx = 0
  let bestDist = Infinity
  for (const sl of xSlots.value) {
    const d = Math.abs(sl.x - mx)
    if (d < bestDist) {
      bestDist = d
      bestIdx = sl.idx
    }
  }
  hoveredSlotIdx.value = bestIdx
}

function handleMouseLeave() {
  hoveredSlotIdx.value = -1
}

function handleSvgClick() {
  if (activeTooltipItems.value.length > 0) {
    emit('select-point', activeTooltipItems.value[0].point)
  }
}

function formatShortDate(dateStr) {
  if (!dateStr) return '--'
  // Show MM-DD if YYYY-MM-DD, unless multiple years exist
  const years = new Set(xSlots.value.map(s => String(s.date).slice(0, 4)))
  if (years.size <= 1 && /^\d{4}-\d{2}-\d{2}$/.test(dateStr)) {
    return dateStr.slice(5)
  }
  return dateStr
}

function truncateStage(st) {
  if (!st) return ''
  return st.length > 6 ? `${st.slice(0, 5)}…` : st
}

function formatMetric(v) {
  const n = Number(v)
  if (!Number.isFinite(n)) return '--'
  if (Math.abs(n) >= 100) return n.toFixed(1)
  if (Math.abs(n) >= 10) return n.toFixed(2)
  return n.toFixed(3)
}

function formatCvPct(cv) {
  const n = Number(cv)
  if (!Number.isFinite(n)) return '--'
  const pct = n > 1.5 ? n : n * 100
  return `${pct.toFixed(1)}%`
}

function formatVegPct(vr) {
  const n = Number(vr)
  if (!Number.isFinite(n)) return '--'
  return `${n.toFixed(1)}%`
}
</script>

<style scoped>
.ts-chart-wrap {
  position: relative;
  width: 100%;
  user-select: none;
}

.ts-svg {
  display: block;
  width: 100%;
  cursor: crosshair;
}

.ts-num-text {
  font-variant-numeric: tabular-nums;
}

.ts-node-group {
  cursor: pointer;
}

.ts-node-group circle {
  transition: r 0.14s ease, stroke-width 0.14s ease;
}

/* Floating Tooltip Card */
.ts-tooltip-card {
  position: absolute;
  z-index: 30;
  pointer-events: none;
  min-width: 220px;
  max-width: 300px;
  background: rgba(255, 255, 255, 0.97);
  backdrop-filter: blur(8px);
  border: 1px solid var(--agy-primary-border, #b7e4c7);
  border-radius: 10px;
  padding: 10px 12px;
  box-shadow: 0 10px 26px rgba(18, 41, 30, 0.14);
}

.ts-tt-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 6px;
  margin-bottom: 7px;
  border-bottom: 1px solid #edf2ef;
}

.ts-tt-date {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
  font-variant-numeric: tabular-nums;
}

.ts-tt-stage {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 999px;
  background: #e9f5ee;
  color: #2d6a4f;
}

.ts-tt-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ts-tt-row {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.ts-tt-series-line {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
}

.ts-tt-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.ts-tt-name {
  font-weight: 600;
  color: var(--agy-text-secondary, #4a5d53);
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ts-tt-delta {
  font-size: 11px;
  font-weight: 600;
  padding: 0 5px;
  border-radius: 4px;
  font-variant-numeric: tabular-nums;
}

.ts-tt-delta.up {
  background: #ecfdf5;
  color: #059669;
}

.ts-tt-delta.down {
  background: #fff7ed;
  color: #d97706;
}

.ts-tt-delta.flat {
  background: #f1f5f9;
  color: #64748b;
}

.ts-tt-metrics {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px;
  padding-left: 14px;
}

.ts-tt-main-val {
  font-size: 14px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
  font-variant-numeric: tabular-nums;
}

.ts-tt-main-val small {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--agy-text-muted, #7b8e84);
  margin-left: 3px;
}

.ts-tt-sub {
  font-size: 11px;
  color: var(--agy-text-muted, #7b8e84);
  font-variant-numeric: tabular-nums;
}

.ts-tt-foot {
  margin-top: 7px;
  padding-top: 5px;
  border-top: 1px dashed #e6eeea;
  font-size: 10.5px;
  color: #8a9c92;
  text-align: right;
}

/* Empty State */
.ts-empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border: 1px dashed var(--agy-border, #e4ebe7);
  border-radius: 10px;
  background: var(--agy-surface-subtle, #f8faf9);
  padding: 20px;
  text-align: center;
}

.ts-empty-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--agy-text-secondary, #4a5d53);
}

.ts-empty-sub {
  font-size: 12px;
  color: var(--agy-text-muted, #7b8e84);
  max-width: 440px;
}
</style>
