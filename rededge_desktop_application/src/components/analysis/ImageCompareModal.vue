<template>
  <a-modal
    :open="open"
    width="1060px"
    centered
    :footer="null"
    class="img-compare-modal"
    @update:open="val => emit('update:open', val)"
  >
    <template #title>
      <div class="cmp-modal-header">
        <div class="cmp-title-left">
          <ColumnWidthOutlined class="cmp-title-icon" />
          <span>双期农情成果视觉与定量对比</span>
        </div>

        <div class="ws-subnav cmp-mode-switch">
          <button
            type="button"
            class="ws-subnav-item"
            :class="{ active: viewMode === 'curtain' }"
            @click="viewMode = 'curtain'"
          >
            <SwapOutlined />
            交互式卷帘对比
          </button>
          <button
            type="button"
            class="ws-subnav-item"
            :class="{ active: viewMode === 'side' }"
            @click="viewMode = 'side'"
          >
            <PauseOutlined />
            双图并排对比
          </button>
        </div>
      </div>
    </template>

    <!-- Top Selector Bar: Period A vs Period B -->
    <div class="cmp-selector-bar">
      <div class="cmp-select-col">
        <span class="cmp-badge badge-a">期次 A · 基准期</span>
        <a-select
          v-model:value="selectedLeftId"
          class="cmp-record-select"
          placeholder="选择基准期次记录"
          show-search
          option-filter-prop="label"
          :options="recordOptions"
        />
      </div>

      <a-tooltip title="互换基准期与对比期">
        <a-button shape="circle" class="cmp-swap-btn" @click="swapRecords">
          <template #icon><SwapOutlined /></template>
        </a-button>
      </a-tooltip>

      <div class="cmp-select-col">
        <span class="cmp-badge badge-b">期次 B · 对比期</span>
        <a-select
          v-model:value="selectedRightId"
          class="cmp-record-select"
          placeholder="选择对比期次记录"
          show-search
          option-filter-prop="label"
          :options="recordOptions"
        />
      </div>
    </div>

    <!-- Cross-metric gentle notice -->
    <a-alert
      v-if="isDifferentMetric"
      type="warning"
      show-icon
      class="cmp-metric-warn"
      :message="`当前对比的两期记录指标不同（${activeLeft?.indexName || '--'} vs ${activeRight?.indexName || '--'}），定量变化率仅供参考，建议选择相同农情指标进行多期对比。`"
    />

    <!-- Mode 1: Interactive Split Curtain Slider -->
    <div v-if="viewMode === 'curtain'" class="cmp-curtain-wrap">
      <div
        ref="stageRef"
        class="cmp-curtain-stage"
        @pointerdown="handlePointerDown"
        @pointermove="handlePointerMove"
        @pointerup="handlePointerUp"
        @pointercancel="handlePointerUp"
      >
        <!-- Bottom Layer: Period B (Right) -->
        <div class="cmp-curtain-layer layer-b">
          <a-spin v-if="rightLoading" tip="加载对比期图件..." />
          <img
            v-else-if="rightImgUrl"
            :src="rightImgUrl"
            alt="Period B"
            class="cmp-stage-img"
            draggable="false"
          />
          <div v-else class="cmp-no-img">
            <PictureOutlined class="cmp-no-img-icon" />
            <div class="cmp-no-img-title">期次 B 暂无预览图件</div>
            <div v-if="activeRight" class="cmp-no-img-sub">
              {{ activeRight.observationDate }} · {{ activeRight.growthStage || '未标注生育期' }} ·
              均值 {{ formatNum(activeRight.stats?.mean) }}
            </div>
          </div>
        </div>

        <!-- Top Clipped Layer: Period A (Left) -->
        <div
          class="cmp-curtain-layer layer-a"
          :style="{ clipPath: `inset(0 ${(100 - sliderPos).toFixed(2)}% 0 0)` }"
        >
          <a-spin v-if="leftLoading" tip="加载基准期图件..." />
          <img
            v-else-if="leftImgUrl"
            :src="leftImgUrl"
            alt="Period A"
            class="cmp-stage-img"
            draggable="false"
          />
          <div v-else class="cmp-no-img layer-a-bg">
            <PictureOutlined class="cmp-no-img-icon" />
            <div class="cmp-no-img-title">期次 A 暂无预览图件</div>
            <div v-if="activeLeft" class="cmp-no-img-sub">
              {{ activeLeft.observationDate }} · {{ activeLeft.growthStage || '未标注生育期' }} ·
              均值 {{ formatNum(activeLeft.stats?.mean) }}
            </div>
          </div>
        </div>

        <!-- Corner Floating Labels -->
        <div v-if="activeLeft" class="cmp-corner-tag left">
          <span class="dot-a" />
          <strong>期次 A：{{ activeLeft.observationDate }}</strong>
          <span v-if="activeLeft.growthStage">· {{ activeLeft.growthStage }}</span>
          <span class="corner-val">{{ activeLeft.indexName }} {{ formatNum(activeLeft.stats?.mean) }}</span>
        </div>

        <div v-if="activeRight" class="cmp-corner-tag right">
          <span class="dot-b" />
          <strong>期次 B：{{ activeRight.observationDate }}</strong>
          <span v-if="activeRight.growthStage">· {{ activeRight.growthStage }}</span>
          <span class="corner-val">{{ activeRight.indexName }} {{ formatNum(activeRight.stats?.mean) }}</span>
        </div>

        <!-- Draggable Vertical Divider Line + Handle -->
        <div class="cmp-divider" :style="{ left: `${sliderPos}%` }">
          <div class="cmp-divider-handle" title="左右拖动卷帘对比">
            <SwapOutlined />
          </div>
        </div>
      </div>

      <!-- Precision Quick Slider Footer -->
      <div class="cmp-slider-assist">
        <span class="assist-label">卷帘位置：{{ Math.round(sliderPos) }}%</span>
        <input
          v-model.number="sliderPos"
          type="range"
          min="0"
          max="100"
          step="1"
          class="cmp-range-input"
        />
        <a-space :size="4">
          <a-button size="small" type="text" @click="sliderPos = 0">全显 B</a-button>
          <a-button size="small" type="text" @click="sliderPos = 50">50% 居中</a-button>
          <a-button size="small" type="text" @click="sliderPos = 100">全显 A</a-button>
        </a-space>
      </div>
    </div>

    <!-- Mode 2: Clean 2-Column Side-by-Side Comparison -->
    <div v-else class="cmp-side-grid">
      <div class="cmp-side-card">
        <div class="cmp-side-head">
          <span class="cmp-badge badge-a">期次 A</span>
          <strong>{{ activeLeft?.observationDate || '--' }}</strong>
          <a-tag v-if="activeLeft?.growthStage" color="green" class="mb-0">{{ activeLeft.growthStage }}</a-tag>
          <span class="cmp-side-idx">{{ activeLeft?.indexName || '' }}</span>
        </div>
        <div class="cmp-side-img-box">
          <a-spin v-if="leftLoading" />
          <img v-else-if="leftImgUrl" :src="leftImgUrl" alt="Period A" class="cmp-side-img" />
          <div v-else class="cmp-no-img compact">
            <PictureOutlined class="cmp-no-img-icon" />
            <span>该期记录无成果预览图</span>
          </div>
        </div>
        <div v-if="activeLeft" class="cmp-side-metrics">
          <div><span>均值 ± 标准差</span><strong>{{ formatNum(activeLeft.stats?.mean) }} ± {{ formatNum(activeLeft.stats?.std) }}</strong></div>
          <div><span>分位 (P10~P90)</span><strong>{{ formatNum(activeLeft.stats?.p10) }} ~ {{ formatNum(activeLeft.stats?.p90) }}</strong></div>
          <div><span>植被覆盖占比</span><strong>{{ formatPct(activeLeft.stats?.vegetation_ratio) }}</strong></div>
        </div>
      </div>

      <div class="cmp-side-card">
        <div class="cmp-side-head">
          <span class="cmp-badge badge-b">期次 B</span>
          <strong>{{ activeRight?.observationDate || '--' }}</strong>
          <a-tag v-if="activeRight?.growthStage" color="processing" class="mb-0">{{ activeRight.growthStage }}</a-tag>
          <span class="cmp-side-idx">{{ activeRight?.indexName || '' }}</span>
        </div>
        <div class="cmp-side-img-box">
          <a-spin v-if="rightLoading" />
          <img v-else-if="rightImgUrl" :src="rightImgUrl" alt="Period B" class="cmp-side-img" />
          <div v-else class="cmp-no-img compact">
            <PictureOutlined class="cmp-no-img-icon" />
            <span>该期记录无成果预览图</span>
          </div>
        </div>
        <div v-if="activeRight" class="cmp-side-metrics">
          <div><span>均值 ± 标准差</span><strong>{{ formatNum(activeRight.stats?.mean) }} ± {{ formatNum(activeRight.stats?.std) }}</strong></div>
          <div><span>分位 (P10~P90)</span><strong>{{ formatNum(activeRight.stats?.p10) }} ~ {{ formatNum(activeRight.stats?.p90) }}</strong></div>
          <div><span>植被覆盖占比</span><strong>{{ formatPct(activeRight.stats?.vegetation_ratio) }}</strong></div>
        </div>
      </div>
    </div>

    <!-- Bottom Delta Summary Bar -->
    <div class="cmp-delta-bar">
      <div class="cmp-delta-item">
        <div class="cmp-delta-label">均值绝对变化 (B − A)</div>
        <div class="cmp-delta-val" :class="deltaSummary.meanClass">
          {{ deltaSummary.meanDiffText }}
        </div>
        <div class="cmp-delta-sub">
          {{ formatNum(activeLeft?.stats?.mean) }} → {{ formatNum(activeRight?.stats?.mean) }}
          {{ activeRight?.unit || '' }}
        </div>
      </div>

      <div class="cmp-delta-item">
        <div class="cmp-delta-label">相对变化幅度 (Δ%)</div>
        <div class="cmp-delta-val" :class="deltaSummary.meanClass">
          {{ deltaSummary.pctDiffText }}
        </div>
        <div class="cmp-delta-sub">{{ deltaSummary.trendDesc }}</div>
      </div>

      <div class="cmp-delta-item">
        <div class="cmp-delta-label">标准差 / 均匀度变化</div>
        <div class="cmp-delta-val">
          {{ deltaSummary.uniformityText }}
        </div>
        <div class="cmp-delta-sub">
          Std: {{ formatNum(activeLeft?.stats?.std) }} → {{ formatNum(activeRight?.stats?.std) }}
        </div>
      </div>

      <div class="cmp-delta-item">
        <div class="cmp-delta-label">植被覆盖度变化</div>
        <div class="cmp-delta-val" :class="deltaSummary.vegClass">
          {{ deltaSummary.vegDiffText }}
        </div>
        <div class="cmp-delta-sub">
          {{ formatPct(activeLeft?.stats?.vegetation_ratio) }} → {{ formatPct(activeRight?.stats?.vegetation_ratio) }}
        </div>
      </div>
    </div>
  </a-modal>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import {
  ColumnWidthOutlined,
  SwapOutlined,
  PauseOutlined,
  PictureOutlined
} from '@ant-design/icons-vue'

const props = defineProps({
  open: {
    type: Boolean,
    default: false
  },
  leftRecord: {
    type: Object,
    default: null
  },
  rightRecord: {
    type: Object,
    default: null
  },
  allRecords: {
    type: Array,
    default: () => []
  },
  fieldsMap: {
    type: Object,
    default: () => ({})
  }
})

const emit = defineEmits(['update:open'])

const viewMode = ref('curtain')
const sliderPos = ref(50)
const stageRef = ref(null)
const isDragging = ref(false)

const selectedLeftId = ref(null)
const selectedRightId = ref(null)

const leftImgUrl = ref('')
const rightImgUrl = ref('')
const leftLoading = ref(false)
const rightLoading = ref(false)

const base64Cache = new Map()

const sortedRecords = computed(() => {
  return [...(props.allRecords || [])].sort((a, b) =>
    String(a.observationDate || '').localeCompare(String(b.observationDate || '')) || ((a.id || 0) - (b.id || 0))
  )
})

const recordOptions = computed(() => {
  return sortedRecords.value.map(r => {
    const fName = props.fieldsMap?.[r.fieldId] || `地块#${r.fieldId}`
    const stageStr = r.growthStage ? ` · ${r.growthStage}` : ''
    const meanStr = hasFinite(r.stats?.mean) ? ` (${Number(r.stats.mean).toFixed(3)})` : ''
    const hasImg = r.previewPngPath ? ' [含图]' : ''
    return {
      value: r.id,
      label: `${r.observationDate || '未知日期'}${stageStr} | ${fName} · ${r.indexName || r.indexType}${meanStr}${hasImg}`
    }
  })
})

const activeLeft = computed(() => {
  return sortedRecords.value.find(r => r.id === selectedLeftId.value) || props.leftRecord || null
})

const activeRight = computed(() => {
  return sortedRecords.value.find(r => r.id === selectedRightId.value) || props.rightRecord || null
})

const isDifferentMetric = computed(() => {
  if (!activeLeft.value || !activeRight.value) return false
  return String(activeLeft.value.indexType || '').toLowerCase() !== String(activeRight.value.indexType || '').toLowerCase()
})

function syncInitialSelection() {
  const list = sortedRecords.value
  if (props.leftRecord?.id) {
    selectedLeftId.value = props.leftRecord.id
  } else if (list.length >= 2) {
    selectedLeftId.value = list[list.length - 2].id
  } else if (list.length === 1) {
    selectedLeftId.value = list[0].id
  }

  if (props.rightRecord?.id) {
    selectedRightId.value = props.rightRecord.id
  } else if (list.length >= 1) {
    selectedRightId.value = list[list.length - 1].id
  }
}

watch(
  () => [props.open, props.leftRecord?.id, props.rightRecord?.id],
  ([isOpen]) => {
    if (isOpen) {
      sliderPos.value = 50
      syncInitialSelection()
      loadSideImage('left', activeLeft.value?.previewPngPath)
      loadSideImage('right', activeRight.value?.previewPngPath)
    }
  },
  { immediate: true }
)

watch(() => activeLeft.value?.previewPngPath, (newPath) => {
  if (props.open) loadSideImage('left', newPath)
})

watch(() => activeRight.value?.previewPngPath, (newPath) => {
  if (props.open) loadSideImage('right', newPath)
})

async function loadSideImage(side, filePath) {
  const urlRef = side === 'left' ? leftImgUrl : rightImgUrl
  const loadRef = side === 'left' ? leftLoading : rightLoading

  if (!filePath) {
    urlRef.value = ''
    loadRef.value = false
    return
  }

  if (base64Cache.has(filePath)) {
    urlRef.value = base64Cache.get(filePath)
    loadRef.value = false
    return
  }

  loadRef.value = true
  urlRef.value = ''
  try {
    const res = await window.electronAPI?.analysis?.readFileAsBase64?.(filePath)
    if (res?.success && res.data) {
      const dataUrl = `data:${res.mimeType || 'image/png'};base64,${res.data}`
      base64Cache.set(filePath, dataUrl)
      urlRef.value = dataUrl
    }
  } catch (e) {
    console.warn('[ImageCompareModal] Failed to read preview PNG:', e)
  } finally {
    loadRef.value = false
  }
}

function swapRecords() {
  const tmp = selectedLeftId.value
  selectedLeftId.value = selectedRightId.value
  selectedRightId.value = tmp
}

function updateSliderFromEvent(e) {
  if (!stageRef.value) return
  const rect = stageRef.value.getBoundingClientRect()
  if (rect.width <= 0) return
  const pct = ((e.clientX - rect.left) / rect.width) * 100
  sliderPos.value = Math.max(0, Math.min(100, pct))
}

function handlePointerDown(e) {
  isDragging.value = true
  e.currentTarget?.setPointerCapture?.(e.pointerId)
  updateSliderFromEvent(e)
}

function handlePointerMove(e) {
  if (!isDragging.value) return
  updateSliderFromEvent(e)
}

function handlePointerUp(e) {
  if (!isDragging.value) return
  isDragging.value = false
  e.currentTarget?.releasePointerCapture?.(e.pointerId)
}

function hasFinite(v) {
  return v !== null && v !== undefined && v !== '' && Number.isFinite(Number(v))
}

function formatNum(v) {
  if (!hasFinite(v)) return '--'
  const n = Number(v)
  if (Math.abs(n) >= 100) return n.toFixed(1)
  if (Math.abs(n) >= 10) return n.toFixed(2)
  return n.toFixed(3)
}

function formatPct(v) {
  if (!hasFinite(v)) return '--'
  return `${Number(v).toFixed(1)}%`
}

function getUniformity(stats) {
  if (!stats || !hasFinite(stats.cv)) return null
  const cv = Number(stats.cv)
  const cvRatio = cv > 1.5 ? cv / 100 : cv
  return Math.max(0, Math.min(100, (1 - cvRatio) * 100))
}

const deltaSummary = computed(() => {
  const sA = activeLeft.value?.stats || {}
  const sB = activeRight.value?.stats || {}

  let meanDiffText = '--'
  let pctDiffText = '--'
  let meanClass = 'neutral'
  let trendDesc = '需至少两期有效均值'

  if (hasFinite(sA.mean) && hasFinite(sB.mean)) {
    const diff = Number(sB.mean) - Number(sA.mean)
    const sign = diff > 0 ? '+' : ''
    meanDiffText = `${sign}${formatNum(diff)}`
    if (Math.abs(Number(sA.mean)) > 1e-6) {
      const pct = (diff / Math.abs(Number(sA.mean))) * 100
      pctDiffText = `${pct > 0 ? '+' : ''}${pct.toFixed(1)}%`
      if (pct > 3) {
        meanClass = 'up'
        trendDesc = '长势/指标水平上升'
      } else if (pct < -3) {
        meanClass = 'down'
        trendDesc = '长势/指标有所回落'
      } else {
        meanClass = 'neutral'
        trendDesc = '整体保持平稳波动'
      }
    }
  }

  let uniformityText = '--'
  const uA = getUniformity(sA)
  const uB = getUniformity(sB)
  if (uA !== null && uB !== null) {
    const uDiff = uB - uA
    uniformityText = `均匀度 ${uDiff >= 0 ? '+' : ''}${uDiff.toFixed(1)} pp`
  } else if (hasFinite(sA.std) && hasFinite(sB.std)) {
    const sDiff = Number(sB.std) - Number(sA.std)
    uniformityText = `ΔStd ${sDiff >= 0 ? '+' : ''}${formatNum(sDiff)}`
  }

  let vegDiffText = '--'
  let vegClass = 'neutral'
  if (hasFinite(sA.vegetation_ratio) && hasFinite(sB.vegetation_ratio)) {
    const vDiff = Number(sB.vegetation_ratio) - Number(sA.vegetation_ratio)
    vegDiffText = `${vDiff >= 0 ? '+' : ''}${vDiff.toFixed(1)} pp`
    vegClass = vDiff > 1 ? 'up' : (vDiff < -1 ? 'down' : 'neutral')
  }

  return {
    meanDiffText,
    pctDiffText,
    meanClass,
    trendDesc,
    uniformityText,
    vegDiffText,
    vegClass
  }
})
</script>

<style scoped>
.cmp-modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-right: 28px;
  gap: 12px;
}

.cmp-title-left {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15.5px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
}

.cmp-title-icon {
  color: var(--agy-primary, #2d6a4f);
  font-size: 17px;
}

.cmp-mode-switch .ws-subnav-item {
  padding: 4px 12px;
  font-size: 12.5px;
}

/* Selector Bar */
.cmp-selector-bar {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  padding: 10px 12px;
  background: var(--agy-surface-subtle, #f8faf9);
  border: 1px solid var(--agy-border, #e4ebe7);
  border-radius: 10px;
  margin-bottom: 12px;
}

.cmp-select-col {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.cmp-record-select {
  width: 100%;
}

.cmp-badge {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 999px;
}

.badge-a {
  background: #e9f5ee;
  color: #1f5c41;
}

.badge-b {
  background: #eff6ff;
  color: #1d4ed8;
}

.cmp-swap-btn {
  flex-shrink: 0;
  margin-bottom: 1px;
}

.cmp-metric-warn {
  margin-bottom: 12px;
  font-size: 12px;
}

/* Curtain View */
.cmp-curtain-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.cmp-curtain-stage {
  position: relative;
  width: 100%;
  height: 410px;
  background: #121d17;
  border-radius: 10px;
  overflow: hidden;
  cursor: ew-resize;
  user-select: none;
  touch-action: none;
  border: 1px solid var(--agy-border-strong, #cfdbd4);
}

.cmp-curtain-layer {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #131f19;
}

.cmp-stage-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  pointer-events: none;
  user-select: none;
}

.cmp-no-img {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  color: rgba(255, 255, 255, 0.72);
  width: 100%;
  height: 100%;
  background: radial-gradient(circle at center, #1f352a 0%, #132019 100%);
}

.cmp-no-img.layer-a-bg {
  background: radial-gradient(circle at center, #243b2f 0%, #15241c 100%);
}

.cmp-no-img.compact {
  background: #f4f7f5;
  color: var(--agy-text-muted, #7b8e84);
  font-size: 12.5px;
}

.cmp-no-img-icon {
  font-size: 32px;
  opacity: 0.65;
}

.cmp-no-img-title {
  font-size: 13.5px;
  font-weight: 600;
}

.cmp-no-img-sub {
  font-size: 12px;
  opacity: 0.75;
}

/* Corner Tags */
.cmp-corner-tag {
  position: absolute;
  top: 12px;
  z-index: 12;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 999px;
  background: rgba(16, 28, 22, 0.82);
  backdrop-filter: blur(6px);
  color: #ffffff;
  font-size: 12px;
  pointer-events: none;
  border: 1px solid rgba(255, 255, 255, 0.14);
}

.cmp-corner-tag.left {
  left: 12px;
}

.cmp-corner-tag.right {
  right: 12px;
}

.dot-a,
.dot-b {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.dot-a {
  background: #52b788;
}

.dot-b {
  background: #60a5fa;
}

.corner-val {
  padding-left: 6px;
  border-left: 1px solid rgba(255, 255, 255, 0.22);
  color: #d8f3dc;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

/* Divider Line & Handle */
.cmp-divider {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  margin-left: -1px;
  background: #ffffff;
  box-shadow: 0 0 10px rgba(0, 0, 0, 0.45);
  z-index: 15;
  pointer-events: none;
}

.cmp-divider-handle {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: #ffffff;
  color: var(--agy-primary, #2d6a4f);
  border: 2px solid var(--agy-primary, #2d6a4f);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 15px;
}

.cmp-slider-assist {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 4px 10px;
  background: var(--agy-surface-subtle, #f8faf9);
  border-radius: 8px;
  border: 1px solid var(--agy-border, #e4ebe7);
}

.assist-label {
  font-size: 12px;
  color: var(--agy-text-secondary, #4a5d53);
  min-width: 95px;
  font-variant-numeric: tabular-nums;
}

.cmp-range-input {
  flex: 1;
  accent-color: var(--agy-primary, #2d6a4f);
  cursor: pointer;
}

/* Side-by-Side View */
.cmp-side-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.cmp-side-card {
  border: 1px solid var(--agy-border, #e4ebe7);
  border-radius: 10px;
  overflow: hidden;
  background: #ffffff;
  display: flex;
  flex-direction: column;
}

.cmp-side-head {
  padding: 9px 12px;
  border-bottom: 1px solid #edf2ef;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.cmp-side-idx {
  margin-left: auto;
  font-weight: 600;
  color: var(--agy-primary, #2d6a4f);
  font-size: 12.5px;
}

.cmp-side-img-box {
  height: 320px;
  background: #131f19;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.cmp-side-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.cmp-side-metrics {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  padding: 9px 12px;
  background: var(--agy-surface-subtle, #f8faf9);
  border-top: 1px solid #edf2ef;
  font-size: 11.5px;
}

.cmp-side-metrics > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.cmp-side-metrics span {
  color: var(--agy-text-muted, #7b8e84);
}

.cmp-side-metrics strong {
  color: var(--agy-text-primary, #16241d);
  font-variant-numeric: tabular-nums;
}

/* Delta Summary Bar */
.cmp-delta-bar {
  margin-top: 14px;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  padding: 12px 14px;
  background: linear-gradient(180deg, #f7faf8 0%, #f1f6f3 100%);
  border: 1px solid var(--agy-primary-border, #b7e4c7);
  border-radius: 10px;
}

.cmp-delta-item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding-right: 8px;
  border-right: 1px solid #dfeae3;
}

.cmp-delta-item:last-child {
  border-right: none;
  padding-right: 0;
}

.cmp-delta-label {
  font-size: 11.5px;
  color: var(--agy-text-muted, #7b8e84);
  font-weight: 500;
}

.cmp-delta-val {
  font-size: 18px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
  font-variant-numeric: tabular-nums;
}

.cmp-delta-val.up {
  color: #15803d;
}

.cmp-delta-val.down {
  color: #d97706;
}

.cmp-delta-sub {
  font-size: 11.5px;
  color: var(--agy-text-secondary, #4a5d53);
  font-variant-numeric: tabular-nums;
}
</style>
