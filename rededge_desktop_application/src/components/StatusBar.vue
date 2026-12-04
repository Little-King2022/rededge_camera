<template>
  <div class="status-bar">
    <!-- 左侧区域：软件信息和系统信息 -->
    <div class="status-left">
      <div class="status-item">
        <span class="status-label">{{ t('statusBar.version') }}:</span>
        <span class="status-value">v{{ appVersion }}</span>
      </div>

      <a-divider type="vertical" class="status-divider" />

      <div class="status-item">
        <span class="status-label">{{ t('statusBar.licenseStatus') }}:</span>
        <CheckCircleFilled v-if="licenseStatus === 'activated'" class="status-icon activated" />
        <CloseCircleFilled v-else class="status-icon" :class="statusClass" />
        <span class="status-value">{{ statusText }}</span>
      </div>

      <a-divider type="vertical" class="status-divider" />

      <div class="status-item">
        <ClockCircleOutlined class="status-icon" />
        <span class="status-value">{{ currentTime }}</span>
      </div>

      <a-divider type="vertical" class="status-divider" />

      <div class="status-item">
        <DatabaseOutlined class="status-icon" />
        <span class="status-label">RAM:</span>
        <span class="status-value">{{ memoryText }}</span>
      </div>

      <a-divider type="vertical" class="status-divider" />

      <div class="status-item">
        <DashboardOutlined class="status-icon" />
        <span class="status-label">CPU:</span>
        <span class="status-value">{{ cpuUsage }}%</span>
      </div>
    </div>

    <!-- 中间区域：留空或未来扩展 -->
    <div class="status-center">
    </div>

    <!-- 右侧区域：消息和帮助 -->
    <div class="status-right">
      <a-button type="text" class="status-btn" @click="showMessages = true">
        <a-badge :count="unreadCount" :offset="[-20, 3]" :number-style="{
          fontSize: '10px',
          minWidth: '12px',
          height: '13px',
          lineHeight: '12px',
          padding: '0 4px'
        }">
          <BellOutlined class="status-icon" />
        </a-badge>
        <span class="status-value">{{ t('statusBar.messages.title') }}</span>
      </a-button>


      <a-button type="text" class="status-btn" @click="showHelp = true">
        <QuestionCircleOutlined class="status-icon" />
        <span class="status-value">{{ t('statusBar.help.title') }}</span>
      </a-button>
    </div>

    <!-- 消息列表抽屉 -->
    <a-drawer v-model:open="showMessages" :title="t('statusBar.messages.title')" placement="right" :width="400"
      :body-style="{ padding: '12px' }">
      <a-list :data-source="messages" :locale="{ emptyText: t('statusBar.messages.empty') }">
        <template #renderItem="{ item }">
          <a-list-item :class="['message-item', { 'message-unread': !item.read }]" @click="markAsRead(item.id)">
            <a-list-item-meta>
              <template #avatar>
                <a-badge dot :color="item.read ? 'gray' : 'blue'">
                  <InfoCircleOutlined :style="{ fontSize: '20px' }" />
                </a-badge>
              </template>
              <template #title>
                <span :style="{ fontWeight: item.read ? 'normal' : 'bold' }">{{ item.title }}</span>
              </template>
              <template #description>
                <div>{{ item.content }}</div>
                <div class="message-time">{{ item.time }}</div>
              </template>
            </a-list-item-meta>
          </a-list-item>
        </template>
      </a-list>
      <template #footer>
        <a-button type="link" block @click="markAllAsRead">
          {{ t('statusBar.messages.markAllRead') }}
        </a-button>
      </template>
    </a-drawer>

    <!-- 帮助文档悬浮窗口 -->
    <HelpWindow v-model:visible="showHelp" :title="t('statusBar.help.title')" :default-position="helpWindowPosition">
      <div class="help-content">
        <h3>{{ currentPageHelp.title }}</h3>
        <a-divider />
        <div v-html="currentPageHelp.content"></div>
      </div>
    </HelpWindow>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import {
  CheckCircleFilled,
  CloseCircleFilled,
  ClockCircleOutlined,
  DatabaseOutlined,
  DashboardOutlined,
  BellOutlined,
  QuestionCircleOutlined,
  InfoCircleOutlined
} from '@ant-design/icons-vue'
import HelpWindow from './HelpWindow.vue'

const { t } = useI18n()
const router = useRouter()

// 应用版本
const appVersion = ref('1.0.1')

// 授权状态
const licenseStatus = ref('unknown')

// 当前时间
const currentTime = ref('')
let timeInterval = null
let licenseInterval = null

// 系统信息
const systemInfo = ref({
  memory: { total: 0, used: 0, free: 0, usagePercent: 0 },
  cpu: { usage: 0, cores: 0 }
})
let systemInfoInterval = null

// 消息相关
const showMessages = ref(false)
const messages = ref([
  {
    id: 1,
    title: t('statusBar.messages.welcome'),
    content: t('statusBar.messages.welcomeContent'),
    time: new Date().toLocaleString(),
    read: false
  },
  {
    id: 2,
    title: t('statusBar.messages.systemUpdate'),
    content: t('statusBar.messages.systemUpdateContent'),
    time: new Date(Date.now() - 86400000).toLocaleString(),
    read: true
  }
])

// 帮助相关
const showHelp = ref(false)

// 帮助窗口位置（计算属性，确保在窗口范围内）
const helpWindowPosition = computed(() => {
  if (typeof window !== 'undefined') {
    return { x: Math.max(50, window.innerWidth - 550), y: 100 }
  }
  return { x: 100, y: 100 }
})

// 计算属性
const unreadCount = computed(() => {
  return messages.value.filter(m => !m.read).length
})

const memoryText = computed(() => {
  const used = (systemInfo.value.memory.used / 1024 / 1024 / 1024).toFixed(1)
  const total = (systemInfo.value.memory.total / 1024 / 1024 / 1024).toFixed(1)
  return `${used} / ${total} GB`
})

const cpuUsage = computed(() => {
  return systemInfo.value.cpu.usage.toFixed(1)
})

const currentPageHelp = computed(() => {
  const route = router.currentRoute.value.path
  const helpMap = {
    '/workspace': {
      title: '项目工作台使用指南',
      content: '<p>在<strong>项目工作台</strong>中统一管理遥感监测项目：</p><ul><li>新建托管项目自动创建 <code>raw / calibrated / aligned / analysis</code> 标准目录结构；</li><li>支持直接挂载已有本地目录建立数据集索引，无需重复拷贝大体积影像；</li><li>沿着「地块建档 → 设备采集 → 定标配准 → 光谱与时序分析」闭环推进任务。</li></ul>'
    },
    '/fields': {
      title: '地块档案管理指南',
      content: '<p>管理试验田/农田空间矢量边界与农艺档案：</p><ul><li>支持高德卫星底图手绘多边形、导入 GeoJSON / Shapefile（支持 WGS84→GCJ02 坐标纠偏）；</li><li>地块自动关联多期遥感分析指标，一键跳转查看该地块的跨期长势时序曲线。</li></ul>'
    },
    '/acquisition': {
      title: '设备与影像采集指南',
      content: '<p>集成相机连接配置、传感器实时遥测（GPS/DLS/IMU）、实时预览拍照与 SD 卡文件同步：</p><ul><li>在「相机文件与同步」中可将航拍文件一键归档至当前项目的原始数据集目录。</li></ul>'
    },
    '/pipeline': {
      title: '数据中心与预处理流水线指南',
      content: '<p>集中管理原始影像集与定标/配准成果集：</p><ul><li>支持一键式「原始影像 → 辐射定标 → 波段配准」全自动流水线，也支持分步精细定标与配准矩阵管理；</li><li>处理完成后可一键将成果集送入「影像与时序分析」模块。</li></ul>'
    },
    '/connect': {
      title: t('statusBar.help.connect.title'),
      content: t('statusBar.help.connect.content')
    },
    '/preview': {
      title: t('statusBar.help.preview.title'),
      content: t('statusBar.help.preview.content')
    },
    '/capture': {
      title: t('statusBar.help.capture.title'),
      content: t('statusBar.help.capture.content')
    },
    '/files': {
      title: t('statusBar.help.files.title'),
      content: t('statusBar.help.files.content')
    },
    '/status': {
      title: t('statusBar.help.status.title'),
      content: t('statusBar.help.status.content')
    },
    '/calibration': {
      title: t('statusBar.help.calibration.title'),
      content: t('statusBar.help.calibration.content')
    },
    '/alignment': {
      title: t('statusBar.help.alignment.title'),
      content: t('statusBar.help.alignment.content')
    },
    '/analysis': {
      title: t('statusBar.help.analysis.title'),
      content: t('statusBar.help.analysis.content')
    },
    '/settings': {
      title: t('statusBar.help.settings.title'),
      content: t('statusBar.help.settings.content')
    }
  }
  return helpMap[route] || {
    title: t('statusBar.help.default.title'),
    content: t('statusBar.help.default.content')
  }
})

const updateTime = () => {
  const now = new Date()
  currentTime.value = now.toLocaleString(undefined, {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  })
}

const updateSystemInfo = async () => {
  try {
    const info = await window.electronAPI?.system?.getInfo?.()
    if (info) {
      systemInfo.value = info
    }
  } catch (error) {
    console.error('Failed to get system info:', error)
  }
}

const loadAppVersion = async () => {
  try {
    const version = await window.electronAPI?.system?.getVersion?.()
    if (version) {
      appVersion.value = version
    }
  } catch (error) {
    console.error('Failed to get app version:', error)
  }
}

const statusClass = computed(() => {
  if (licenseStatus.value === 'activated') return 'activated'
  if (licenseStatus.value === 'trial') return 'trial'
  if (licenseStatus.value === 'expired' || licenseStatus.value === 'revoked' || licenseStatus.value === 'invalid') {
    return 'revoked'
  }
  return 'not-activated'
})

const statusText = computed(() => {
  switch (licenseStatus.value) {
    case 'activated':
      return t('settings.status.activated')
    case 'trial':
      return t('settings.status.trial')
    case 'expired':
      return t('settings.status.expired')
    case 'revoked':
    case 'invalid':
      return t('settings.status.revoked')
    default:
      return t('settings.status.unknown')
  }
})

const loadLicenseStatus = async () => {
  try {
    const license = await window.electronAPI?.license?.getInfo?.()
    if (license) {
      licenseStatus.value = String(license.status || 'unknown').toLowerCase()
    }
  } catch (error) {
    console.error('Failed to get license status:', error)
  }
}

const markAsRead = (id) => {
  const message = messages.value.find(m => m.id === id)
  if (message) {
    message.read = true
  }
}

const markAllAsRead = () => {
  messages.value.forEach(m => m.read = true)
}

// 生命周期
onMounted(() => {
  updateTime()
  timeInterval = setInterval(updateTime, 1000)

  updateSystemInfo()
  systemInfoInterval = setInterval(updateSystemInfo, 2000)

  loadAppVersion()
  loadLicenseStatus()
  licenseInterval = setInterval(loadLicenseStatus, 60000)
})

onUnmounted(() => {
  if (timeInterval) clearInterval(timeInterval)
  if (systemInfoInterval) clearInterval(systemInfoInterval)
  if (licenseInterval) clearInterval(licenseInterval)
})
</script>

<style scoped>
.status-bar {
  height: var(--statusbar-height, 32px);
  flex-shrink: 0;
  background: #ffffff;
  border-top: 1px solid var(--agy-border, #e4ebe7);
  color: var(--agy-text-secondary, #4a5d53);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 18px;
  z-index: 120;
  font-size: 12px;
}

.status-left,
.status-center,
.status-right {
  display: flex;
  align-items: center;
  gap: 5px;
}

.status-item {
  display: flex;
  align-items: center;
  gap: 5px;
}

.status-label {
  color: var(--agy-text-muted, #7b8e84);
  font-size: 12px;
}

.status-value {
  color: var(--agy-text-secondary, #4a5d53);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.status-icon {
  font-size: 12.5px;
  color: var(--agy-text-muted, #7b8e84);
}

.status-icon.activated {
  color: #2d6a4f;
}

.status-icon.trial {
  color: #d97706;
}

.status-icon.revoked {
  color: #dc2626;
}

.status-icon.not-activated {
  color: #dc2626;
}

.status-divider {
  margin: 0 8px;
  height: 13px;
  border-color: var(--agy-border, #e4ebe7);
}

.memory-indicator {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.indicator-low {
  background: #52c41a;
  box-shadow: 0 0 6px #52c41a;
}

.indicator-medium {
  background: #faad14;
  box-shadow: 0 0 6px #faad14;
}

.indicator-high {
  background: #ff4d4f;
  box-shadow: 0 0 6px #ff4d4f;
}

.status-btn {
  height: 26px;
  padding: 0 8px;
  border-radius: 6px;
  color: var(--agy-text-secondary, #4a5d53);
  font-size: 12px;
  transition: all 0.16s ease;
}

.status-btn:hover {
  color: var(--agy-primary, #2d6a4f);
  background: var(--agy-primary-light, #e9f5ee);
}

.message-item {
  cursor: pointer;
  transition: background 0.2s;
}

.message-item:hover {
  background: rgba(0, 0, 0, 0.02);
}

.message-unread {
  background: rgba(24, 144, 255, 0.05);
}

.message-time {
  font-size: 12px;
  color: #999;
  margin-top: 4px;
}

.help-content {
  color: #333;
}

.help-content h3 {
  margin: 0 0 16px 0;
  font-size: 18px;
  font-weight: 600;
}

.help-content :deep(p) {
  margin-bottom: 12px;
  line-height: 1.6;
}

.help-content :deep(ul) {
  padding-left: 20px;
}

.help-content :deep(li) {
  margin-bottom: 8px;
  line-height: 1.6;
}
</style>
