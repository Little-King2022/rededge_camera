<template>
  <div class="ws-page workspace-view">
    <!-- Active Project Hero Card / Onboarding Empty State -->
    <div v-if="projectStore.activeProject" class="prj-hero-card">
      <div class="prj-hero-main">
        <div class="prj-hero-badges">
          <span class="prj-pill-live">当前活动项目</span>
          <a-tag v-if="projectStore.activeProject.season" color="cyan" class="m-0">
            {{ projectStore.activeProject.season }}
          </a-tag>
          <a-tag v-if="projectStore.activeProject.cropType" color="green" class="m-0">
            {{ projectStore.activeProject.cropType }}
          </a-tag>
          <span v-if="projectStore.activeProject.location" class="prj-hero-loc">
            <EnvironmentOutlined /> {{ projectStore.activeProject.location }}
          </span>
        </div>

        <h1 class="prj-hero-title">{{ projectStore.activeProject.name }}</h1>
        <p class="prj-hero-desc">
          {{ projectStore.activeProject.description || '围绕该项目统一归档多光谱原始数据、定标配准成果与地块多期农情时序记录。' }}
        </p>

        <!-- Managed Subdirectories Strip -->
        <div v-if="projectStore.projectDirs" class="prj-dirs-bar">
          <span class="prj-dirs-label">
            <FolderOpenOutlined /> 托管空间目录：
          </span>
          <code class="prj-dirs-code" :title="projectStore.projectDirs.workspaceDir">
            {{ projectStore.projectDirs.workspaceDir }}
          </code>
          <div class="prj-dirs-actions">
            <a-tooltip title="打开原始影像目录 (raw)">
              <button type="button" class="dir-chip" @click="openDir(projectStore.projectDirs.rawDir)">
                raw
              </button>
            </a-tooltip>
            <a-tooltip title="打开辐射定标目录 (calibrated)">
              <button type="button" class="dir-chip" @click="openDir(projectStore.projectDirs.calibratedDir)">
                calibrated
              </button>
            </a-tooltip>
            <a-tooltip title="打开波段配准目录 (aligned)">
              <button type="button" class="dir-chip" @click="openDir(projectStore.projectDirs.alignedDir)">
                aligned
              </button>
            </a-tooltip>
            <a-tooltip title="打开光谱分析目录 (analysis)">
              <button type="button" class="dir-chip" @click="openDir(projectStore.projectDirs.analysisDir)">
                analysis
              </button>
            </a-tooltip>
          </div>
        </div>
      </div>

      <div class="prj-hero-actions">
        <a-button @click="openEditProject(projectStore.activeProject)">
          <template #icon><EditOutlined /></template>
          编辑项目信息
        </a-button>
        <a-button type="primary" @click="openCreateProject">
          <template #icon><PlusOutlined /></template>
          新建监测项目
        </a-button>
      </div>
    </div>

    <!-- Onboarding Hero when zero projects exist -->
    <div v-else class="prj-onboarding-card">
      <div class="prj-onboarding-content">
        <div class="prj-onboarding-badge">项目管理型遥感工作台</div>
        <h2>欢迎使用农作物低空多光谱监测工作台</h2>
        <p>
          新建一个监测项目即可开启「<strong>地块空间建档 → 相机采集/挂载原始数据 → 一键定标配准 → 地块级多期时序分析</strong>」全链路闭环管理。支持自动创建标准托管目录，也支持直接关联已有本地影像文件夹而不复制大文件。
        </p>
        <a-space :size="12" class="mt-3">
          <a-button type="primary" size="large" @click="openCreateProject">
            <template #icon><PlusOutlined /></template>
            创建首个监测项目
          </a-button>
          <a-button size="large" @click="router.push('/pipeline')">
            <template #icon><FolderAddOutlined /></template>
            直接挂载已有本地数据目录
          </a-button>
        </a-space>
      </div>
    </div>

    <!-- 4-Stage End-to-End Organic Workflow Stepper -->
    <div class="workflow-ribbon">
      <div
        v-for="(step, idx) in workflowSteps"
        :key="step.key"
        class="wf-step-card"
        @click="step.action()"
      >
        <div class="wf-step-top">
          <span class="wf-step-num">STAGE 0{{ idx + 1 }}</span>
          <span class="wf-step-metric" :class="{ ready: step.ready }">{{ step.metric }}</span>
        </div>
        <div class="wf-step-body">
          <div class="wf-step-icon">
            <component :is="step.icon" />
          </div>
          <div class="wf-step-info">
            <div class="wf-step-title">{{ step.title }}</div>
            <div class="wf-step-desc">{{ step.desc }}</div>
          </div>
        </div>
        <div class="wf-step-cta">
          <span>{{ step.cta }}</span>
          <ArrowRightOutlined />
        </div>
      </div>
    </div>

    <!-- 4 KPI Cards -->
    <div class="ws-stat-grid">
      <div class="ws-stat-card">
        <div>
          <div class="ws-stat-label">纳管地块规模</div>
          <div class="ws-stat-value">{{ scopedFields.length }} <small class="unit-sm">块</small></div>
          <div class="ws-stat-foot">
            总面积 {{ totalAreaMu }} 亩 ({{ totalAreaHa }} ha)
          </div>
        </div>
        <div class="ws-stat-badge" style="background: #e9f5ee; color: #2d6a4f">
          <EnvironmentOutlined />
        </div>
      </div>

      <div class="ws-stat-card">
        <div>
          <div class="ws-stat-label">原始多光谱影像集</div>
          <div class="ws-stat-value">{{ projectStore.rawDatasets.length }} <small class="unit-sm">批</small></div>
          <div class="ws-stat-foot">
            共 {{ totalRawCaptures }} 组 5 波段航拍影像
          </div>
        </div>
        <div class="ws-stat-badge" style="background: #eff6ff; color: #2563eb">
          <CameraOutlined />
        </div>
      </div>

      <div class="ws-stat-card">
        <div>
          <div class="ws-stat-label">定标与配准成果集</div>
          <div class="ws-stat-value">{{ projectStore.processedDatasets.length }} <small class="unit-sm">套</small></div>
          <div class="ws-stat-foot">
            共 {{ totalProcessedTifs }} 幅多波段标准成果 TIF
          </div>
        </div>
        <div class="ws-stat-badge" style="background: #ecfeff; color: #0891b2">
          <ApartmentOutlined />
        </div>
      </div>

      <div class="ws-stat-card">
        <div>
          <div class="ws-stat-label">地块多期农情记录</div>
          <div class="ws-stat-value">{{ projectStore.currentProjectTimeSeries.length }} <small class="unit-sm">条</small></div>
          <div class="ws-stat-foot">
            覆盖 {{ distinctObservationDates }} 个观测期次
          </div>
        </div>
        <div class="ws-stat-badge" style="background: #fef3c7; color: #d97706">
          <LineChartOutlined />
        </div>
      </div>
    </div>

    <!-- Main Two-Column Content -->
    <a-row :gutter="[16, 16]">
      <!-- Left: Datasets Quick Hub + All Projects Manager -->
      <a-col :xs="24" :xl="15">
        <a-card title="当前项目数据资产与流转状态" class="mb-3">
          <template #extra>
            <a-space>
              <a-button size="small" @click="router.push({ path: '/pipeline', query: { tab: 'datasets' } })">
                <FolderAddOutlined /> 挂载 / 管理数据集
              </a-button>
              <a-button
                type="primary"
                size="small"
                @click="router.push({ path: '/pipeline', query: { tab: 'smart' } })"
              >
                <ThunderboltOutlined /> 一键定标配准
              </a-button>
            </a-space>
          </template>

          <a-empty
            v-if="projectStore.currentProjectDatasets.length === 0"
            description="当前项目暂未关联影像数据集"
          >
            <a-space>
              <a-button type="primary" @click="router.push({ path: '/pipeline', query: { tab: 'datasets' } })">
                挂载本地影像文件夹
              </a-button>
              <a-button @click="router.push({ path: '/acquisition', query: { tab: 'files' } })">
                从多光谱相机下载
              </a-button>
            </a-space>
          </a-empty>

          <a-table
            v-else
            :data-source="projectStore.currentProjectDatasets.slice(0, 8)"
            :columns="datasetColumns"
            :pagination="false"
            size="small"
            row-key="id"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'name'">
                <div class="ds-name-cell">
                  <span class="ds-title">{{ record.name }}</span>
                  <span class="ds-meta-line">
                    {{ record.storageMode === 'managed' ? '项目托管' : '外部挂载' }}
                    · {{ formatBytes(record.totalBytes) }}
                    <template v-if="record.hasGeoReference"> · GeoTIFF</template>
                    <template v-else-if="record.hasGpsExif"> · EXIF GPS</template>
                  </span>
                </div>
              </template>

              <template v-else-if="column.key === 'type'">
                <a-tag :color="DATASET_TYPE_META[record.type]?.color || 'default'">
                  {{ DATASET_TYPE_META[record.type]?.label || record.type }}
                </a-tag>
              </template>

              <template v-else-if="column.key === 'period'">
                <div>{{ record.acquisitionDate || '--' }}</div>
                <a-tag v-if="record.growthStage" size="small" color="processing" style="margin-top: 2px">
                  {{ record.growthStage }}
                </a-tag>
              </template>

              <template v-else-if="column.key === 'count'">
                <strong>{{ record.captureCount || record.totalTifFiles || 0 }}</strong> 景
              </template>

              <template v-else-if="column.key === 'actions'">
                <a-space :size="4">
                  <a-button
                    v-if="record.type === 'raw'"
                    type="link"
                    size="small"
                    @click="handoffToPipeline(record)"
                  >
                    去定标配准 →
                  </a-button>
                  <a-button
                    v-else
                    type="link"
                    size="small"
                    @click="handoffToAnalysis(record)"
                  >
                    送入地块分析 →
                  </a-button>
                  <a-button type="text" size="small" @click="openDir(record.directoryPath)" title="打开文件夹">
                    <FolderOpenOutlined />
                  </a-button>
                </a-space>
              </template>
            </template>
          </a-table>
        </a-card>

        <!-- All Projects List -->
        <a-card title="全部监测项目档案">
          <template #extra>
            <a-button type="link" size="small" @click="openCreateProject">
              <PlusOutlined /> 新建项目
            </a-button>
          </template>

          <a-empty v-if="projectStore.projects.length === 0" description="尚未创建项目" />

          <div v-else class="prj-grid">
            <div
              v-for="prj in projectStore.projects"
              :key="prj.id"
              class="prj-item-card"
              :class="{ active: prj.id === projectStore.activeProjectId }"
            >
              <div class="prj-item-top">
                <div class="prj-item-name-wrap">
                  <span class="prj-item-name">{{ prj.name }}</span>
                  <a-tag v-if="prj.id === projectStore.activeProjectId" color="success" size="small">
                    当前使用
                  </a-tag>
                </div>
                <a-space :size="2">
                  <a-button
                    v-if="prj.id !== projectStore.activeProjectId"
                    type="link"
                    size="small"
                    @click="projectStore.setActiveProject(prj.id)"
                  >
                    切换至此项目
                  </a-button>
                  <a-button type="text" size="small" @click="openEditProject(prj)">
                    <EditOutlined />
                  </a-button>
                  <a-popconfirm
                    title="移除项目记录？（不会删除磁盘上的任何影像文件）"
                    ok-text="移除"
                    cancel-text="取消"
                    @confirm="handleDeleteProject(prj.id)"
                  >
                    <a-button type="text" size="small" danger>
                      <DeleteOutlined />
                    </a-button>
                  </a-popconfirm>
                </a-space>
              </div>
              <div class="prj-item-tags">
                <span v-if="prj.season">{{ prj.season }}</span>
                <span v-if="prj.cropType">{{ prj.cropType }}</span>
                <span v-if="prj.location">{{ prj.location }}</span>
              </div>
              <div class="prj-item-path" :title="prj.workspaceDir">
                <FolderOutlined /> {{ prj.workspaceDir || '未指定目录' }}
              </div>
            </div>
          </div>
        </a-card>
      </a-col>

      <!-- Right: Field Health Snapshot & Quick Guidance -->
      <a-col :xs="24" :xl="9">
        <a-card title="地块农情与时序快览" class="mb-3">
          <template #extra>
            <a-space>
              <a-button type="link" size="small" @click="router.push('/fields')">
                管理地块
              </a-button>
              <a-button type="link" size="small" @click="jumpToTimeSeries(null)">
                时序中心 →
              </a-button>
            </a-space>
          </template>

          <a-empty
            v-if="scopedFields.length === 0"
            description="暂无地块边界档案，建议先在地图上勾绘或导入 Shapefile/GeoJSON"
          >
            <a-button type="primary" size="small" @click="router.push('/fields')">
              前往创建地块
            </a-button>
          </a-empty>

          <div v-else class="field-snap-list">
            <div
              v-for="item in fieldHealthRows"
              :key="item.field.id"
              class="field-snap-row"
              @click="jumpToTimeSeries(item.field.id)"
            >
              <div class="field-snap-left">
                <div class="field-snap-title">
                  <span v-if="item.field.fieldNumber" class="field-num-tag">
                    #{{ item.field.fieldNumber }}
                  </span>
                  <span>{{ item.field.name || `地块 ${item.field.id}` }}</span>
                </div>
                <div class="field-snap-sub">
                  {{ formatAreaDual(item.field.area) }}
                  <template v-if="item.field.cropType"> · {{ item.field.cropType }}</template>
                  · 已积累 {{ item.recordCount }} 期记录
                </div>
              </div>

              <div class="field-snap-right">
                <template v-if="item.latest">
                  <div class="ndvi-pill" :style="{ background: getHealthBg(item.latest.stats?.mean), color: getHealthFg(item.latest.stats?.mean) }">
                    {{ item.latest.indexName }} {{ formatNum(item.latest.stats?.mean) }}
                  </div>
                  <div class="field-snap-date">{{ item.latest.observationDate }}</div>
                </template>
                <span v-else class="no-ts-label">待分析</span>
              </div>
            </div>
          </div>
        </a-card>

        <a-card title="工作流衔接说明">
          <div class="guide-steps">
            <div class="guide-item">
              <span class="guide-dot">1</span>
              <div>
                <strong>托管目录 + 外部无损挂载双模</strong>
                <p>新建项目自动生成四级目录，已有历史文件夹（如测试数据集）可在「数据与预处理」直接挂载建索引，零拷贝开销。</p>
              </div>
            </div>
            <div class="guide-item">
              <span class="guide-dot">2</span>
              <div>
                <strong>自动空间落入匹配地块</strong>
                <p>光谱分析与农情反演支持按 GeoTIFF 地理边界自动掩膜统计，或读取单景航拍 EXIF GPS（自动 WGS84↔GCJ02 纠偏）归入对应地块。</p>
              </div>
            </div>
            <div class="guide-item">
              <span class="guide-dot">3</span>
              <div>
                <strong>多期长势趋势与卷帘对比</strong>
                <p>同一地块不同生育期的指标自动沉淀为时间序列曲线，支持多地块对照、双期影像卷帘对比与 CSV 农情报表导出。</p>
              </div>
            </div>
          </div>
        </a-card>
      </a-col>
    </a-row>

    <!-- Create / Edit Project Modal -->
    <a-modal
      v-model:open="projectModalVisible"
      :title="editingProjectId ? '编辑监测项目' : '新建遥感监测项目'"
      :confirm-loading="savingProject"
      ok-text="保存项目"
      cancel-text="取消"
      width="560px"
      @ok="handleSaveProject"
    >
      <a-form layout="vertical" class="mt-2">
        <a-row :gutter="12">
          <a-col :span="15">
            <a-form-item label="项目名称" required>
              <a-input v-model:value="projectForm.name" placeholder="例如：2026白马基地冬小麦氮肥梯度遥感试验" />
            </a-form-item>
          </a-col>
          <a-col :span="9">
            <a-form-item label="年度 / 生长季">
              <a-input v-model:value="projectForm.season" placeholder="例如：2026夏熟季" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-row :gutter="12">
          <a-col :span="12">
            <a-form-item label="主要作物类型">
              <a-input v-model:value="projectForm.cropType" placeholder="例如：冬小麦 / 水稻 / 油菜" />
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="试验地点 / 园区">
              <a-input v-model:value="projectForm.location" placeholder="例如：江苏南京溧水区" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-form-item v-if="!editingProjectId" label="托管工作空间父目录">
          <a-input-group compact>
            <a-input
              v-model:value="projectForm.parentDir"
              style="width: calc(100% - 88px)"
              placeholder="默认使用文档目录下的 RedEdgeProjects"
            />
            <a-button style="width: 88px" @click="pickParentDir">浏览...</a-button>
          </a-input-group>
        </a-form-item>
        <a-form-item v-else label="项目托管工作空间路径">
          <a-input v-model:value="projectForm.workspaceDir" readonly />
        </a-form-item>

        <a-form-item label="试验与项目备注" class="mb-0">
          <a-textarea
            v-model:value="projectForm.description"
            :rows="3"
            placeholder="记录采样频率、传感器高度、处理参数或田间小区设计说明..."
          />
        </a-form-item>
      </a-form>
    </a-modal>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import {
  EnvironmentOutlined,
  FolderOpenOutlined,
  FolderOutlined,
  FolderAddOutlined,
  EditOutlined,
  PlusOutlined,
  DeleteOutlined,
  CameraOutlined,
  ApartmentOutlined,
  LineChartOutlined,
  ThunderboltOutlined,
  ArrowRightOutlined
} from '@ant-design/icons-vue'
import { useProjectStore, DATASET_TYPE_META } from '../stores/project'
import { useAnalysisStore } from '../stores/analysis'

const router = useRouter()
const projectStore = useProjectStore()
const analysisStore = useAnalysisStore()

const projectModalVisible = ref(false)
const editingProjectId = ref(null)
const savingProject = ref(false)

const projectForm = reactive({
  name: '',
  season: `${new Date().getFullYear()}年度`,
  cropType: '',
  location: '',
  parentDir: '',
  workspaceDir: '',
  description: ''
})

onMounted(async () => {
  await Promise.all([
    projectStore.loadProjects(),
    projectStore.loadDatasets(),
    projectStore.loadTimeSeries(),
    analysisStore.loadFields()
  ])
})

const scopedFields = computed(() => {
  const pid = projectStore.activeProjectId
  if (!pid) return analysisStore.fields
  return analysisStore.fields.filter(f => !f.projectId || f.projectId === pid)
})

const totalAreaSqm = computed(() =>
  scopedFields.value.reduce((sum, f) => sum + (Number(f.area) || 0), 0)
)
const totalAreaHa = computed(() => (totalAreaSqm.value / 10000).toFixed(2))
const totalAreaMu = computed(() => ((totalAreaSqm.value / 10000) * 15).toFixed(1))

const totalRawCaptures = computed(() =>
  projectStore.rawDatasets.reduce((sum, d) => sum + (Number(d.captureCount) || 0), 0)
)

const totalProcessedTifs = computed(() =>
  projectStore.processedDatasets.reduce(
    (sum, d) => sum + (Number(d.stackedTifCount || d.captureCount || d.totalTifFiles) || 0),
    0
  )
)

const distinctObservationDates = computed(() => {
  const set = new Set(projectStore.currentProjectTimeSeries.map(r => r.observationDate).filter(Boolean))
  return set.size
})

const workflowSteps = computed(() => [
  {
    key: 'fields',
    title: '地块空间建档',
    desc: '勾绘试验田矢量多边形或导入 Shapefile/GeoJSON，绑定作物属性',
    metric: scopedFields.value.length > 0 ? `${scopedFields.value.length} 块已建档` : '待建档',
    ready: scopedFields.value.length > 0,
    icon: EnvironmentOutlined,
    cta: '进入地块档案中心',
    action: () => router.push('/fields')
  },
  {
    key: 'acquisition',
    title: '设备采集与原始入库',
    desc: '连接多光谱相机实时预览拍照，或无损挂载已有原始影像目录',
    metric: projectStore.rawDatasets.length > 0 ? `${projectStore.rawDatasets.length} 批原始集` : '去采集 / 挂载',
    ready: projectStore.rawDatasets.length > 0,
    icon: CameraOutlined,
    cta: '采集或导入原始影像',
    action: () => router.push('/acquisition')
  },
  {
    key: 'pipeline',
    title: '辐射定标与波段配准',
    desc: '反射率辐射校正与自适应 SIFT 配准一键串联，自动生成成果数据集',
    metric: projectStore.processedDatasets.length > 0 ? `${projectStore.processedDatasets.length} 套成果集` : '待处理',
    ready: projectStore.processedDatasets.length > 0,
    icon: ApartmentOutlined,
    cta: '进入预处理流水线',
    action: () => router.push('/pipeline')
  },
  {
    key: 'analysis',
    title: '光谱反演与地块时序',
    desc: '计算植被指数与农情参数，自动空间落入地块并追踪多期变化曲线',
    metric: projectStore.currentProjectTimeSeries.length > 0 ? `${projectStore.currentProjectTimeSeries.length} 条时序` : '开始分析',
    ready: projectStore.currentProjectTimeSeries.length > 0,
    icon: LineChartOutlined,
    cta: '进入影像与时序分析',
    action: () => router.push('/analysis')
  }
])

const datasetColumns = [
  { title: '数据集名称', key: 'name', dataIndex: 'name' },
  { title: '类型', key: 'type', width: 120 },
  { title: '采集日期 / 生育期', key: 'period', width: 150 },
  { title: '规模', key: 'count', width: 85 },
  { title: '快捷流转', key: 'actions', width: 165, align: 'right' }
]

const fieldHealthRows = computed(() => {
  return scopedFields.value.slice(0, 6).map(field => {
    const recs = projectStore.currentProjectTimeSeries.filter(r => Number(r.fieldId) === Number(field.id))
    const latest = recs.length > 0 ? recs[recs.length - 1] : null
    return {
      field,
      recordCount: recs.length,
      latest
    }
  })
})

function openCreateProject() {
  editingProjectId.value = null
  projectForm.name = ''
  projectForm.season = `${new Date().getFullYear()}年度`
  projectForm.cropType = ''
  projectForm.location = ''
  projectForm.parentDir = projectStore.defaultWorkspaceRoot || ''
  projectForm.workspaceDir = ''
  projectForm.description = ''
  projectModalVisible.value = true
}

function openEditProject(prj) {
  editingProjectId.value = prj.id
  projectForm.name = prj.name || ''
  projectForm.season = prj.season || ''
  projectForm.cropType = prj.cropType || ''
  projectForm.location = prj.location || ''
  projectForm.workspaceDir = prj.workspaceDir || ''
  projectForm.description = prj.description || ''
  projectModalVisible.value = true
}

async function pickParentDir() {
  const res = await window.electronAPI?.project?.selectWorkspaceRoot?.()
  if (res?.success && res.directory) {
    projectForm.parentDir = res.directory
  }
}

async function handleSaveProject() {
  if (!projectForm.name.trim()) {
    message.warning('请填写项目名称')
    return
  }
  savingProject.value = true
  try {
    if (editingProjectId.value) {
      const res = await projectStore.updateProject(editingProjectId.value, {
        name: projectForm.name.trim(),
        season: projectForm.season.trim(),
        cropType: projectForm.cropType.trim(),
        location: projectForm.location.trim(),
        description: projectForm.description.trim()
      })
      if (res?.success) {
        message.success('项目信息已更新')
        projectModalVisible.value = false
      }
    } else {
      const res = await projectStore.createProject({
        name: projectForm.name.trim(),
        season: projectForm.season.trim(),
        cropType: projectForm.cropType.trim(),
        location: projectForm.location.trim(),
        parentDir: projectForm.parentDir.trim() || undefined,
        description: projectForm.description.trim()
      })
      if (res?.success) {
        message.success(`项目「${res.project.name}」已创建`)
        projectModalVisible.value = false
      } else {
        message.error(res?.error || '创建失败')
      }
    }
  } finally {
    savingProject.value = false
  }
}

async function handleDeleteProject(id) {
  const res = await projectStore.deleteProject(id)
  if (res?.success) {
    message.success('已移除项目记录')
  }
}

async function openDir(dirPath) {
  if (!dirPath) return
  const res = await window.electronAPI?.app?.openPath?.(dirPath)
  if (res && !res.success && res.error) {
    message.warning(`无法打开目录：${res.error}`)
  }
}

function handoffToPipeline(dataset) {
  projectStore.setWorkflowIntent({
    target: 'pipeline',
    tab: 'smart',
    datasetId: dataset.id
  })
  router.push({ path: '/pipeline', query: { tab: 'smart' } })
}

function handoffToAnalysis(dataset) {
  projectStore.setWorkflowIntent({
    target: 'analysis',
    subView: 'spectral',
    datasetId: dataset.id
  })
  router.push('/analysis')
}

function jumpToTimeSeries(fieldId) {
  projectStore.setWorkflowIntent({
    target: 'analysis',
    subView: 'timeseries',
    fieldId: fieldId || undefined
  })
  router.push('/analysis')
}

function formatBytes(bytes) {
  const n = Number(bytes) || 0
  if (n <= 0) return '0 MB'
  if (n >= 1024 * 1024 * 1024) return `${(n / 1024 / 1024 / 1024).toFixed(2)} GB`
  return `${(n / 1024 / 1024).toFixed(1)} MB`
}

function formatAreaDual(area) {
  const a = Number(area) || 0
  if (a <= 0) return '--'
  const mu = ((a / 10000) * 15).toFixed(1)
  return `${mu} 亩`
}

function formatNum(v) {
  const n = Number(v)
  return Number.isFinite(n) ? n.toFixed(3) : '--'
}

function getHealthBg(val) {
  const v = Number(val)
  if (!Number.isFinite(v)) return '#f1f5f9'
  if (v >= 0.6) return '#dcfce7'
  if (v >= 0.35) return '#fef9c3'
  return '#fee2e2'
}

function getHealthFg(val) {
  const v = Number(val)
  if (!Number.isFinite(v)) return '#475569'
  if (v >= 0.6) return '#166534'
  if (v >= 0.35) return '#854d0e'
  return '#991b1b'
}
</script>

<style scoped>
.m-0 {
  margin: 0 !important;
}

.unit-sm {
  font-size: 13px;
  font-weight: 500;
  color: var(--agy-text-muted);
}

/* Hero Card */
.prj-hero-card {
  background: linear-gradient(135deg, #ffffff 0%, #f1f9f4 100%);
  border: 1px solid #cce5d6;
  border-radius: var(--agy-radius-lg);
  padding: 20px 24px;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  box-shadow: var(--agy-shadow-sm);
}

.prj-hero-badges {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.prj-pill-live {
  background: #2d6a4f;
  color: #ffffff;
  font-size: 11px;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
}

.prj-hero-loc {
  font-size: 12.5px;
  color: var(--agy-text-secondary);
}

.prj-hero-title {
  font-size: 21px;
  font-weight: 700;
  color: var(--agy-text-primary);
  margin: 0;
}

.prj-hero-desc {
  font-size: 13px;
  color: var(--agy-text-secondary);
  margin: 6px 0 0;
  max-width: 780px;
}

.prj-dirs-bar {
  margin-top: 14px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: var(--agy-text-secondary);
}

.prj-dirs-code {
  background: rgba(45, 106, 79, 0.08);
  color: #1b4332;
  padding: 2px 8px;
  border-radius: 5px;
  font-size: 11.5px;
  max-width: 420px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prj-dirs-actions {
  display: inline-flex;
  gap: 5px;
}

.dir-chip {
  border: 1px solid var(--agy-primary-border);
  background: #ffffff;
  color: var(--agy-primary);
  border-radius: 5px;
  padding: 1px 8px;
  font-size: 11.5px;
  font-family: Consolas, monospace;
  cursor: pointer;
  transition: all 0.15s ease;
}

.dir-chip:hover {
  background: var(--agy-primary);
  color: #ffffff;
}

.prj-hero-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

/* Onboarding Card */
.prj-onboarding-card {
  background: linear-gradient(135deg, #163729 0%, #2d6a4f 100%);
  color: #ffffff;
  border-radius: var(--agy-radius-lg);
  padding: 28px 32px;
  box-shadow: var(--agy-shadow-md);
}

.prj-onboarding-badge {
  display: inline-block;
  font-size: 11.5px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.16);
  padding: 3px 10px;
  border-radius: 999px;
  margin-bottom: 10px;
}

.prj-onboarding-content h2 {
  color: #ffffff;
  font-size: 22px;
  font-weight: 700;
  margin-bottom: 8px;
}

.prj-onboarding-content p {
  color: rgba(255, 255, 255, 0.86);
  font-size: 13.5px;
  max-width: 760px;
  line-height: 1.65;
}

/* 4-Stage Workflow Ribbon */
.workflow-ribbon {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.wf-step-card {
  background: #ffffff;
  border: 1px solid var(--agy-border);
  border-radius: var(--agy-radius-md);
  padding: 14px 16px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  transition: all 0.18s ease;
  box-shadow: var(--agy-shadow-sm);
}

.wf-step-card:hover {
  border-color: var(--agy-primary);
  transform: translateY(-2px);
  box-shadow: var(--agy-shadow-md);
}

.wf-step-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.wf-step-num {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.7px;
  color: var(--agy-text-muted);
}

.wf-step-metric {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 999px;
  background: #f1f5f3;
  color: var(--agy-text-secondary);
  font-weight: 600;
}

.wf-step-metric.ready {
  background: var(--agy-primary-light);
  color: var(--agy-primary);
}

.wf-step-body {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.wf-step-icon {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--agy-primary-light);
  color: var(--agy-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  flex-shrink: 0;
}

.wf-step-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--agy-text-primary);
}

.wf-step-desc {
  font-size: 12px;
  color: var(--agy-text-muted);
  line-height: 1.45;
  margin-top: 3px;
}

.wf-step-cta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 600;
  color: var(--agy-primary);
  padding-top: 8px;
  border-top: 1px dashed #e9efec;
}

/* Dataset Table Cells */
.ds-name-cell {
  display: flex;
  flex-direction: column;
}

.ds-title {
  font-weight: 600;
  color: var(--agy-text-primary);
}

.ds-meta-line {
  font-size: 11.5px;
  color: var(--agy-text-muted);
}

/* Projects Grid */
.prj-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.prj-item-card {
  border: 1px solid var(--agy-border);
  border-radius: 9px;
  padding: 12px 14px;
  background: var(--agy-surface-subtle);
  transition: all 0.16s ease;
}

.prj-item-card.active {
  background: #f3faf6;
  border-color: var(--agy-primary-border);
}

.prj-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.prj-item-name-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.prj-item-name {
  font-weight: 600;
  color: var(--agy-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prj-item-tags {
  display: flex;
  gap: 8px;
  font-size: 12px;
  color: var(--agy-text-secondary);
  margin-top: 6px;
}

.prj-item-path {
  font-size: 11px;
  color: var(--agy-text-muted);
  margin-top: 6px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Field Snap List */
.field-snap-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.field-snap-row {
  padding: 10px 12px;
  border: 1px solid var(--agy-border);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.field-snap-row:hover {
  border-color: var(--agy-primary-border);
  background: #f7fbf9;
}

.field-snap-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--agy-text-primary);
  display: flex;
  align-items: center;
  gap: 6px;
}

.field-num-tag {
  font-size: 11px;
  background: #eaf2ee;
  color: var(--agy-primary);
  padding: 0 5px;
  border-radius: 4px;
}

.field-snap-sub {
  font-size: 11.5px;
  color: var(--agy-text-muted);
  margin-top: 2px;
}

.field-snap-right {
  text-align: right;
  flex-shrink: 0;
}

.ndvi-pill {
  font-size: 11.5px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  display: inline-block;
}

.field-snap-date {
  font-size: 11px;
  color: var(--agy-text-muted);
  margin-top: 2px;
}

.no-ts-label {
  font-size: 11.5px;
  color: var(--agy-text-muted);
}

/* Guide Steps */
.guide-steps {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.guide-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.guide-dot {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--agy-primary-light);
  color: var(--agy-primary);
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.guide-item strong {
  font-size: 13px;
  color: var(--agy-text-primary);
  display: block;
}

.guide-item p {
  font-size: 12px;
  color: var(--agy-text-muted);
  line-height: 1.5;
  margin: 2px 0 0;
}
</style>
