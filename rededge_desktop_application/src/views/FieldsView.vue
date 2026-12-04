<template>
  <div class="fields-hub">
    <!-- Top Compact Action & Filter Header -->
    <div class="fields-header-bar">
      <div class="fields-header-left">
        <div class="ws-subnav">
          <button
            type="button"
            class="ws-subnav-item"
            :class="{ active: viewMode === 'list' }"
            @click="viewMode = 'list'"
          >
            <EnvironmentOutlined /> 地块空间总览 ({{ filteredFields.length }})
          </button>
          <button
            type="button"
            class="ws-subnav-item"
            :class="{ active: viewMode === 'create' }"
            @click="viewMode = 'create'"
          >
            <PlusOutlined /> 绘制 / 导入新地块
          </button>
        </div>

        <div class="fields-kpi-strip">
          <span>覆盖总面积：<strong>{{ totalAreaMu }} 亩</strong> ({{ totalAreaHa }} ha)</span>
          <span class="sep">|</span>
          <span>已积累农情时序：<strong>{{ totalTsCount }} 条</strong></span>
        </div>
      </div>

      <div class="fields-header-right">
        <a-radio-group v-model:value="scopeFilter" size="small" button-style="solid">
          <a-radio-button value="project">当前项目及共享地块</a-radio-button>
          <a-radio-button value="all">全部地块 ({{ analysisStore.fields.length }})</a-radio-button>
        </a-radio-group>
      </div>
    </div>

    <!-- Main Split Workspace -->
    <div class="fields-split-body">
      <!-- Center GIS Canvas -->
      <div class="fields-map-pane">
        <FieldList
          v-if="viewMode === 'list'"
          ref="fieldListRef"
          :fields-override="filteredFields"
        />
        <FieldCreate
          v-else
          @saved="handleCreatedFields"
        />
      </div>

      <!-- Right Agronomic Dossier Sidebar -->
      <aside v-if="viewMode === 'list'" class="fields-dossier-pane">
        <div class="dossier-head">
          <a-input
            v-model:value="keyword"
            placeholder="搜索地块名称 / 编号 / 作物..."
            allow-clear
            size="small"
          >
            <template #prefix><SearchOutlined style="color: #94a3b8" /></template>
          </a-input>
        </div>

        <div v-if="editingFieldId" class="editing-banner">
          <span>正在调整地块边界顶点</span>
          <a-button type="primary" size="small" @click="handleFinishVertexEdit">
            <CheckOutlined /> 保存边界
          </a-button>
        </div>

        <div class="dossier-list">
          <div v-if="filteredFields.length === 0" class="dossier-empty">
            <EnvironmentOutlined style="font-size: 34px; color: #cbd5e1" />
            <p>暂无匹配的地块档案</p>
            <a-button type="primary" size="small" @click="viewMode = 'create'">
              <PlusOutlined /> 立即手绘或导入矢量边界
            </a-button>
          </div>

          <div
            v-for="row in enrichedFields"
            :key="row.field.id"
            class="field-dossier-card"
            :class="{
              selected: selectedFieldId === row.field.id,
              editing: editingFieldId === row.field.id
            }"
            @click="handleSelectCard(row.field)"
          >
            <div class="fd-top">
              <div class="fd-title-group">
                <span v-if="row.field.fieldNumber" class="fd-code">#{{ row.field.fieldNumber }}</span>
                <span class="fd-name">{{ row.field.name || `未命名地块 ${row.field.id}` }}</span>
              </div>
              <span class="fd-area">{{ formatAreaMu(row.field.area) }}</span>
            </div>

            <div class="fd-tags">
              <a-tag v-if="row.field.cropType" color="green" size="small">
                {{ row.field.cropType }}{{ row.field.cropVariety ? ` · ${row.field.cropVariety}` : '' }}
              </a-tag>
              <a-tag v-if="row.field.growthStage" color="processing" size="small">
                {{ row.field.growthStage }}
              </a-tag>
              <a-tag v-if="row.projectName" size="small">
                {{ row.projectName }}
              </a-tag>
            </div>

            <!-- Associated Datasets & Latest Remote Sensing Status -->
            <div class="fd-metrics">
              <div class="fd-metric-item">
                <span class="fd-metric-label">时序记录</span>
                <span class="fd-metric-val">{{ row.tsCount }} 期</span>
              </div>
              <div class="fd-metric-item">
                <span class="fd-metric-label">最新指标</span>
                <span v-if="row.latestTs" class="fd-metric-pill">
                  {{ row.latestTs.indexName }} {{ formatMetric(row.latestTs.stats?.mean) }}
                </span>
                <span v-else class="fd-metric-muted">暂无</span>
              </div>
              <div class="fd-metric-item">
                <span class="fd-metric-label">最近日期</span>
                <span class="fd-metric-val">{{ row.latestTs?.observationDate || '--' }}</span>
              </div>
            </div>

            <div v-if="row.field.notes" class="fd-notes">{{ row.field.notes }}</div>

            <!-- Action Bar -->
            <div class="fd-actions" @click.stop>
              <a-button type="link" size="small" class="px-1" @click="jumpToFieldTimeSeries(row.field)">
                <LineChartOutlined /> 时序曲线
              </a-button>
              <a-button type="link" size="small" class="px-1" @click="jumpToFieldSpectral(row.field)">
                <ExperimentOutlined /> 光谱分析
              </a-button>
              <div class="spacer" />
              <a-tooltip title="编辑多边形顶点">
                <a-button type="text" size="small" @click="handleStartVertexEdit(row.field)">
                  <AimOutlined />
                </a-button>
              </a-tooltip>
              <a-tooltip title="编辑地块农艺属性">
                <a-button type="text" size="small" @click="openEditModal(row.field)">
                  <EditOutlined />
                </a-button>
              </a-tooltip>
              <a-popconfirm
                title="确定删除该地块及其关联的时序记录吗？"
                ok-text="删除"
                cancel-text="取消"
                @confirm="handleDeleteField(row.field.id)"
              >
                <a-button type="text" size="small" danger>
                  <DeleteOutlined />
                </a-button>
              </a-popconfirm>
            </div>
          </div>
        </div>
      </aside>
    </div>

    <!-- Edit Field Attributes Modal -->
    <a-modal
      v-model:open="editModalVisible"
      title="编辑地块农艺与空间归属档案"
      ok-text="保存修改"
      cancel-text="取消"
      width="520px"
      @ok="handleSaveEdit"
    >
      <a-form v-if="editForm" layout="vertical" class="mt-2">
        <a-row :gutter="12">
          <a-col :span="10">
            <a-form-item label="地块编号">
              <a-input v-model:value="editForm.fieldNumber" placeholder="如 A-01" />
            </a-form-item>
          </a-col>
          <a-col :span="14">
            <a-form-item label="地块名称">
              <a-input v-model:value="editForm.name" placeholder="如 1号冬小麦高氮小区" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-row :gutter="12">
          <a-col :span="12">
            <a-form-item label="所属监测项目">
              <a-select v-model:value="editForm.projectId" allow-clear placeholder="全局共享（所有项目可见）">
                <a-select-option :value="null">全局共享地块</a-select-option>
                <a-select-option v-for="p in projectStore.projects" :key="p.id" :value="p.id">
                  {{ p.name }}
                </a-select-option>
              </a-select>
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="当前生育期">
              <a-select v-model:value="editForm.growthStage" allow-clear placeholder="选择当前生育期">
                <a-select-option v-for="st in GROWTH_STAGE_OPTIONS" :key="st.value" :value="st.value">
                  {{ st.label }}
                </a-select-option>
              </a-select>
            </a-form-item>
          </a-col>
        </a-row>

        <a-row :gutter="12">
          <a-col :span="12">
            <a-form-item label="种植作物">
              <a-input v-model:value="editForm.cropType" placeholder="例如：冬小麦" />
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="品种名称">
              <a-input v-model:value="editForm.cropVariety" placeholder="例如：宁麦13 / 镇麦12" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-row :gutter="12">
          <a-col :span="12">
            <a-form-item label="播种 / 移栽日期">
              <a-input v-model:value="editForm.plantingDate" type="date" />
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="土壤质地 / 施肥处理">
              <a-input v-model:value="editForm.soilType" placeholder="例如：壤土 · N240处理" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-form-item label="备注说明" class="mb-0">
          <a-textarea v-model:value="editForm.notes" :rows="2" />
        </a-form-item>
      </a-form>
    </a-modal>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import {
  EnvironmentOutlined,
  PlusOutlined,
  SearchOutlined,
  LineChartOutlined,
  ExperimentOutlined,
  AimOutlined,
  EditOutlined,
  DeleteOutlined,
  CheckOutlined
} from '@ant-design/icons-vue'
import FieldList from '../components/fieldManager/FieldList.vue'
import FieldCreate from '../components/fieldManager/FieldCreate.vue'
import { useAnalysisStore } from '../stores/analysis'
import { useProjectStore, GROWTH_STAGE_OPTIONS } from '../stores/project'

const router = useRouter()
const analysisStore = useAnalysisStore()
const projectStore = useProjectStore()

const viewMode = ref('list')
const scopeFilter = ref('project')
const keyword = ref('')
const fieldListRef = ref(null)

const selectedFieldId = ref(null)
const editingFieldId = ref(null)

const editModalVisible = ref(false)
const editingTargetId = ref(null)
const editForm = ref(null)

onMounted(async () => {
  await Promise.all([
    analysisStore.loadFields(),
    projectStore.loadTimeSeries(),
    projectStore.loadProjects()
  ])
})

watch(() => fieldListRef.value?.selectedFieldId, (val) => {
  selectedFieldId.value = val || null
})
watch(() => fieldListRef.value?.editingFieldId, (val) => {
  editingFieldId.value = val || null
})

const filteredFields = computed(() => {
  let list = analysisStore.fields
  if (scopeFilter.value === 'project' && projectStore.activeProjectId) {
    list = list.filter(f => !f.projectId || f.projectId === projectStore.activeProjectId)
  }
  const kw = keyword.value.trim().toLowerCase()
  if (kw) {
    list = list.filter(f =>
      (f.name && f.name.toLowerCase().includes(kw)) ||
      (f.fieldNumber && f.fieldNumber.toLowerCase().includes(kw)) ||
      (f.cropType && f.cropType.toLowerCase().includes(kw)) ||
      (f.cropVariety && f.cropVariety.toLowerCase().includes(kw))
    )
  }
  return list
})

const enrichedFields = computed(() => {
  const prjMap = new Map(projectStore.projects.map(p => [p.id, p.name]))
  return filteredFields.value.map(field => {
    const tsList = projectStore.timeSeriesRecords.filter(r => Number(r.fieldId) === Number(field.id))
    const latestTs = tsList.length > 0 ? tsList[tsList.length - 1] : null
    return {
      field,
      projectName: field.projectId ? prjMap.get(field.projectId) || '' : '',
      tsCount: tsList.length,
      latestTs
    }
  })
})

const totalAreaSqm = computed(() =>
  filteredFields.value.reduce((s, f) => s + (Number(f.area) || 0), 0)
)
const totalAreaHa = computed(() => (totalAreaSqm.value / 10000).toFixed(2))
const totalAreaMu = computed(() => ((totalAreaSqm.value / 10000) * 15).toFixed(1))

const totalTsCount = computed(() => {
  const ids = new Set(filteredFields.value.map(f => Number(f.id)))
  return projectStore.timeSeriesRecords.filter(r => ids.has(Number(r.fieldId))).length
})

function handleCreatedFields() {
  viewMode.value = 'list'
  analysisStore.loadFields()
}

function handleSelectCard(field) {
  selectedFieldId.value = field.id
  fieldListRef.value?.selectField?.(field)
}

function handleStartVertexEdit(field) {
  editingFieldId.value = field.id
  selectedFieldId.value = field.id
  fieldListRef.value?.startEditCoords?.(field)
}

async function handleFinishVertexEdit() {
  await fieldListRef.value?.finishEdit?.()
  editingFieldId.value = null
}

function openEditModal(field) {
  editingTargetId.value = field.id
  editForm.value = reactive({
    fieldNumber: field.fieldNumber || '',
    name: field.name || '',
    projectId: field.projectId ?? null,
    growthStage: field.growthStage || undefined,
    cropType: field.cropType || '',
    cropVariety: field.cropVariety || '',
    plantingDate: field.plantingDate || '',
    soilType: field.soilType || '',
    notes: field.notes || ''
  })
  editModalVisible.value = true
}

async function handleSaveEdit() {
  if (!editingTargetId.value || !editForm.value) return
  const res = await analysisStore.updateField(editingTargetId.value, {
    fieldNumber: editForm.value.fieldNumber,
    name: editForm.value.name,
    projectId: editForm.value.projectId ?? null,
    growthStage: editForm.value.growthStage || '',
    cropType: editForm.value.cropType,
    cropVariety: editForm.value.cropVariety,
    plantingDate: editForm.value.plantingDate,
    soilType: editForm.value.soilType,
    notes: editForm.value.notes
  })
  if (res?.success) {
    message.success('地块档案已保存')
    editModalVisible.value = false
  } else {
    message.error('保存失败')
  }
}

async function handleDeleteField(id) {
  if (fieldListRef.value?.handleDelete) {
    await fieldListRef.value.handleDelete(id)
  } else {
    await analysisStore.deleteField(id)
  }
  await projectStore.loadTimeSeries()
}

function jumpToFieldTimeSeries(field) {
  projectStore.setWorkflowIntent({
    target: 'analysis',
    subView: 'timeseries',
    fieldId: field.id
  })
  router.push('/analysis')
}

function jumpToFieldSpectral(field) {
  projectStore.setWorkflowIntent({
    target: 'analysis',
    subView: 'spectral',
    fieldId: field.id
  })
  router.push('/analysis')
}

function formatAreaMu(area) {
  const a = Number(area) || 0
  if (a <= 0) return '--'
  const mu = (a / 10000) * 15
  return `${mu.toFixed(2)} 亩 (${(a / 10000).toFixed(2)} ha)`
}

function formatMetric(v) {
  const n = Number(v)
  return Number.isFinite(n) ? n.toFixed(3) : '--'
}
</script>

<style scoped>
.fields-hub {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow: hidden;
}

.fields-header-bar {
  background: #ffffff;
  border: 1px solid var(--agy-border);
  border-radius: var(--agy-radius-md);
  padding: 8px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-shrink: 0;
}

.fields-header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.fields-kpi-strip {
  font-size: 12.5px;
  color: var(--agy-text-secondary);
  display: flex;
  align-items: center;
  gap: 10px;
}

.fields-kpi-strip .sep {
  color: #cbd5e1;
}

.fields-split-body {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 12px;
  overflow: hidden;
}

.fields-map-pane {
  flex: 1;
  min-width: 0;
  background: #ffffff;
  border: 1px solid var(--agy-border);
  border-radius: var(--agy-radius-md);
  overflow: hidden;
  box-shadow: var(--agy-shadow-sm);
}

.fields-dossier-pane {
  width: 356px;
  flex-shrink: 0;
  background: #ffffff;
  border: 1px solid var(--agy-border);
  border-radius: var(--agy-radius-md);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-shadow: var(--agy-shadow-sm);
}

.dossier-head {
  padding: 12px;
  border-bottom: 1px solid #eef2f0;
}

.editing-banner {
  padding: 8px 12px;
  background: #fffbeb;
  border-bottom: 1px solid #fde68a;
  color: #b45309;
  font-size: 12px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.dossier-list {
  flex: 1;
  overflow-y: auto;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.dossier-empty {
  padding: 48px 16px;
  text-align: center;
  color: var(--agy-text-muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.field-dossier-card {
  border: 1px solid var(--agy-border);
  border-radius: 10px;
  padding: 12px;
  background: var(--agy-surface-subtle);
  cursor: pointer;
  transition: all 0.16s ease;
}

.field-dossier-card:hover {
  border-color: var(--agy-primary-border);
  background: #ffffff;
  box-shadow: 0 3px 10px rgba(18, 41, 30, 0.05);
}

.field-dossier-card.selected {
  border-color: var(--agy-primary);
  background: #f3faf6;
}

.field-dossier-card.editing {
  border-color: #f59e0b;
  background: #fffdf5;
}

.fd-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.fd-title-group {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.fd-code {
  font-size: 11px;
  font-weight: 700;
  background: var(--agy-primary-light);
  color: var(--agy-primary);
  padding: 1px 6px;
  border-radius: 4px;
  flex-shrink: 0;
}

.fd-name {
  font-size: 14px;
  font-weight: 700;
  color: var(--agy-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.fd-area {
  font-size: 11.5px;
  color: var(--agy-text-muted);
  flex-shrink: 0;
}

.fd-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 7px;
}

.fd-metrics {
  margin-top: 9px;
  padding: 7px 9px;
  background: #ffffff;
  border: 1px solid #edf2ef;
  border-radius: 7px;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
}

.fd-metric-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.fd-metric-label {
  font-size: 10.5px;
  color: var(--agy-text-muted);
}

.fd-metric-val {
  font-size: 12px;
  font-weight: 600;
  color: var(--agy-text-primary);
}

.fd-metric-pill {
  font-size: 11px;
  font-weight: 700;
  color: #166534;
}

.fd-metric-muted {
  font-size: 11.5px;
  color: #94a3b8;
}

.fd-notes {
  font-size: 11.5px;
  color: var(--agy-text-muted);
  margin-top: 6px;
}

.fd-actions {
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px dashed #e5ece8;
  display: flex;
  align-items: center;
  gap: 2px;
}

.px-1 {
  padding: 0 4px !important;
  font-size: 12px !important;
}

.spacer {
  flex: 1;
}
</style>
