<template>
  <a-config-provider :theme="themeConfig" :locale="antdLocale">
    <div id="app" class="ws-shell">
      <!-- Left Collapsible Workflow Sidebar -->
      <aside class="ws-sidebar" :class="{ collapsed: sidebarCollapsed }">
        <div class="ws-brand" @click="router.push('/workspace')">
          <div class="ws-brand-mark">
            <svg viewBox="0 0 28 28" width="22" height="22" fill="none">
              <rect x="2" y="2" width="24" height="24" rx="7" fill="url(#leafGrad)" />
              <path
                d="M9 18.5C9 13 13.5 9.5 19.5 9C19 15 15.5 19 10 19.2M9.5 18.8L15.5 13"
                stroke="#ffffff"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
              <defs>
                <linearGradient id="leafGrad" x1="2" y1="2" x2="26" y2="26" gradientUnits="userSpaceOnUse">
                  <stop stop-color="#52b788" />
                  <stop offset="1" stop-color="#2d6a4f" />
                </linearGradient>
              </defs>
            </svg>
          </div>
          <div v-if="!sidebarCollapsed" class="ws-brand-text">
            <div class="ws-brand-title">农作物低空监测</div>
            <div class="ws-brand-sub">RedEdge Workspace</div>
          </div>
        </div>

        <nav class="ws-nav">
          <div v-for="group in navGroups" :key="group.key" class="ws-nav-group">
            <div v-if="!sidebarCollapsed" class="ws-nav-group-label">{{ group.label }}</div>
            <a-tooltip
              v-for="item in group.items"
              :key="item.path"
              :title="sidebarCollapsed ? item.title : ''"
              placement="right"
            >
              <button
                type="button"
                class="ws-nav-item"
                :class="{ active: isNavActive(item.path) }"
                @click="router.push(item.path)"
              >
                <component :is="item.icon" class="ws-nav-icon" />
                <span v-if="!sidebarCollapsed" class="ws-nav-title">{{ item.title }}</span>
                <span
                  v-if="!sidebarCollapsed && item.badge !== null && item.badge !== undefined"
                  class="ws-nav-badge"
                  :class="item.badgeType"
                >
                  {{ item.badge }}
                </span>
              </button>
            </a-tooltip>
          </div>
        </nav>

        <div class="ws-sidebar-footer">
          <a-tooltip :title="sidebarCollapsed ? '系统设置' : ''" placement="right">
            <button
              type="button"
              class="ws-nav-item"
              :class="{ active: isNavActive('/settings') }"
              @click="router.push('/settings')"
            >
              <SettingOutlined class="ws-nav-icon" />
              <span v-if="!sidebarCollapsed" class="ws-nav-title">系统设置</span>
            </button>
          </a-tooltip>

          <button
            type="button"
            class="ws-collapse-btn"
            @click="sidebarCollapsed = !sidebarCollapsed"
            :title="sidebarCollapsed ? '展开导航栏' : '收起导航栏'"
          >
            <MenuUnfoldOutlined v-if="sidebarCollapsed" />
            <MenuFoldOutlined v-else />
            <span v-if="!sidebarCollapsed">收起侧栏</span>
          </button>
        </div>
      </aside>

      <!-- Right Workspace Area -->
      <div class="ws-main">
        <!-- Top Global Context Bar -->
        <header class="ws-topbar">
          <div class="ws-topbar-left">
            <div class="ws-route-heading">
              <span class="ws-route-stage">{{ currentRouteMeta.stage }}</span>
              <span class="ws-route-sep">/</span>
              <span class="ws-route-name">{{ currentRouteMeta.title }}</span>
            </div>

            <!-- Global Active Project Switcher -->
            <div class="ws-project-switcher">
              <a-dropdown :trigger="['click']">
                <button type="button" class="ws-project-pill">
                  <FolderOpenFilled class="ws-project-pill-icon" />
                  <span class="ws-project-pill-label">
                    {{ projectStore.activeProject ? projectStore.activeProject.name : '未选择项目（点击创建）' }}
                  </span>
                  <a-tag
                    v-if="projectStore.activeProject?.cropType"
                    color="success"
                    class="ws-project-crop-tag"
                  >
                    {{ projectStore.activeProject.cropType }}
                  </a-tag>
                  <DownOutlined class="ws-project-caret" />
                </button>
                <template #overlay>
                  <div class="ws-project-dropdown">
                    <div class="ws-project-dropdown-head">
                      <span>切换当前活动项目</span>
                      <a-button type="link" size="small" @click="openQuickCreateProject">
                        <PlusOutlined /> 新建项目
                      </a-button>
                    </div>
                    <div v-if="projectStore.projects.length === 0" class="ws-project-dropdown-empty">
                      暂无项目，新建项目后可自动归档管理原始影像、定标配准成果与地块时序。
                    </div>
                    <div v-else class="ws-project-dropdown-list">
                      <div
                        v-for="prj in projectStore.projects"
                        :key="prj.id"
                        class="ws-project-dropdown-item"
                        :class="{ active: prj.id === projectStore.activeProjectId }"
                        @click="handleSwitchProject(prj.id)"
                      >
                        <div class="ws-prj-item-main">
                          <span class="ws-prj-item-name">{{ prj.name }}</span>
                          <span class="ws-prj-item-meta">
                            {{ prj.season || '' }} {{ prj.cropType ? `· ${prj.cropType}` : '' }}
                          </span>
                        </div>
                        <CheckOutlined v-if="prj.id === projectStore.activeProjectId" class="ws-prj-check" />
                      </div>
                    </div>
                    <div class="ws-project-dropdown-foot">
                      <a-button size="small" block @click="router.push('/workspace')">
                        进入项目工作台管理全部项目
                      </a-button>
                    </div>
                  </div>
                </template>
              </a-dropdown>
            </div>
          </div>

          <div class="ws-topbar-right">
            <!-- Camera Quick Pill -->
            <a-tooltip :title="cameraTooltip">
              <button
                type="button"
                class="ws-status-pill"
                :class="{ online: cameraStore.hasActiveProfile }"
                @click="router.push('/acquisition')"
              >
                <span class="ws-dot" :class="cameraStore.hasActiveProfile ? 'green' : 'slate'" />
                <VideoCameraOutlined />
                <span>{{ cameraStore.activeProfile ? cameraStore.activeProfile.name : '相机未连接' }}</span>
              </button>
            </a-tooltip>

            <!-- Python Engine Quick Pill -->
            <a-tooltip :title="pythonEngineHealthy ? 'Python 多光谱算法服务运行正常' : '点击一键启动本地 Python 多光谱处理引擎'">
              <button
                type="button"
                class="ws-status-pill"
                :class="{ online: pythonEngineHealthy, warning: !pythonEngineHealthy }"
                :disabled="startingPython"
                @click="handlePythonPillClick"
              >
                <LoadingOutlined v-if="startingPython" />
                <span v-else class="ws-dot" :class="pythonEngineHealthy ? 'green' : 'amber'" />
                <span>{{ startingPython ? '引擎启动中...' : (pythonEngineHealthy ? '算法引擎就绪' : '启动算法引擎') }}</span>
              </button>
            </a-tooltip>

            <!-- Global Task Center Drawer Trigger -->
            <button type="button" class="ws-status-pill" @click="taskDrawerOpen = true">
              <a-badge :count="activeTaskCount" :offset="[4, -2]" size="small">
                <ThunderboltOutlined style="font-size: 13px; color: var(--agy-primary)" />
              </a-badge>
              <span>任务中心</span>
            </button>

            <!-- Language Switch -->
            <button type="button" class="ws-lang-btn" @click="toggleLocale" title="切换语言 / Switch Language">
              {{ locale === 'zh-CN' ? 'EN' : '中' }}
            </button>

            <div class="ws-topbar-divider" />

            <!-- Window Controls -->
            <div class="ws-win-controls">
              <button type="button" class="ws-win-btn" @click="handleMinimize" title="最小化">
                <MinusOutlined />
              </button>
              <button type="button" class="ws-win-btn" @click="handleToggleMaximize" title="最大化/还原">
                <BorderOutlined />
              </button>
              <button type="button" class="ws-win-btn close" @click="handleClose" title="退出程序">
                <CloseOutlined />
              </button>
            </div>
          </div>
        </header>

        <!-- Main Router Canvas -->
        <main class="ws-viewport" :class="{ 'full-bleed': isFullBleedRoute }">
          <router-view v-slot="{ Component }">
            <transition name="ws-route" mode="out-in">
              <component :is="Component" />
            </transition>
          </router-view>
        </main>

        <!-- Bottom Compact Status Bar -->
        <StatusBar />
      </div>

      <!-- Quick Create Project Modal (accessible from anywhere) -->
      <a-modal
        v-model:open="quickProjectModalVisible"
        title="新建监测项目"
        :confirm-loading="creatingProject"
        ok-text="创建并激活"
        cancel-text="取消"
        width="540px"
        @ok="handleQuickCreateProject"
      >
        <a-form layout="vertical" class="mt-2">
          <a-row :gutter="12">
            <a-col :span="15">
              <a-form-item label="项目名称" required>
                <a-input
                  v-model:value="newProjectForm.name"
                  placeholder="例如：2026江浦试验站冬小麦长势监测"
                />
              </a-form-item>
            </a-col>
            <a-col :span="9">
              <a-form-item label="年度 / 季别">
                <a-input v-model:value="newProjectForm.season" placeholder="例如：2026夏熟季" />
              </a-form-item>
            </a-col>
          </a-row>
          <a-row :gutter="12">
            <a-col :span="12">
              <a-form-item label="主要监测作物">
                <a-input v-model:value="newProjectForm.cropType" placeholder="例如：冬小麦 / 水稻 / 玉米" />
              </a-form-item>
            </a-col>
            <a-col :span="12">
              <a-form-item label="基地 / 区域位置">
                <a-input v-model:value="newProjectForm.location" placeholder="例如：南京农业大学白马基地" />
              </a-form-item>
            </a-col>
          </a-row>
          <a-form-item label="项目托管工作空间根目录">
            <a-input-group compact>
              <a-input
                v-model:value="newProjectForm.parentDir"
                style="width: calc(100% - 88px)"
                placeholder="自动在其下创建项目专属 raw / calibrated / aligned / analysis 目录"
              />
              <a-button style="width: 88px" @click="handlePickWorkspaceRoot">浏览...</a-button>
            </a-input-group>
            <div style="font-size: 12px; color: var(--agy-text-muted); margin-top: 4px">
              将自动生成标准子目录结构（raw / calibrated / aligned / analysis），同时支持挂载任意外部数据目录。
            </div>
          </a-form-item>
          <a-form-item label="项目说明（可选）" class="mb-0">
            <a-textarea
              v-model:value="newProjectForm.description"
              :rows="2"
              placeholder="记录试验方案、航高、传感器配置或农艺备注..."
            />
          </a-form-item>
        </a-form>
      </a-modal>

      <!-- Global Task Center Drawer -->
      <a-drawer
        v-model:open="taskDrawerOpen"
        title="全局后台任务中心"
        placement="right"
        :width="420"
      >
        <div class="ws-task-drawer">
          <div class="ws-task-section">
            <div class="ws-task-sec-head">
              <span>光谱与农情分析任务 ({{ analysisStore.sortedJobs.length }})</span>
              <a-button type="link" size="small" @click="router.push('/analysis'); taskDrawerOpen = false">
                前往分析中心
              </a-button>
            </div>
            <a-empty
              v-if="analysisStore.sortedJobs.length === 0"
              description="暂无分析任务"
              :image-style="{ height: '48px' }"
            />
            <div v-else class="ws-task-list">
              <div
                v-for="job in analysisStore.sortedJobs.slice(0, 8)"
                :key="job.id"
                class="ws-task-card"
              >
                <div class="ws-task-row">
                  <a-tag :color="jobStatusColor(job.status)" size="small">{{ job.status }}</a-tag>
                  <strong>{{ job.index_name || job.index_type?.toUpperCase() }}</strong>
                  <span class="ws-task-time">{{ formatShortTime(job.created_at) }}</span>
                </div>
                <div class="ws-task-sub">{{ getBasename(job.tif_path) }}</div>
                <a-progress
                  v-if="job.status === 'running' || job.status === 'pending'"
                  :percent="job.progress || 0"
                  size="small"
                  status="active"
                />
              </div>
            </div>
          </div>

          <a-divider style="margin: 14px 0" />

          <div class="ws-task-section">
            <div class="ws-task-sec-head">
              <span>相机下载队列 ({{ downloadStore.downloads.length }})</span>
              <a-button
                type="link"
                size="small"
                @click="router.push({ path: '/acquisition', query: { tab: 'files' } }); taskDrawerOpen = false"
              >
                前往文件同步
              </a-button>
            </div>
            <a-empty
              v-if="downloadStore.downloads.length === 0"
              description="暂无下载任务"
              :image-style="{ height: '48px' }"
            />
            <div v-else class="ws-task-list">
              <div
                v-for="dl in downloadStore.downloads.slice(0, 6)"
                :key="dl.id"
                class="ws-task-card"
              >
                <div class="ws-task-row">
                  <a-tag :color="jobStatusColor(dl.status)" size="small">{{ dl.status }}</a-tag>
                  <span class="ws-task-sub" style="margin: 0">{{ getBasename(dl.remote_path) }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </a-drawer>
    </div>
  </a-config-provider>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Modal, message } from 'ant-design-vue'
import {
  AppstoreOutlined,
  EnvironmentOutlined,
  VideoCameraOutlined,
  ApartmentOutlined,
  LineChartOutlined,
  SettingOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  FolderOpenFilled,
  DownOutlined,
  PlusOutlined,
  CheckOutlined,
  ThunderboltOutlined,
  LoadingOutlined,
  BorderOutlined,
  CloseOutlined,
  MinusOutlined
} from '@ant-design/icons-vue'
import enUS from 'ant-design-vue/es/locale/en_US'
import zhCN from 'ant-design-vue/es/locale/zh_CN'
import StatusBar from './components/StatusBar.vue'
import { useProjectStore } from './stores/project'
import { useCameraStore } from './stores/camera'
import { useAnalysisStore } from './stores/analysis'
import { useDownloadStore } from './stores/download'

const router = useRouter()
const route = useRoute()
const { t, locale } = useI18n()

const projectStore = useProjectStore()
const cameraStore = useCameraStore()
const analysisStore = useAnalysisStore()
const downloadStore = useDownloadStore()

const sidebarCollapsed = ref(false)
const taskDrawerOpen = ref(false)
const startingPython = ref(false)
const quickProjectModalVisible = ref(false)
const creatingProject = ref(false)

const newProjectForm = reactive({
  name: '',
  season: `${new Date().getFullYear()}年度`,
  cropType: '',
  location: '',
  parentDir: '',
  description: ''
})

const antdLocale = computed(() => (locale.value === 'zh-CN' ? zhCN : enUS))

const themeConfig = {
  token: {
    colorPrimary: '#2d6a4f',
    colorSuccess: '#40916c',
    colorWarning: '#d97706',
    colorError: '#dc2626',
    colorInfo: '#2563eb',
    borderRadius: 8,
    fontSize: 14
  }
}

const pythonEngineHealthy = computed(() => Boolean(analysisStore.pythonServiceStatus?.isHealthy))

const projectScopedFieldCount = computed(() => {
  const pid = projectStore.activeProjectId
  if (!pid) return analysisStore.fields.length
  return analysisStore.fields.filter(f => !f.projectId || f.projectId === pid).length
})

const navGroups = computed(() => [
  {
    key: 'project_space',
    label: '项目与空间建档',
    items: [
      {
        path: '/workspace',
        title: '项目工作台',
        icon: AppstoreOutlined,
        badge: projectStore.projects.length || null,
        badgeType: 'neutral'
      },
      {
        path: '/fields',
        title: '地块档案管理',
        icon: EnvironmentOutlined,
        badge: projectScopedFieldCount.value || null,
        badgeType: 'neutral'
      }
    ]
  },
  {
    key: 'data_pipeline',
    label: '采集与数据工程',
    items: [
      {
        path: '/acquisition',
        title: '设备与影像采集',
        icon: VideoCameraOutlined,
        badge: cameraStore.hasActiveProfile ? '在线' : null,
        badgeType: 'online'
      },
      {
        path: '/pipeline',
        title: '数据与预处理',
        icon: ApartmentOutlined,
        badge: projectStore.currentProjectDatasets.length || null,
        badgeType: 'neutral'
      }
    ]
  },
  {
    key: 'remote_sensing',
    label: '农情分析与决策',
    items: [
      {
        path: '/analysis',
        title: '影像与时序分析',
        icon: LineChartOutlined,
        badge: projectStore.currentProjectTimeSeries.length || null,
        badgeType: 'accent'
      }
    ]
  }
])

const currentRouteMeta = computed(() => {
  const map = {
    '/workspace': { stage: '项目与空间', title: '项目工作台' },
    '/fields': { stage: '项目与空间', title: '地块档案管理' },
    '/acquisition': { stage: '采集与数据工程', title: '设备与影像采集中心' },
    '/pipeline': { stage: '采集与数据工程', title: '数据资产与定标配准流水线' },
    '/analysis': { stage: '农情分析与决策', title: '多光谱影像与地块时序分析' },
    '/settings': { stage: '系统配置', title: '系统与授权设置' }
  }
  return map[route.path] || { stage: '工作台', title: t('app.title') }
})

const isFullBleedRoute = computed(() => ['/fields', '/analysis'].includes(route.path))

const cameraTooltip = computed(() => {
  if (!cameraStore.activeProfile) return '当前未激活相机配置，点击进入设备中心配置连接'
  const p = cameraStore.activeProfile
  return `当前激活相机：${p.name} (${p.protocol}://${p.host}:${p.port})`
})

const activeTaskCount = computed(() => {
  const pendingAnalysis = analysisStore.pendingJobs.length
  const pendingDownloads = downloadStore.downloads.filter(
    d => d.status === 'pending' || d.status === 'downloading'
  ).length
  return pendingAnalysis + pendingDownloads
})

function isNavActive(targetPath) {
  return route.path === targetPath || route.path.startsWith(`${targetPath}/`)
}

let statusTimer = null

onMounted(async () => {
  await Promise.all([
    projectStore.initialize(),
    cameraStore.loadProfiles(),
    cameraStore.loadActiveProfile(),
    analysisStore.loadFields(),
    analysisStore.checkPythonService(),
    analysisStore.loadJobs(),
    downloadStore.loadDownloads?.()
  ])
  if (analysisStore.pythonServiceStatus?.isHealthy) {
    analysisStore.loadPresets()
  }

  statusTimer = setInterval(() => {
    analysisStore.checkPythonService()
  }, 8000)
})

onUnmounted(() => {
  if (statusTimer) clearInterval(statusTimer)
})

async function handleSwitchProject(id) {
  await projectStore.setActiveProject(id)
  message.success(`已切换至项目：${projectStore.activeProject?.name || ''}`)
}

function openQuickCreateProject() {
  newProjectForm.name = ''
  newProjectForm.cropType = ''
  newProjectForm.location = ''
  newProjectForm.description = ''
  newProjectForm.parentDir = projectStore.defaultWorkspaceRoot || ''
  quickProjectModalVisible.value = true
}

async function handlePickWorkspaceRoot() {
  const res = await window.electronAPI?.project?.selectWorkspaceRoot?.()
  if (res?.success && res.directory) {
    newProjectForm.parentDir = res.directory
  }
}

async function handleQuickCreateProject() {
  if (!newProjectForm.name.trim()) {
    message.warning('请输入项目名称')
    return
  }
  creatingProject.value = true
  try {
    const res = await projectStore.createProject({
      name: newProjectForm.name.trim(),
      season: newProjectForm.season.trim(),
      cropType: newProjectForm.cropType.trim(),
      location: newProjectForm.location.trim(),
      parentDir: newProjectForm.parentDir.trim() || undefined,
      description: newProjectForm.description.trim()
    })
    if (res?.success) {
      message.success(`项目「${res.project.name}」已创建并设为当前项目`)
      quickProjectModalVisible.value = false
    } else {
      message.error(res?.error || '创建项目失败')
    }
  } finally {
    creatingProject.value = false
  }
}

async function handlePythonPillClick() {
  if (pythonEngineHealthy.value) {
    message.info('Python 多光谱处理引擎运行正常')
    return
  }
  startingPython.value = true
  try {
    const ok = await analysisStore.startPythonService()
    if (ok) {
      message.success('Python 算法引擎启动成功')
      await analysisStore.loadPresets()
    } else {
      message.error('Python 算法引擎启动失败，请检查环境配置')
    }
  } finally {
    startingPython.value = false
  }
}

async function toggleLocale() {
  const next = locale.value === 'zh-CN' ? 'en-US' : 'zh-CN'
  locale.value = next
  await window.electronAPI?.settings?.set?.('language', next)
}

const handleMinimize = () => {
  window.electronAPI?.window?.minimize?.()
}

const handleToggleMaximize = () => {
  window.electronAPI?.window?.toggleMaximize?.()
}

const handleClose = () => {
  Modal.confirm({
    title: t('app.windowControls.exitConfirmTitle'),
    content: t('app.windowControls.exitConfirmContent'),
    okText: t('app.windowControls.exitConfirmOk'),
    cancelText: t('app.windowControls.exitConfirmCancel'),
    onOk: () => window.electronAPI?.window?.close?.()
  })
}

function jobStatusColor(s) {
  return {
    pending: 'default',
    running: 'processing',
    downloading: 'processing',
    completed: 'success',
    failed: 'error',
    cancelled: 'warning'
  }[s] || 'default'
}

function getBasename(p) {
  if (!p) return ''
  return String(p).replace(/\\/g, '/').split('/').pop() || p
}

function formatShortTime(d) {
  if (!d) return ''
  try {
    return new Date(d).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}
</script>

<style scoped>
.ws-shell {
  display: flex;
  width: 100vw;
  height: 100vh;
  overflow: hidden;
  background: var(--agy-canvas-bg);
}

/* ===== Left Sidebar ===== */
.ws-sidebar {
  width: 224px;
  flex-shrink: 0;
  background: linear-gradient(180deg, var(--agy-sidebar-bg-start) 0%, var(--agy-sidebar-bg-mid) 58%, var(--agy-sidebar-bg-end) 100%);
  color: rgba(255, 255, 255, 0.85);
  display: flex;
  flex-direction: column;
  border-right: 1px solid rgba(255, 255, 255, 0.06);
  transition: width 0.22s cubic-bezier(0.22, 1, 0.36, 1);
  z-index: 200;
  user-select: none;
}

.ws-sidebar.collapsed {
  width: 66px;
}

.ws-brand {
  height: var(--header-height);
  padding: 0 16px;
  display: flex;
  align-items: center;
  gap: 11px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  cursor: pointer;
  -webkit-app-region: drag;
}

.ws-sidebar.collapsed .ws-brand {
  justify-content: center;
  padding: 0;
}

.ws-brand-mark {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.08);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.16);
  -webkit-app-region: no-drag;
}

.ws-brand-title {
  font-size: 14.5px;
  font-weight: 700;
  color: #ffffff;
  letter-spacing: 0.3px;
  line-height: 1.2;
  white-space: nowrap;
}

.ws-brand-sub {
  font-size: 10.5px;
  color: rgba(183, 228, 199, 0.72);
  letter-spacing: 0.4px;
  margin-top: 2px;
  white-space: nowrap;
}

.ws-nav {
  flex: 1;
  overflow-y: auto;
  padding: 12px 10px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.ws-nav-group {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.ws-nav-group-label {
  font-size: 11px;
  font-weight: 600;
  color: rgba(183, 228, 199, 0.5);
  padding: 2px 10px 4px;
  letter-spacing: 0.6px;
}

.ws-nav-item {
  width: 100%;
  border: none;
  background: transparent;
  color: rgba(255, 255, 255, 0.74);
  height: 40px;
  padding: 0 12px;
  border-radius: 9px;
  display: flex;
  align-items: center;
  gap: 11px;
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.16s ease;
  position: relative;
  text-align: left;
}

.ws-sidebar.collapsed .ws-nav-item {
  justify-content: center;
  padding: 0;
}

.ws-nav-item:hover {
  background: rgba(255, 255, 255, 0.08);
  color: #ffffff;
}

.ws-nav-item.active {
  background: linear-gradient(90deg, rgba(82, 183, 136, 0.24) 0%, rgba(82, 183, 136, 0.1) 100%);
  color: #ffffff;
  font-weight: 600;
  box-shadow: inset 3px 0 0 #74c69d;
}

.ws-nav-icon {
  font-size: 16px;
  flex-shrink: 0;
}

.ws-nav-item.active .ws-nav-icon {
  color: #95d5b2;
}

.ws-nav-title {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ws-nav-badge {
  font-size: 11px;
  line-height: 18px;
  padding: 0 6px;
  border-radius: 999px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.12);
  color: rgba(255, 255, 255, 0.88);
}

.ws-nav-badge.online {
  background: rgba(82, 183, 136, 0.28);
  color: #b7e4c7;
}

.ws-nav-badge.accent {
  background: rgba(116, 198, 157, 0.28);
  color: #d8f3dc;
}

.ws-sidebar-footer {
  padding: 8px 10px 12px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ws-collapse-btn {
  width: 100%;
  height: 34px;
  border: none;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.05);
  color: rgba(255, 255, 255, 0.65);
  font-size: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  cursor: pointer;
  transition: all 0.16s ease;
}

.ws-collapse-btn:hover {
  background: rgba(255, 255, 255, 0.12);
  color: #ffffff;
}

/* ===== Main Column ===== */
.ws-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  height: 100vh;
}

/* ===== Top Global Context Bar ===== */
.ws-topbar {
  height: var(--header-height);
  flex-shrink: 0;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--agy-border);
  padding: 0 12px 0 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  -webkit-app-region: drag;
  z-index: 150;
}

.ws-topbar-left {
  display: flex;
  align-items: center;
  gap: 18px;
  min-width: 0;
}

.ws-route-heading {
  display: flex;
  align-items: center;
  gap: 7px;
  white-space: nowrap;
}

.ws-route-stage {
  font-size: 12.5px;
  color: var(--agy-text-muted);
  font-weight: 500;
}

.ws-route-sep {
  color: #cbd5e1;
  font-size: 12px;
}

.ws-route-name {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--agy-text-primary);
}

.ws-project-switcher {
  -webkit-app-region: no-drag;
}

.ws-project-pill {
  height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  border: 1px solid var(--agy-primary-border);
  background: linear-gradient(180deg, #f5fbf7 0%, #ebf7f0 100%);
  color: var(--agy-primary);
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.16s ease;
  max-width: 340px;
}

.ws-project-pill:hover {
  border-color: var(--agy-primary);
  box-shadow: 0 2px 8px rgba(45, 106, 79, 0.14);
}

.ws-project-pill-icon {
  color: var(--agy-primary);
  font-size: 14px;
}

.ws-project-pill-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ws-project-crop-tag {
  margin: 0 !important;
  font-size: 11px !important;
  line-height: 18px !important;
  border-radius: 999px !important;
}

.ws-project-caret {
  font-size: 10px;
  opacity: 0.7;
}

/* Project Dropdown Overlay */
.ws-project-dropdown {
  width: 320px;
  background: #ffffff;
  border: 1px solid var(--agy-border);
  border-radius: 12px;
  box-shadow: var(--agy-shadow-lg);
  padding: 10px;
}

.ws-project-dropdown-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 600;
  color: var(--agy-text-muted);
  padding: 2px 6px 8px;
  border-bottom: 1px solid #f0f4f2;
}

.ws-project-dropdown-empty {
  padding: 16px 10px;
  font-size: 12.5px;
  color: var(--agy-text-muted);
  line-height: 1.5;
  text-align: center;
}

.ws-project-dropdown-list {
  max-height: 240px;
  overflow-y: auto;
  padding: 6px 0;
}

.ws-project-dropdown-item {
  padding: 8px 10px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  transition: background 0.14s ease;
}

.ws-project-dropdown-item:hover {
  background: #f3f8f5;
}

.ws-project-dropdown-item.active {
  background: var(--agy-primary-light);
}

.ws-prj-item-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.ws-prj-item-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--agy-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ws-prj-item-meta {
  font-size: 11.5px;
  color: var(--agy-text-muted);
}

.ws-prj-check {
  color: var(--agy-primary);
  font-size: 13px;
}

.ws-project-dropdown-foot {
  padding-top: 8px;
  border-top: 1px solid #f0f4f2;
}

/* Right Topbar Pills */
.ws-topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  -webkit-app-region: no-drag;
}

.ws-status-pill {
  height: 30px;
  padding: 0 11px;
  border-radius: 999px;
  border: 1px solid var(--agy-border);
  background: var(--agy-surface-subtle);
  color: var(--agy-text-secondary);
  font-size: 12px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  transition: all 0.16s ease;
  white-space: nowrap;
}

.ws-status-pill:hover {
  border-color: var(--agy-primary-border);
  background: #ffffff;
  color: var(--agy-primary);
}

.ws-status-pill.online {
  background: #effaf4;
  border-color: #c3e8d2;
  color: #1f5c41;
}

.ws-status-pill.warning {
  background: #fffbeb;
  border-color: #fde68a;
  color: #b45309;
}

.ws-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
}

.ws-dot.green {
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.18);
}

.ws-dot.amber {
  background: #f59e0b;
}

.ws-dot.slate {
  background: #94a3b8;
}

.ws-lang-btn {
  width: 30px;
  height: 30px;
  border-radius: 7px;
  border: 1px solid var(--agy-border);
  background: #ffffff;
  color: var(--agy-text-secondary);
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.15s ease;
}

.ws-lang-btn:hover {
  border-color: var(--agy-primary);
  color: var(--agy-primary);
}

.ws-topbar-divider {
  width: 1px;
  height: 18px;
  background: var(--agy-border);
  margin: 0 2px;
}

.ws-win-controls {
  display: flex;
  align-items: center;
  gap: 2px;
}

.ws-win-btn {
  width: 32px;
  height: 28px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--agy-text-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.14s ease;
}

.ws-win-btn:hover {
  background: #e8eeeb;
  color: var(--agy-text-primary);
}

.ws-win-btn.close:hover {
  background: #e11d48;
  color: #ffffff;
}

/* ===== Viewport ===== */
.ws-viewport {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 18px 22px;
}

.ws-viewport.full-bleed {
  padding: 12px 14px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

/* Task Drawer */
.ws-task-sec-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  font-weight: 600;
  color: var(--agy-text-primary);
  margin-bottom: 10px;
}

.ws-task-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ws-task-card {
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--agy-border);
  background: var(--agy-surface-subtle);
}

.ws-task-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
}

.ws-task-time {
  margin-left: auto;
  font-size: 11px;
  color: var(--agy-text-muted);
}

.ws-task-sub {
  font-size: 11.5px;
  color: var(--agy-text-muted);
  margin-top: 4px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
