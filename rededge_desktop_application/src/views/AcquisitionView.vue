<template>
  <div class="ws-page acquisition-view">
    <!-- Top Workspace Header & Segmented Sub-Navigation -->
    <div class="ws-page-header">
      <div class="ws-page-title-group">
        <div class="ws-page-icon">
          <CameraOutlined />
        </div>
        <div>
          <h1 class="ws-page-title">设备与影像采集中心</h1>
          <div class="ws-page-subtitle">
            一站式管理多光谱相机连接、实时取景拍摄与航拍数据归档入库
          </div>
        </div>
      </div>

      <div class="ws-subnav">
        <button
          type="button"
          class="ws-subnav-item"
          :class="{ active: activeTab === 'live' }"
          @click="switchTab('live')"
        >
          <VideoCameraOutlined />
          <span>实时预览与协同拍摄</span>
        </button>
        <button
          type="button"
          class="ws-subnav-item"
          :class="{ active: activeTab === 'files' }"
          @click="switchTab('files')"
        >
          <FolderOpenOutlined />
          <span>相机文件与同步入库</span>
          <span v-if="activeDownloadCount > 0" class="subnav-count-pill">
            {{ activeDownloadCount }}
          </span>
        </button>
        <button
          type="button"
          class="ws-subnav-item"
          :class="{ active: activeTab === 'connect' }"
          @click="switchTab('connect')"
        >
          <ApiOutlined />
          <span>相机连接配置</span>
        </button>
        <button
          type="button"
          class="ws-subnav-item"
          :class="{ active: activeTab === 'telemetry' }"
          @click="switchTab('telemetry')"
        >
          <DashboardOutlined />
          <span>传感器详细状态</span>
        </button>
      </div>
    </div>

    <!-- Compact Live Camera Profile & Telemetry Strip -->
    <div class="acq-telemetry-strip">
      <div class="acq-strip-left">
        <span class="strip-label">当前活动相机：</span>
        <a-select
          v-if="cameraStore.profiles.length > 0"
          :value="cameraStore.activeProfile?.id ?? undefined"
          placeholder="选择并激活相机配置"
          style="width: 260px"
          size="middle"
          :loading="switchingProfile"
          @change="handleQuickSwitchProfile"
        >
          <a-select-option
            v-for="p in cameraStore.profiles"
            :key="p.id"
            :value="p.id"
          >
            {{ p.name }} ({{ p.protocol }}://{{ p.host }}:{{ p.port }})
          </a-select-option>
        </a-select>
        <a-tag v-else color="warning" class="m-0">暂未配置多光谱相机</a-tag>

        <a-button
          v-if="cameraStore.hasActiveProfile"
          size="middle"
          :loading="testingConnection"
          @click="handleQuickTestConnection"
        >
          <template #icon><SyncOutlined :spin="testingConnection" /></template>
          测试连接
        </a-button>
        <a-button
          v-else
          type="primary"
          size="middle"
          @click="switchTab('connect')"
        >
          <template #icon><ApiOutlined /></template>
          新建相机连接
        </a-button>

        <a-tooltip v-if="cameraStore.hasActiveProfile" title="刷新相机实时遥测摘要">
          <a-button
            size="middle"
            type="text"
            :loading="telemetryLoading"
            @click="fetchQuickTelemetry"
          >
            <template #icon><ReloadOutlined /></template>
          </a-button>
        </a-tooltip>
      </div>

      <div class="acq-strip-right">
        <template v-if="cameraStore.hasActiveProfile">
          <div
            class="telemetry-pill"
            :class="{
              ok: connectionHealth === 'online',
              err: connectionHealth === 'error'
            }"
          >
            <span class="status-dot"></span>
            <span>{{ connectionHealthLabel }}</span>
          </div>

          <div
            class="telemetry-pill"
            :class="{
              ok: quickTelemetry && !quickTelemetry.sd_warn && quickTelemetry.sd_status === 'Ok',
              warn: quickTelemetry && (quickTelemetry.sd_warn || quickTelemetry.sd_status !== 'Ok')
            }"
          >
            <span>SD 存储：{{ formattedSdSpace }}</span>
          </div>

          <div
            class="telemetry-pill"
            :class="{
              ok: quickTelemetry && (quickTelemetry.gps_used_sats || 0) >= 4 && !quickTelemetry.gps_warn,
              warn: quickTelemetry && ((quickTelemetry.gps_used_sats || 0) < 4 || quickTelemetry.gps_warn)
            }"
          >
            <span>GPS：{{ formattedGpsFix }}</span>
          </div>

          <div
            v-if="quickTelemetry?.dls_status"
            class="telemetry-pill"
            :class="{ ok: quickTelemetry.dls_status === 'Ok' }"
          >
            <span>DLS：{{ quickTelemetry.dls_status }}</span>
          </div>
        </template>

        <div class="telemetry-pill project-pill">
          <EnvironmentOutlined />
          <span v-if="projectStore.activeProject">
            归属项目：{{ projectStore.activeProject.name }}
          </span>
          <span v-else>未绑定特定项目（全局模式）</span>
        </div>
      </div>
    </div>

    <!-- ================= TAB 1: LIVE PREVIEW & CO-CAPTURE ================= -->
    <div v-if="activeTab === 'live'" class="acq-tab-pane">
      <a-row :gutter="[16, 16]">
        <!-- Left 14 Cols: Live Preview Viewport + Optional Band Response -->
        <a-col :xs="24" :xl="14">
          <a-card class="live-preview-card">
            <template #title>
              <div class="card-title-inline">
                <VideoCameraOutlined class="title-accent-icon" />
                <span>实时多光谱取景视窗 (Live Stream)</span>
                <a-tag v-if="isPlaying" color="success" class="ml-2">
                  实时取景中 · {{ currentRate.toFixed(2) }} Hz
                </a-tag>
                <a-tag v-else color="default" class="ml-2">待机</a-tag>
              </div>
            </template>

            <template #extra>
              <a-space :size="8" wrap>
                <span class="ctrl-inline-label">刷新率 (Hz)</span>
                <a-input-number
                  v-model:value="refreshRate"
                  :min="0.1"
                  :max="5"
                  :step="0.1"
                  size="small"
                  :disabled="isPlaying"
                  style="width: 78px"
                />
                <a-button
                  size="small"
                  :type="showBandVisualization ? 'dashed' : 'default'"
                  @click="showBandVisualization = !showBandVisualization"
                >
                  {{ showBandVisualization ? '收起波段响应' : '5波段光谱参考' }}
                </a-button>
                <a-button
                  v-if="!isPlaying"
                  type="primary"
                  size="small"
                  :disabled="!cameraStore.hasActiveProfile"
                  @click="startPreview"
                >
                  <template #icon><PlayCircleOutlined /></template>
                  开启预览
                </a-button>
                <a-button
                  v-else
                  danger
                  size="small"
                  @click="stopPreview"
                >
                  <template #icon><PauseCircleOutlined /></template>
                  停止预览
                </a-button>
              </a-space>
            </template>

            <!-- Viewport -->
            <div class="live-viewport">
              <div v-if="!cameraStore.hasActiveProfile" class="viewport-empty">
                <a-empty description="尚未激活多光谱相机配置，请先连接或激活设备">
                  <a-button type="primary" @click="switchTab('connect')">
                    前往配置并激活相机 →
                  </a-button>
                </a-empty>
              </div>

              <div v-else-if="previewError" class="viewport-empty">
                <a-result
                  status="warning"
                  title="实时预览帧拉取异常"
                  :sub-title="previewError"
                >
                  <template #extra>
                    <a-space>
                      <a-button type="primary" @click="retryPreview">立即重试</a-button>
                      <a-button @click="switchTab('connect')">检查相机连接</a-button>
                    </a-space>
                  </template>
                </a-result>
              </div>

              <div v-else-if="!previewDataURL && !isPlaying" class="viewport-empty">
                <div class="viewport-standby">
                  <div class="standby-icon"><CameraOutlined /></div>
                  <div class="standby-title">相机已就绪，点击右上角「开启预览」获取实时画面</div>
                  <div class="standby-desc">
                    支持在实时取景的同时直接触发右侧 5 波段同步拍摄或启动航拍定时快门
                  </div>
                  <a-button type="primary" class="mt-3" @click="startPreview">
                    <template #icon><PlayCircleOutlined /></template>
                    立即开启实时取景
                  </a-button>
                </div>
              </div>

              <div v-else-if="previewLoading && !previewDataURL" class="viewport-empty">
                <a-spin size="large" tip="正在向相机请求首帧预览影像..." />
              </div>

              <div v-else class="viewport-frame-wrap">
                <img
                  v-if="previewDataURL"
                  :src="previewDataURL"
                  alt="多光谱相机实时预览"
                  class="viewport-img"
                />
                <div class="viewport-hud">
                  <span v-if="isPlaying" class="hud-live-badge">● LIVE</span>
                  <span v-if="frameTimestamp">帧时间: {{ formatShortTime(frameTimestamp) }}</span>
                  <span v-if="frameSize">大小: {{ formatBytes(frameSize) }}</span>
                </div>
                <a-spin v-if="previewLoading" size="small" class="viewport-corner-spin" />
              </div>
            </div>
          </a-card>

          <!-- Optional 5-Band Spectral Sensitivity Visualization -->
          <a-card
            v-if="showBandVisualization"
            title="RedEdge 5波段中心波长与光谱透过率响应参考"
            class="mt-3"
          >
            <BandVisualization />
          </a-card>
        </a-col>

        <!-- Right 10 Cols: Manual/Timer Capture + 5-Band Capture History -->
        <a-col :xs="24" :xl="10">
          <!-- Co-Capture Controls -->
          <a-card class="mb-3">
            <template #title>
              <div class="card-title-inline">
                <CameraOutlined class="title-accent-icon" />
                <span>协同拍摄控制 (单次快门 / 定时连拍)</span>
              </div>
            </template>
            <template #extra>
              <a-button type="link" size="small" @click="switchTab('files')">
                浏览 SD 卡并入库 →
              </a-button>
            </template>

            <!-- Manual Capture Block -->
            <div class="capture-action-box">
              <div class="capture-box-header">
                <div>
                  <div class="capture-box-title">单次 5 波段同步快门</div>
                  <div class="capture-box-sub">
                    立即触发 Blue / Green / Red / NIR / RedEdge 五通道同步曝光并回传快视图
                  </div>
                </div>
              </div>

              <a-button
                type="primary"
                size="large"
                block
                :loading="manualCaptureLoading"
                :disabled="!cameraStore.hasActiveProfile"
                @click="handleManualCapture"
              >
                <template #icon><CameraOutlined /></template>
                立即触发 5 波段同步拍摄 (Capture Now)
              </a-button>

              <div v-if="lastCaptureId" class="mt-2">
                <a-alert
                  :type="capturePollError ? 'warning' : 'success'"
                  show-icon
                  :message="`已触发拍摄指令 #${lastCaptureId}`"
                  :description="
                    capturePollError
                      ? capturePollError
                      : capturePolling
                        ? '正在等待相机完成 5 波段 TIFF 写入并生成快视缩略图...'
                        : '本次 5 波段拍摄与缩略图缓存已完成'
                  "
                />
              </div>
            </div>

            <a-divider style="margin: 14px 0" />

            <!-- Camera-Side Timer Block -->
            <div class="timer-action-box">
              <div class="timer-header-row">
                <div>
                  <div class="capture-box-title">
                    <ClockCircleOutlined /> 相机端硬件定时连拍 (Timer Capture)
                  </div>
                  <div class="capture-box-sub">
                    适用于无人机低空航拍或地面冠层连续观测，由相机内部时钟精准触发
                  </div>
                </div>
                <a-tag v-if="timerRunning" color="processing">连拍运行中</a-tag>
              </div>

              <a-alert
                v-if="cameraStore.hasActiveProfile && capabilitiesProbed && !capabilities.timer"
                type="info"
                show-icon
                class="mb-2 mt-2"
                message="当前未探测到硬件定时连拍接口，请确认相机连接在线后点击「重新探测」"
              >
                <template #action>
                  <a-button size="small" @click="loadCapabilities">重新探测</a-button>
                </template>
              </a-alert>

              <div class="timer-controls-row mt-2">
                <a-input-number
                  v-model:value="timerInterval"
                  :min="1"
                  :max="3600"
                  :disabled="timerRunning || !cameraStore.hasActiveProfile"
                  style="width: 110px"
                />
                <a-select
                  v-model:value="timerUnit"
                  :disabled="timerRunning || !cameraStore.hasActiveProfile"
                  style="width: 110px"
                >
                  <a-select-option value="seconds">秒 (s)</a-select-option>
                  <a-select-option value="minutes">分钟 (min)</a-select-option>
                </a-select>

                <a-button
                  v-if="!timerRunning"
                  type="primary"
                  ghost
                  :loading="timerActionLoading"
                  :disabled="!cameraStore.hasActiveProfile || (capabilitiesProbed && !capabilities.timer)"
                  @click="handleStartTimer"
                >
                  启动定时拍摄
                </a-button>
                <a-button
                  v-else
                  danger
                  :loading="timerActionLoading"
                  @click="handleStopTimer"
                >
                  停止定时拍摄
                </a-button>
              </div>
            </div>
          </a-card>

          <!-- Recent 5-Band Captures History -->
          <a-card class="recent-captures-card">
            <template #title>
              <div class="card-title-inline">
                <span>最近拍摄序列与 5 波段快视</span>
                <a-badge
                  :count="captureHistory.length"
                  :number-style="{ backgroundColor: '#2d6a4f' }"
                  class="ml-2"
                />
              </div>
            </template>

            <template #extra>
              <a-space :size="6">
                <a-button
                  size="small"
                  :disabled="captureHistory.length === 0"
                  @click="toggleSelectAllCaptures"
                >
                  {{ allCapturesSelected ? '取消全选' : '全选' }}
                </a-button>
                <a-button
                  size="small"
                  :loading="exportLoading"
                  :disabled="selectedCaptureIds.length === 0"
                  @click="handleBatchExportCaptures"
                >
                  <template #icon><ExportOutlined /></template>
                  导出选中 ({{ selectedCaptureIds.length }})
                </a-button>
                <a-button
                  size="small"
                  danger
                  :disabled="selectedCaptureIds.length === 0"
                  @click="handleBatchDeleteCaptures"
                >
                  删除
                </a-button>
              </a-space>
            </template>

            <div class="recent-history-scroll">
              <a-empty
                v-if="captureHistory.length === 0"
                description="暂无本地触发的拍摄记录，点击上方「立即触发 5 波段同步拍摄」体验"
              />

              <div v-else class="capture-history-list">
                <div
                  v-for="item in captureHistory"
                  :key="item.capture_id"
                  class="capture-history-item"
                >
                  <div class="ch-item-top">
                    <a-checkbox
                      :checked="selectedCaptureIds.includes(item.capture_id)"
                      @change="(e) => toggleSelectCapture(item.capture_id, e.target.checked)"
                    >
                      <span class="ch-id">拍摄 #{{ item.capture_id }}</span>
                    </a-checkbox>
                    <div class="ch-meta-tags">
                      <a-tag size="small" color="blue">{{ formatCaptureTypeLabel(item.type) }}</a-tag>
                      <a-tag size="small" :color="getCaptureStatusColor(item.status)">
                        {{ formatCaptureStatusLabel(item.status) }}
                      </a-tag>
                      <span class="ch-time">{{ formatFullTime(item.timestamp) }}</span>
                    </div>
                  </div>

                  <a-progress
                    v-if="item.previewLoading"
                    :percent="item.previewProgress || 0"
                    size="small"
                    status="active"
                  />

                  <a-image-preview-group v-if="item.previewUrls?.length">
                    <div class="ch-band-grid">
                      <div
                        v-for="(url, idx) in item.previewUrls"
                        :key="`${item.capture_id}_${idx}`"
                        class="ch-band-cell"
                      >
                        <a-image :src="url" :alt="bandNames[idx] || `Band ${idx + 1}`" />
                        <span class="ch-band-name">{{ idx + 1 }}·{{ bandNames[idx] || 'Band' }}</span>
                      </div>
                    </div>
                  </a-image-preview-group>
                </div>
              </div>
            </div>
          </a-card>
        </a-col>
      </a-row>
    </div>

    <!-- ================= TAB 2: CAMERA FILES & PROJECT SYNC ================= -->
    <div v-else-if="activeTab === 'files'" class="acq-tab-pane">
      <!-- Sync Destination Upgrade Card -->
      <div class="sync-dest-panel">
        <div class="sync-dest-header">
          <div class="sync-dest-title-wrap">
            <span class="sync-badge">项目级同步</span>
            <span class="sync-title">同步目标设置 (Sync Destination)</span>
            <span class="sync-subtitle">
              下载相机 SD 卡影像时可直接创建并注册为当前项目的托管原始数据集 (raw)
            </span>
          </div>

          <a-radio-group v-model:value="syncMode" button-style="solid" size="small">
            <a-radio-button value="project" :disabled="!projectStore.activeProject">
              归档至当前项目原始数据集
            </a-radio-button>
            <a-radio-button value="default">
              下载至系统默认下载目录
            </a-radio-button>
          </a-radio-group>
        </div>

        <!-- No Active Project Notice -->
        <a-alert
          v-if="!projectStore.activeProject"
          type="info"
          show-icon
          class="mt-2"
          message="当前尚未激活监测项目，文件将下载至系统默认下载目录。若需按项目归档并一键衔接定标配准，请先在项目总览创建或激活项目。"
        >
          <template #action>
            <a-button size="small" type="primary" ghost @click="router.push('/workspace')">
              前往创建 / 激活项目
            </a-button>
          </template>
        </a-alert>

        <!-- Mode A: Managed Project Raw Dataset Form -->
        <div v-else-if="syncMode === 'project'" class="sync-project-body">
          <a-row :gutter="[12, 12]" align="bottom">
            <a-col :xs="24" :md="7">
              <div class="field-mini-label">批次 / 原始数据集名称</div>
              <a-input
                v-model:value="syncForm.batchName"
                placeholder="例如：2026-05-12_冬小麦拔节期航拍"
              />
            </a-col>
            <a-col :xs="12" :md="5">
              <div class="field-mini-label">采集日期</div>
              <a-input v-model:value="syncForm.acquisitionDate" type="date" />
            </a-col>
            <a-col :xs="12" :md="5">
              <div class="field-mini-label">作物生育期</div>
              <a-select
                v-model:value="syncForm.growthStage"
                placeholder="选择生育期（可选）"
                allow-clear
                style="width: 100%"
              >
                <a-select-option
                  v-for="st in GROWTH_STAGE_OPTIONS"
                  :key="st.value"
                  :value="st.value"
                >
                  {{ st.label }}
                </a-select-option>
              </a-select>
            </a-col>
            <a-col :xs="24" :md="7">
              <div class="field-mini-label">关联试验田地块（可选）</div>
              <a-select
                v-model:value="syncForm.fieldId"
                placeholder="不指定则后续按 EXIF GPS 自动空间匹配"
                allow-clear
                style="width: 100%"
              >
                <a-select-option
                  v-for="f in scopedFields"
                  :key="f.id"
                  :value="f.id"
                >
                  {{ f.fieldNumber ? `${f.fieldNumber} · ` : '' }}{{ f.name }}
                </a-select-option>
              </a-select>
            </a-col>
          </a-row>

          <div class="sync-path-preview">
            <span>目标托管路径预览：</span>
            <code>{{ previewManagedRawPath }}</code>
          </div>

          <!-- Active Synced Dataset Handoff Banner -->
          <div v-if="activeSyncedDataset" class="synced-handoff-bar">
            <div class="synced-handoff-info">
              <CheckCircleOutlined class="synced-ok-icon" />
              <div>
                <div class="synced-title">
                  已注册原始数据集：<strong>{{ activeSyncedDataset.name }}</strong>
                  <a-tag color="blue" class="ml-2">
                    {{ activeSyncedDataset.captureCount || 0 }} 组 5波段影像
                  </a-tag>
                  <a-tag v-if="activeDownloadCount > 0" color="processing">
                    正在同步下载 ({{ activeDownloadCount }} 项进行中)
                  </a-tag>
                </div>
                <div class="synced-dir">{{ activeSyncedDataset.directoryPath }}</div>
              </div>
            </div>

            <a-space>
              <a-button size="small" @click="openPathInExplorer(activeSyncedDataset.directoryPath)">
                打开归档文件夹
              </a-button>
              <a-button
                size="small"
                :loading="rescanningSynced"
                @click="handleRescanSyncedDataset"
              >
                刷新扫描统计
              </a-button>
              <a-button
                type="primary"
                size="small"
                :loading="rescanningSynced"
                @click="handoffSyncedToPipeline"
              >
                刷新并转去定标预处理 <ArrowRightOutlined />
              </a-button>
            </a-space>
          </div>
        </div>
      </div>

      <!-- Camera SD Browser & Download Queue -->
      <a-row :gutter="[16, 16]">
        <!-- Left 14 Cols: Camera SD Card File Browser -->
        <a-col :xs="24" :xl="14">
          <a-card class="files-browser-card">
            <template #title>
              <div class="card-title-inline">
                <FolderOpenOutlined class="title-accent-icon" />
                <span>相机 SD 卡文件系统</span>
              </div>
            </template>

            <template #extra>
              <a-space wrap>
                <a-button
                  size="small"
                  :loading="filesLoading"
                  :disabled="!cameraStore.hasActiveProfile"
                  @click="loadFiles"
                >
                  <template #icon><ReloadOutlined /></template>
                  刷新
                </a-button>

                <a-button
                  type="primary"
                  size="small"
                  :loading="syncSubmitting"
                  :disabled="selectedFiles.length === 0"
                  @click="handleDownloadSelected"
                >
                  <template #icon><CloudDownloadOutlined /></template>
                  <span v-if="syncMode === 'project' && projectStore.activeProject">
                    下载并注册为项目原始数据集 ({{ selectedFiles.length }})
                  </span>
                  <span v-else>
                    下载选中项 ({{ selectedFiles.length }})
                  </span>
                </a-button>

                <a-popconfirm
                  title="确认从相机 SD 卡永久删除选中的文件或目录？"
                  ok-text="确认删除"
                  cancel-text="取消"
                  @confirm="handleDeleteSelected"
                >
                  <a-button
                    size="small"
                    danger
                    :disabled="selectedFiles.length === 0"
                  >
                    删除选中 ({{ selectedFiles.length }})
                  </a-button>
                </a-popconfirm>

                <a-button
                  size="small"
                  danger
                  ghost
                  :disabled="!cameraStore.hasActiveProfile"
                  @click="openFormatSdModal"
                >
                  格式化 SD 卡
                </a-button>
              </a-space>
            </template>

            <a-alert
              v-if="!cameraStore.hasActiveProfile"
              type="warning"
              show-icon
              class="mb-3"
              message="尚未激活多光谱相机，无法读取相机内部存储卡"
            >
              <template #action>
                <a-button size="small" type="primary" @click="switchTab('connect')">
                  去激活相机
                </a-button>
              </template>
            </a-alert>

            <a-alert
              v-if="deleteTask"
              type="info"
              show-icon
              class="mb-3"
              :message="`正在删除相机文件 (${deleteTask.completed || 0} / ${deleteTask.total || 0})`"
            >
              <template #description>
                <a-progress
                  :percent="getDeleteProgress(deleteTask)"
                  size="small"
                  :status="
                    deleteTask.status === 'failed'
                      ? 'exception'
                      : deleteTask.status === 'completed'
                        ? 'success'
                        : 'active'
                  "
                />
                <div v-if="deleteTask.error_message" class="err-inline-text">
                  错误：{{ deleteTask.error_message }}
                </div>
              </template>
            </a-alert>

            <!-- Breadcrumb Path Bar -->
            <div class="sd-breadcrumb-bar mb-3">
              <a-breadcrumb>
                <a-breadcrumb-item>
                  <a @click="navigateTo('/')">SD 根目录 (/)</a>
                </a-breadcrumb-item>
                <a-breadcrumb-item v-for="(seg, idx) in pathSegments" :key="idx">
                  <a @click="navigateTo(buildPath(idx))">{{ seg }}</a>
                </a-breadcrumb-item>
              </a-breadcrumb>
              <span class="sd-item-count">共 {{ files.length }} 项</span>
            </div>

            <a-table
              :dataSource="files"
              :columns="fileColumns"
              :loading="filesLoading"
              :pagination="false"
              :scroll="{ y: 420 }"
              :row-selection="{
                selectedRowKeys: selectedFiles,
                onChange: onSelectFilesChange
              }"
              rowKey="path"
              size="middle"
            >
              <template #bodyCell="{ column, record }">
                <template v-if="column.key === 'name'">
                  <a
                    v-if="record.type === 'directory'"
                    class="dir-link"
                    @click="navigateTo(record.path)"
                  >
                    📁 {{ record.name }}
                  </a>
                  <span v-else-if="isImageFile(record.name)" class="file-label">
                    🖼️ {{ record.name }}
                  </span>
                  <span v-else class="file-label">📄 {{ record.name }}</span>
                </template>

                <template v-else-if="column.key === 'size'">
                  {{ record.type === 'file' ? formatBytes(record.size) : '目录' }}
                </template>

                <template v-else-if="column.key === 'actions'">
                  <a-space :size="6">
                    <a-button
                      size="small"
                      type="link"
                      @click="handleDownloadSingleItem(record)"
                    >
                      {{ syncMode === 'project' && projectStore.activeProject ? '同步入库' : '下载' }}
                    </a-button>
                    <a-popconfirm
                      :title="record.type === 'directory' ? '确认删除该目录及其全部文件？' : '确认删除该文件？'"
                      ok-text="删除"
                      cancel-text="取消"
                      @confirm="handleDeleteItems([record])"
                    >
                      <a-button size="small" type="link" danger>删除</a-button>
                    </a-popconfirm>
                  </a-space>
                </template>
              </template>
            </a-table>
          </a-card>
        </a-col>

        <!-- Right 10 Cols: Download Queue -->
        <a-col :xs="24" :xl="10">
          <a-card class="download-queue-card">
            <template #title>
              <div class="card-title-inline">
                <CloudDownloadOutlined class="title-accent-icon" />
                <span>数据同步与传输队列</span>
                <a-badge
                  :count="downloadStore.downloads.length"
                  :number-style="{ backgroundColor: '#2d6a4f' }"
                  class="ml-2"
                />
              </div>
            </template>

            <template #extra>
              <a-space :size="6">
                <a-button
                  size="small"
                  :loading="downloadStore.isLoading"
                  @click="downloadStore.loadDownloads()"
                >
                  刷新
                </a-button>
                <a-button size="small" @click="handleOpenTargetDirectory">
                  打开目标目录
                </a-button>
                <a-button size="small" @click="handleClearCompletedDownloads">
                  清理已完成
                </a-button>
              </a-space>
            </template>

            <div class="download-list-scroll">
              <a-empty
                v-if="downloadStore.downloads.length === 0"
                description="传输队列为空，在左侧勾选航拍文件夹或 TIF 影像即可批量入库"
              />

              <a-list
                v-else
                :dataSource="downloadStore.downloads"
                item-layout="vertical"
                size="small"
              >
                <template #renderItem="{ item }">
                  <a-list-item class="dl-item">
                    <div class="dl-item-top">
                      <span class="dl-name" :title="item.remote_path">
                        {{ item.type === 'folder' ? '📁' : '🖼️' }}
                        {{ getFileName(item.remote_path) }}
                      </span>
                      <a-tag :color="getDownloadStatusColor(item.status)" class="m-0">
                        {{ getDownloadStatusLabel(item.status) }}
                      </a-tag>
                    </div>

                    <a-progress
                      :percent="getDownloadProgress(item)"
                      :status="getDownloadProgressStatus(item.status)"
                      size="small"
                    />

                    <div class="dl-item-meta">
                      <span>
                        {{ formatBytes(item.downloaded_bytes) }} / {{ formatBytes(item.total_bytes) }}
                        <template v-if="item.total_files > 1">
                          ({{ item.completed_files || 0 }}/{{ item.total_files }} 文件)
                        </template>
                      </span>

                      <a-space :size="4">
                        <a-button
                          v-if="item.status === 'downloading'"
                          size="small"
                          type="link"
                          @click="downloadStore.pauseDownload(item.id)"
                        >
                          暂停
                        </a-button>
                        <a-button
                          v-if="item.status === 'paused'"
                          size="small"
                          type="link"
                          @click="downloadStore.resumeDownload(item.id)"
                        >
                          继续
                        </a-button>
                        <a-button
                          v-if="item.status === 'failed'"
                          size="small"
                          type="link"
                          @click="downloadStore.retryDownload(item.id)"
                        >
                          重试
                        </a-button>
                        <a-button
                          size="small"
                          type="link"
                          danger
                          @click="downloadStore.deleteDownload(item.id)"
                        >
                          移除
                        </a-button>
                      </a-space>
                    </div>

                    <div v-if="item.local_path" class="dl-local-path" :title="item.local_path">
                      保存至：{{ item.local_path }}
                    </div>
                    <div v-if="item.error_message" class="err-inline-text">
                      失败原因：{{ item.error_message }}
                    </div>
                  </a-list-item>
                </template>
              </a-list>
            </div>
          </a-card>
        </a-col>
      </a-row>
    </div>

    <!-- ================= TAB 3: CAMERA CONNECTION CONFIG ================= -->
    <div v-else-if="activeTab === 'connect'" class="acq-tab-pane">
      <div v-if="cameraStore.hasActiveProfile" class="subview-cta-banner mb-3">
        <div class="cta-banner-left">
          <CheckCircleOutlined class="cta-ok-icon" />
          <div>
            <div class="cta-banner-title">
              当前已激活相机：{{ cameraStore.activeProfile.name }}
              <span class="cta-banner-url">
                ({{ cameraStore.activeProfile.protocol }}://{{ cameraStore.activeProfile.host }}:{{ cameraStore.activeProfile.port }})
              </span>
            </div>
            <div class="cta-banner-desc">
              相机配置就绪后，可直接进入实时取景协同拍摄，或读取相机 SD 卡影像归档至当前项目。
            </div>
          </div>
        </div>
        <a-space>
          <a-button @click="switchTab('files')">浏览 SD 卡文件</a-button>
          <a-button type="primary" @click="switchTab('live')">
            已激活相机，前往实时预览与拍摄 <ArrowRightOutlined />
          </a-button>
        </a-space>
      </div>

      <div class="embedded-view-wrapper">
        <ConnectView />
      </div>
    </div>

    <!-- ================= TAB 4: DETAILED TELEMETRY & IMU ================= -->
    <div v-else-if="activeTab === 'telemetry'" class="acq-tab-pane">
      <div class="subview-cta-banner mb-3">
        <div class="cta-banner-left">
          <DashboardOutlined class="cta-info-icon" />
          <div>
            <div class="cta-banner-title">多光谱传感器、GPS 卫星定位与 DLS 姿态三维监控</div>
            <div class="cta-banner-desc">
              点击下方 IMU 姿态卡片或相机波段卡片可打开三维姿态模型与五通道透过率曲线弹窗。
            </div>
          </div>
        </div>
        <a-button type="primary" ghost @click="switchTab('live')">
          返回实时预览与拍摄 <ArrowRightOutlined />
        </a-button>
      </div>

      <div class="embedded-view-wrapper">
        <StatusView />
      </div>
    </div>

    <!-- Format SD Card Confirmation Modal -->
    <a-modal
      v-model:open="formatModalVisible"
      title="格式化相机 SD 存储卡确认"
      ok-text="确认格式化"
      cancel-text="取消"
      ok-type="danger"
      @ok="confirmFormatSD"
    >
      <a-alert
        type="error"
        show-icon
        class="mb-3"
        message="高危操作：格式化将清空相机 SD 卡上的所有航拍影像数据且不可恢复！"
        description="请确认重要航拍原始影像已同步入库至本地项目后再执行格式化。"
      />
      <a-form layout="vertical">
        <a-form-item label="请输入大写的 ERASE 以确认执行格式化：">
          <a-input
            v-model:value="formatConfirmText"
            placeholder="请输入 ERASE"
            @keyup.enter="confirmFormatSD"
          />
        </a-form-item>
      </a-form>
    </a-modal>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onUnmounted, toRaw } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import * as UTIF from 'utif'
import {
  CameraOutlined,
  VideoCameraOutlined,
  FolderOpenOutlined,
  ApiOutlined,
  DashboardOutlined,
  ReloadOutlined,
  SyncOutlined,
  EnvironmentOutlined,
  PlayCircleOutlined,
  PauseCircleOutlined,
  ClockCircleOutlined,
  ExportOutlined,
  CheckCircleOutlined,
  CloudDownloadOutlined,
  ArrowRightOutlined
} from '@ant-design/icons-vue'

import { useCameraStore } from '../stores/camera'
import { useDownloadStore } from '../stores/download'
import { useProjectStore, GROWTH_STAGE_OPTIONS } from '../stores/project'
import { useAnalysisStore } from '../stores/analysis'

import ConnectView from './ConnectView.vue'
import StatusView from './StatusView.vue'
import BandVisualization from '../components/BandVisualization.vue'

const VALID_TABS = ['live', 'files', 'connect', 'telemetry']
const bandNames = ['Blue', 'Green', 'Red', 'NIR', 'RedEdge']

const route = useRoute()
const router = useRouter()
const cameraStore = useCameraStore()
const downloadStore = useDownloadStore()
const projectStore = useProjectStore()
const analysisStore = useAnalysisStore()

const todayStr = new Date().toISOString().slice(0, 10)

// Tab & Header Telemetry State
const activeTab = ref('live')
const switchingProfile = ref(false)
const testingConnection = ref(false)
const telemetryLoading = ref(false)
const quickTelemetry = ref(null)
const connectionHealth = ref('unknown') // 'online' | 'error' | 'unknown'

// Tab 1: Live Preview State
const isPlaying = ref(false)
const previewLoading = ref(false)
const previewError = ref(null)
const previewDataURL = ref(null)
const refreshRate = ref(0.5)
const currentRate = ref(0)
const frameTimestamp = ref(null)
const frameSize = ref(0)
const showBandVisualization = ref(false)

let previewIntervalId = null
let lastFrameTime = null

// Tab 1: Co-Capture & History State
const manualCaptureLoading = ref(false)
const lastCaptureId = ref(null)
const capturePolling = ref(false)
const capturePollError = ref(null)

const timerInterval = ref(5)
const timerUnit = ref('seconds')
const timerRunning = ref(false)
const timerActionLoading = ref(false)
const exportLoading = ref(false)

const capabilitiesProbed = ref(false)
const capabilities = ref({
  timer: false,
  config: false,
  capture: false
})

const captureHistory = ref([])
const selectedCaptureIds = ref([])

let capturePollTimer = null
const CAPTURE_POLL_INTERVAL_MS = 1500
const CAPTURE_POLL_MAX_ATTEMPTS = 80

// Tab 2: Camera Files & Project Sync State
const syncMode = ref('project')
const syncForm = reactive({
  batchName: `${todayStr}_航拍采集`,
  acquisitionDate: todayStr,
  growthStage: undefined,
  fieldId: undefined
})
const activeSyncedDataset = ref(null)
const syncSubmitting = ref(false)
const rescanningSynced = ref(false)

const currentPath = ref('/')
const files = ref([])
const filesLoading = ref(false)
const selectedFiles = ref([])
const formatModalVisible = ref(false)
const formatConfirmText = ref('')
const deleteTask = ref(null)
const deleteTaskId = ref(null)
const deleteTaskTimer = ref(null)

// Computed Properties
const scopedFields = computed(() => {
  const pid = projectStore.activeProjectId
  if (!pid) return analysisStore.fields
  return analysisStore.fields.filter(f => !f.projectId || f.projectId === pid)
})

const activeDownloadCount = computed(() =>
  downloadStore.downloads.filter(d => d.status === 'downloading' || d.status === 'pending').length
)

const connectionHealthLabel = computed(() => {
  if (connectionHealth.value === 'online') return '相机在线'
  if (connectionHealth.value === 'error') return '通信受阻'
  return '待验证连接'
})

const formattedSdSpace = computed(() => {
  if (!quickTelemetry.value) return '--'
  const { sd_gb_free, sd_gb_total } = quickTelemetry.value
  if (typeof sd_gb_free === 'number' && typeof sd_gb_total === 'number' && sd_gb_total > 0) {
    return `${sd_gb_free.toFixed(1)} / ${sd_gb_total.toFixed(1)} GB`
  }
  return quickTelemetry.value.sd_status || '未检测到卡'
})

const formattedGpsFix = computed(() => {
  if (!quickTelemetry.value) return '--'
  const used = quickTelemetry.value.gps_used_sats ?? 0
  const vis = quickTelemetry.value.gps_vis_sats ?? 0
  const type = quickTelemetry.value.gps_type ? ` (${quickTelemetry.value.gps_type})` : ''
  return `${used}/${vis} 星${type}`
})

const cameraBaseUrl = computed(() => {
  const profile = cameraStore.activeProfile
  if (!profile) return ''
  const { protocol, host, port, path_prefix } = profile
  const prefix = path_prefix && path_prefix.startsWith('/') ? path_prefix : `/${path_prefix || ''}`
  return `${protocol}://${host}:${port}${prefix}`.replace(/\/$/, '')
})

const allCapturesSelected = computed(() =>
  captureHistory.value.length > 0 && selectedCaptureIds.value.length === captureHistory.value.length
)

const previewManagedRawPath = computed(() => {
  const rawBase =
    projectStore.projectDirs?.rawDir ||
    (projectStore.activeProject?.workspaceDir
      ? `${projectStore.activeProject.workspaceDir}\\raw`
      : 'raw')
  const folder = String(syncForm.batchName || `${todayStr}_航拍采集`)
    .trim()
    .replace(/[<>:"/\\|?*]/g, '_')
    .replace(/\s+/g, '_')
  return `${rawBase}\\${folder || 'raw_batch'}`
})

const pathSegments = computed(() => currentPath.value.split('/').filter(Boolean))

const fileColumns = [
  { title: '文件名 / 目录', key: 'name', dataIndex: 'name' },
  { title: '大小', key: 'size', dataIndex: 'size', width: 120 },
  { title: '操作', key: 'actions', width: 150, align: 'right' }
]

// Lifecycle & Watchers
onMounted(async () => {
  await Promise.all([
    cameraStore.loadProfiles(),
    cameraStore.loadActiveProfile(),
    projectStore.loadProjects(),
    projectStore.loadDatasets(),
    analysisStore.loadFields(),
    downloadStore.loadDownloads(),
    loadCaptureHistory(),
    loadPreviewRefreshSetting()
  ])

  syncMode.value = projectStore.activeProject ? 'project' : 'default'

  // Determine initial tab from workflow intent or route query or active camera profile
  const intent = projectStore.consumeWorkflowIntent('acquisition')
  const queryTab = typeof route.query.tab === 'string' ? route.query.tab : ''
  if (intent?.tab && VALID_TABS.includes(intent.tab)) {
    activeTab.value = intent.tab
  } else if (VALID_TABS.includes(queryTab)) {
    activeTab.value = queryTab
  } else {
    activeTab.value = cameraStore.hasActiveProfile ? 'live' : 'connect'
  }
  syncRouteTabQuery(activeTab.value)

  if (cameraStore.hasActiveProfile) {
    fetchQuickTelemetry()
    loadCapabilities()
    if (activeTab.value === 'files') {
      loadFiles()
    }
  }

  downloadStore.startAutoRefresh()
  resumeDeleteTask()
})

onUnmounted(() => {
  stopPreview()
  stopCapturePolling()
  downloadStore.stopAutoRefresh()
  stopDeleteTaskPolling()
})

watch(
  () => route.query.tab,
  (newTab) => {
    if (typeof newTab === 'string' && VALID_TABS.includes(newTab) && newTab !== activeTab.value) {
      handleTabSideEffects(activeTab.value, newTab)
      activeTab.value = newTab
    }
  }
)

watch(
  () => projectStore.activeProject,
  (prj) => {
    syncMode.value = prj ? 'project' : 'default'
    if (activeSyncedDataset.value && activeSyncedDataset.value.projectId !== prj?.id) {
      activeSyncedDataset.value = null
    }
  }
)

// Automatically rescan synced dataset when active downloads finish
watch(activeDownloadCount, async (nowCount, prevCount) => {
  if (prevCount > 0 && nowCount === 0 && activeSyncedDataset.value?.id) {
    const res = await projectStore.rescanDataset(activeSyncedDataset.value.id)
    if (res?.success && res.dataset) {
      activeSyncedDataset.value = res.dataset
      message.success(`数据集「${res.dataset.name}」文件同步完成，已更新影像统计`)
    }
  }
})

function syncRouteTabQuery(tab) {
  if (route.query.tab === tab) return
  router.replace({ path: route.path, query: { ...route.query, tab } }).catch(() => {})
}

function handleTabSideEffects(oldTab, newTab) {
  if (oldTab === 'live' && newTab !== 'live' && isPlaying.value) {
    stopPreview()
  }
  if (newTab === 'files') {
    downloadStore.loadDownloads()
    downloadStore.startAutoRefresh()
    if (cameraStore.hasActiveProfile && files.value.length === 0) {
      loadFiles()
    }
  }
  if (newTab === 'live' && cameraStore.hasActiveProfile && !capabilitiesProbed.value) {
    loadCapabilities()
  }
}

function switchTab(tab) {
  if (!VALID_TABS.includes(tab) || tab === activeTab.value) return
  handleTabSideEffects(activeTab.value, tab)
  activeTab.value = tab
  syncRouteTabQuery(tab)
}

// Header Profile & Telemetry Actions
async function handleQuickSwitchProfile(profileId) {
  if (!profileId || profileId === cameraStore.activeProfile?.id) return
  if (isPlaying.value) {
    stopPreview()
  }
  switchingProfile.value = true
  try {
    await cameraStore.setActiveProfile(profileId)
    previewDataURL.value = null
    quickTelemetry.value = null
    connectionHealth.value = 'unknown'
    capabilitiesProbed.value = false
    message.success(`已切换活动相机为「${cameraStore.activeProfile?.name || ''}」`)
    await Promise.all([fetchQuickTelemetry(), loadCapabilities()])
    if (activeTab.value === 'files') {
      currentPath.value = '/'
      await loadFiles()
    }
  } catch (err) {
    message.error(`切换相机失败：${err.message}`)
  } finally {
    switchingProfile.value = false
  }
}

async function handleQuickTestConnection() {
  if (!cameraStore.activeProfile) return
  testingConnection.value = true
  try {
    const result = await cameraStore.testConnection(cameraStore.activeProfile.id)
    if (result?.success) {
      connectionHealth.value = 'online'
      if (result.status) {
        quickTelemetry.value = result.status
      } else {
        await fetchQuickTelemetry()
      }
      await loadCapabilities()
      message.success('相机通信连接正常')
    } else {
      connectionHealth.value = 'error'
      message.error(`相机连接失败：${result?.error || '未响应'}`)
    }
  } catch (err) {
    connectionHealth.value = 'error'
    message.error(`测试连接出错：${err.message}`)
  } finally {
    testingConnection.value = false
  }
}

async function fetchQuickTelemetry() {
  if (!cameraStore.hasActiveProfile) return
  telemetryLoading.value = true
  try {
    const status = await window.electronAPI.camera.getStatus()
    quickTelemetry.value = status
    connectionHealth.value = 'online'
  } catch {
    connectionHealth.value = 'error'
  } finally {
    telemetryLoading.value = false
  }
}

async function loadPreviewRefreshSetting() {
  try {
    const saved = await window.electronAPI?.settings?.get?.('preview_refresh_rate')
    if (saved) {
      const rate = parseFloat(saved)
      if (Number.isFinite(rate) && rate > 0) {
        refreshRate.value = rate
      }
    }
  } catch {
    // ignore
  }
}

// ================= Live Preview Methods =================
function startPreview() {
  if (!cameraStore.hasActiveProfile) {
    message.warning('请先配置并激活一台多光谱相机')
    return
  }
  stopPreview()
  isPlaying.value = true
  previewError.value = null
  lastFrameTime = null

  fetchPreviewFrame()
  const intervalMs = Math.max(200, Math.floor(1000 / (refreshRate.value || 0.5)))
  previewIntervalId = setInterval(fetchPreviewFrame, intervalMs)
}

function stopPreview() {
  const wasPlaying = isPlaying.value
  isPlaying.value = false
  if (previewIntervalId) {
    clearInterval(previewIntervalId)
    previewIntervalId = null
  }
  if (wasPlaying) {
    window.electronAPI?.preview?.stopStream?.().catch(() => {})
  }
}

async function fetchPreviewFrame() {
  if (!isPlaying.value) return
  try {
    previewLoading.value = true
    const startTime = Date.now()
    const frame = await window.electronAPI.preview.getFrame()

    previewDataURL.value = frame.dataURL
    frameTimestamp.value = frame.timestamp
    frameSize.value = frame.size || 0
    connectionHealth.value = 'online'

    if (lastFrameTime) {
      const delta = Math.max(1, startTime - lastFrameTime)
      currentRate.value = 1000 / delta
    }
    lastFrameTime = startTime
    previewError.value = null
  } catch (err) {
    previewError.value = err.message || '获取实时预览帧失败'
    connectionHealth.value = 'error'
  } finally {
    previewLoading.value = false
  }
}

function retryPreview() {
  previewError.value = null
  if (!isPlaying.value) {
    startPreview()
  } else {
    fetchPreviewFrame()
  }
}

// ================= Capture & Timer Methods =================
async function loadCapabilities() {
  if (!cameraStore.hasActiveProfile) return
  try {
    const caps = await window.electronAPI.camera.probeCapabilities()
    capabilities.value = caps || { timer: false, config: false, capture: false }
    capabilitiesProbed.value = true
  } catch {
    capabilitiesProbed.value = true
  }
}

async function handleManualCapture() {
  if (!cameraStore.hasActiveProfile) {
    message.warning('请先激活相机配置')
    return
  }
  manualCaptureLoading.value = true
  lastCaptureId.value = null
  capturePollError.value = null

  try {
    const result = await window.electronAPI.camera.capture()
    const capId = result?.id || result?.capture_id || `CAP_${Date.now().toString().slice(-5)}`
    lastCaptureId.value = capId

    captureHistory.value.unshift({
      capture_id: capId,
      type: 'Manual',
      status: 'pending',
      previewUrls: [],
      previewLoading: false,
      previewProgress: 0,
      timestamp: Date.now()
    })
    await persistCaptureHistory()
    message.success(`已触发 5 波段同步拍摄 (#${capId})`)

    if (result?.id || result?.capture_id) {
      startCapturePolling(capId)
    }
  } catch (err) {
    message.error(`触发拍摄失败：${err.message}`)
  } finally {
    manualCaptureLoading.value = false
  }
}

async function handleStartTimer() {
  if (!cameraStore.hasActiveProfile) return
  timerActionLoading.value = true
  try {
    const intervalSec =
      timerUnit.value === 'minutes' ? timerInterval.value * 60 : timerInterval.value
    await window.electronAPI.camera.startTimer(intervalSec)
    timerRunning.value = true
    message.success(`相机定时连拍已启动（间隔 ${intervalSec} 秒）`)
  } catch (err) {
    message.error(`启动定时连拍失败：${err.message}`)
  } finally {
    timerActionLoading.value = false
  }
}

async function handleStopTimer() {
  timerActionLoading.value = true
  try {
    await window.electronAPI.camera.stopTimer()
    timerRunning.value = false
    message.success('已停止相机定时连拍')
  } catch (err) {
    message.error(`停止定时连拍失败：${err.message}`)
  } finally {
    timerActionLoading.value = false
  }
}

function buildCameraImageUrl(remotePath) {
  if (!remotePath) return ''
  const base = cameraBaseUrl.value
  if (!base) return remotePath
  return `${base}${remotePath.startsWith('/') ? '' : '/'}${remotePath}`
}

async function decodeTiffToDataUrl(arrayBuffer) {
  const ifds = UTIF.decode(arrayBuffer)
  if (!ifds?.length) throw new Error('无效的 TIFF 数据')
  UTIF.decodeImage(arrayBuffer, ifds[0])
  const rgba = UTIF.toRGBA8(ifds[0])
  const { width, height } = ifds[0]
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('Canvas 不可用')
  const imageData = ctx.createImageData(width, height)
  imageData.data.set(rgba)
  ctx.putImageData(imageData, 0, 0)
  return canvas.toDataURL('image/png')
}

async function loadCapturePreviews(captureId, statusObj) {
  const rawCache = statusObj?.raw_cache_path
  if (!rawCache) return

  const entries = Object.entries(rawCache)
    .filter(([, p]) => typeof p === 'string' && p.length > 0)
    .sort((a, b) => Number(a[0]) - Number(b[0]))

  const previewUrls = []
  const total = entries.length
  let completed = 0

  if (total > 0) {
    setCapturePreviewProgress(captureId, 0, true)
  }

  for (const [, p] of entries) {
    try {
      const response = await fetch(buildCameraImageUrl(p))
      const buffer = await response.arrayBuffer()
      const dataUrl = await decodeTiffToDataUrl(buffer)
      previewUrls.push(dataUrl)
    } catch (err) {
      console.warn('[Acquisition] Preview decode failed:', err)
    } finally {
      completed += 1
      const pct = total > 0 ? Math.round((completed / total) * 100) : 100
      setCapturePreviewProgress(captureId, pct, completed < total)
    }
  }

  if (previewUrls.length > 0) {
    const item = captureHistory.value.find(e => e.capture_id === captureId)
    if (item) item.previewUrls = previewUrls
    await persistCaptureHistory()
  }
  setCapturePreviewProgress(captureId, 100, false)
}

function setCapturePreviewProgress(captureId, progress, loading) {
  const item = captureHistory.value.find(e => e.capture_id === captureId)
  if (item) {
    item.previewProgress = progress
    item.previewLoading = loading
  }
}

function updateCaptureStatus(captureId, statusVal) {
  const item = captureHistory.value.find(e => e.capture_id === captureId)
  if (item) {
    item.status = statusVal
  }
  persistCaptureHistory()
}

function stopCapturePolling() {
  if (capturePollTimer) {
    clearTimeout(capturePollTimer)
    capturePollTimer = null
  }
  capturePolling.value = false
}

function startCapturePolling(captureId) {
  stopCapturePolling()
  capturePolling.value = true
  capturePollError.value = null
  let attempts = 0

  const poll = async () => {
    attempts += 1
    try {
      const status = await window.electronAPI.camera.getCaptureStatus(captureId)
      if (status?.status === 'complete') {
        capturePolling.value = false
        updateCaptureStatus(captureId, 'downloading')
        await loadCapturePreviews(captureId, status)
        updateCaptureStatus(captureId, 'complete')
        fetchQuickTelemetry()
        return
      }
      if (status?.status === 'failed' || status?.status === 'error') {
        capturePolling.value = false
        updateCaptureStatus(captureId, status.status)
        message.error('相机端拍摄任务返回失败状态')
        return
      }
    } catch (err) {
      capturePollError.value = `查询拍摄状态异常：${err.message}`
    }

    if (attempts >= CAPTURE_POLL_MAX_ATTEMPTS) {
      capturePolling.value = false
      capturePollError.value = '等待拍摄完成超时，可在「相机文件与同步入库」直接查看 SD 卡文件'
      updateCaptureStatus(captureId, 'timeout')
      return
    }
    capturePollTimer = setTimeout(poll, CAPTURE_POLL_INTERVAL_MS)
  }

  poll()
}

async function loadCaptureHistory() {
  try {
    const stored = await window.electronAPI.captureHistory.get()
    if (Array.isArray(stored) && stored.length > 0) {
      captureHistory.value = stored.map(item => ({
        ...item,
        type: item?.type ?? item?.capture_type ?? 'Manual',
        timestamp: item?.timestamp ?? item?.created_at ?? Date.now()
      }))
    }
  } catch (err) {
    console.warn('[Acquisition] Failed to load capture history:', err)
  }
}

async function persistCaptureHistory() {
  try {
    const plain = captureHistory.value.map(rawItem => {
      const item = toRaw(rawItem)
      return {
        capture_id: item.capture_id,
        type: item.type,
        status: item.status,
        timestamp: item.timestamp,
        previewUrls: Array.isArray(item.previewUrls) ? item.previewUrls.slice() : [],
        previewLoading: Boolean(item.previewLoading),
        previewProgress: Number(item.previewProgress || 0)
      }
    })
    await window.electronAPI.captureHistory.set(plain)
  } catch (err) {
    console.warn('[Acquisition] Failed to persist capture history:', err)
  }
}

function toggleSelectCapture(captureId, checked) {
  if (checked) {
    if (!selectedCaptureIds.value.includes(captureId)) {
      selectedCaptureIds.value.push(captureId)
    }
  } else {
    selectedCaptureIds.value = selectedCaptureIds.value.filter(id => id !== captureId)
  }
}

function toggleSelectAllCaptures() {
  if (allCapturesSelected.value) {
    selectedCaptureIds.value = []
  } else {
    selectedCaptureIds.value = captureHistory.value.map(e => e.capture_id)
  }
}

async function handleBatchDeleteCaptures() {
  if (selectedCaptureIds.value.length === 0) return
  captureHistory.value = captureHistory.value.filter(
    e => !selectedCaptureIds.value.includes(e.capture_id)
  )
  selectedCaptureIds.value = []
  await persistCaptureHistory()
  message.success('已清理选中的历史快视记录')
}

async function handleBatchExportCaptures() {
  if (selectedCaptureIds.value.length === 0) return
  exportLoading.value = true
  try {
    const captureIds = selectedCaptureIds.value.map(String)
    const result = await window.electronAPI.captureHistory.export({ captureIds })
    if (result?.canceled) return
    if (result?.success) {
      message.success(`快视预览包已导出至：${result.directory}`)
    } else {
      message.error('导出失败')
    }
  } catch (err) {
    message.error(`导出出错：${err.message}`)
  } finally {
    exportLoading.value = false
  }
}

// ================= Tab 2: Camera Files & Project Sync Methods =================
async function loadFiles() {
  if (!cameraStore.hasActiveProfile) return
  filesLoading.value = true
  try {
    const result = await window.electronAPI.camera.listFiles(currentPath.value)
    if (Array.isArray(result)) {
      files.value = result.map(item => {
        const name = item.name || item
        const type = item.type || (item.is_dir ? 'directory' : 'file')
        return {
          name,
          path: `${currentPath.value}/${name}`.replace(/\/+/g, '/'),
          type,
          size: item.size || 0
        }
      })
    } else if (result && (Array.isArray(result.directories) || Array.isArray(result.files))) {
      const dirs = (result.directories || []).map(dirName => {
        const name = typeof dirName === 'string' ? dirName : dirName.name
        return {
          name,
          path: `${currentPath.value}/${name}`.replace(/\/+/g, '/'),
          type: 'directory',
          size: 0
        }
      })
      const fileItems = (result.files || []).map(file => {
        const name = file.name || file
        return {
          name,
          path: `${currentPath.value}/${name}`.replace(/\/+/g, '/'),
          type: 'file',
          size: file.size || 0
        }
      })
      files.value = [...dirs, ...fileItems]
    } else {
      files.value = []
    }
  } catch (err) {
    message.error(`读取相机文件目录失败：${err.message}`)
    files.value = []
  } finally {
    filesLoading.value = false
  }
}

function navigateTo(path) {
  currentPath.value = path
  selectedFiles.value = []
  loadFiles()
}

function buildPath(idx) {
  return '/' + pathSegments.value.slice(0, idx + 1).join('/')
}

function onSelectFilesChange(keys) {
  selectedFiles.value = keys
}

function isImageFile(name = '') {
  return /\.(tif|tiff|jpg|jpeg|png)$/i.test(name)
}

async function ensureManagedRawDataset() {
  const cleanName = (syncForm.batchName || '').trim() || `${todayStr}_航拍采集`

  // Reuse activeSyncedDataset if batchName and project match in this session
  if (
    activeSyncedDataset.value &&
    activeSyncedDataset.value.projectId === projectStore.activeProjectId &&
    activeSyncedDataset.value.name === cleanName
  ) {
    const upd = await projectStore.updateDataset(activeSyncedDataset.value.id, {
      acquisitionDate: syncForm.acquisitionDate || todayStr,
      growthStage: syncForm.growthStage || '',
      fieldId: syncForm.fieldId ?? null
    })
    if (upd?.success && upd.dataset) {
      activeSyncedDataset.value = upd.dataset
    }
    return activeSyncedDataset.value
  }

  const createRes = await projectStore.createDataset({
    name: cleanName,
    folderName: cleanName,
    type: 'raw',
    storageMode: 'managed',
    acquisitionDate: syncForm.acquisitionDate || todayStr,
    growthStage: syncForm.growthStage || '',
    fieldId: syncForm.fieldId ?? null,
    notes: `由设备采集中心 (${cameraStore.activeProfile?.name || '多光谱相机'}) 同步归档`
  })

  if (!createRes?.success || !createRes.dataset) {
    throw new Error(createRes?.error || '创建项目原始数据集目录失败')
  }

  activeSyncedDataset.value = createRes.dataset
  return createRes.dataset
}

async function enqueueCameraDownloads(items) {
  if (!items || items.length === 0) return
  syncSubmitting.value = true
  try {
    const plainItems = JSON.parse(JSON.stringify(items))
    if (syncMode.value === 'project' && projectStore.activeProject) {
      const targetDs = await ensureManagedRawDataset()
      await window.electronAPI.download.addToQueue(plainItems, {
        targetDirectory: targetDs.directoryPath
      })
      await downloadStore.loadDownloads()
      downloadStore.startAutoRefresh()
      message.success(`已加入传输队列，将直接归档至项目数据集「${targetDs.name}」`)
    } else {
      await downloadStore.addToQueue(plainItems)
      downloadStore.startAutoRefresh()
      message.success(`已将 ${plainItems.length} 项加入默认下载队列`)
    }
  } catch (err) {
    message.error(`加入下载队列失败：${err.message}`)
  } finally {
    syncSubmitting.value = false
  }
}

async function handleDownloadSingleItem(record) {
  await enqueueCameraDownloads([
    {
      remote_path: record.path,
      size: record.size,
      type: record.type
    }
  ])
}

async function handleDownloadSelected() {
  const itemsToDownload = files.value
    .filter(f => selectedFiles.value.includes(f.path))
    .map(f => ({
      remote_path: f.path,
      size: f.size,
      type: f.type
    }))

  if (itemsToDownload.length === 0) {
    message.warning('请先勾选需要同步下载的航拍目录或影像文件')
    return
  }

  await enqueueCameraDownloads(itemsToDownload)
  selectedFiles.value = []
}

async function handleRescanSyncedDataset() {
  if (!activeSyncedDataset.value?.id) return
  rescanningSynced.value = true
  try {
    const res = await projectStore.rescanDataset(activeSyncedDataset.value.id)
    if (res?.success && res.dataset) {
      activeSyncedDataset.value = res.dataset
      message.success(`已刷新数据集索引：检出 ${res.dataset.captureCount || 0} 组多光谱影像`)
    } else {
      message.error(res?.error || '扫描数据集失败')
    }
  } finally {
    rescanningSynced.value = false
  }
}

async function handoffSyncedToPipeline() {
  if (!activeSyncedDataset.value?.id) return
  rescanningSynced.value = true
  try {
    const res = await projectStore.rescanDataset(activeSyncedDataset.value.id)
    if (res?.success && res.dataset) {
      activeSyncedDataset.value = res.dataset
    }
    projectStore.setWorkflowIntent({
      target: 'pipeline',
      tab: 'smart',
      datasetId: activeSyncedDataset.value.id
    })
    router.push({ path: '/pipeline', query: { tab: 'smart' } })
  } finally {
    rescanningSynced.value = false
  }
}

async function openPathInExplorer(dirPath) {
  if (!dirPath) return
  const res = await window.electronAPI?.app?.openPath?.(dirPath)
  if (res && !res.success && res.error) {
    message.warning(`无法打开目录：${res.error}`)
  }
}

async function handleOpenTargetDirectory() {
  if (syncMode.value === 'project' && activeSyncedDataset.value?.directoryPath) {
    await openPathInExplorer(activeSyncedDataset.value.directoryPath)
    return
  }
  try {
    const res = await downloadStore.openDownloadDirectory()
    if (!res?.success && res?.error) {
      message.warning(`无法打开默认下载目录：${res.error}`)
    }
  } catch (err) {
    message.error(err.message)
  }
}

async function handleClearCompletedDownloads() {
  try {
    const count = await downloadStore.clearCompleted()
    message.success(`已清理 ${count || 0} 条已完成传输记录`)
  } catch (err) {
    message.error(`清理失败：${err.message}`)
  }
}

// Delete & Format SD Card Methods
async function resumeDeleteTask() {
  try {
    const activeTask = await window.electronAPI.camera.getActiveDeleteTask()
    if (activeTask && (activeTask.status === 'running' || activeTask.status === 'preparing')) {
      deleteTask.value = activeTask
      deleteTaskId.value = activeTask.id
      startDeleteTaskPolling()
    }
  } catch {
    // ignore
  }
}

function startDeleteTaskPolling() {
  if (deleteTaskTimer.value || !deleteTaskId.value) return
  deleteTaskTimer.value = setInterval(async () => {
    try {
      const task = await window.electronAPI.camera.getDeleteTask(deleteTaskId.value)
      if (!task) {
        stopDeleteTaskPolling()
        deleteTask.value = null
        return
      }
      deleteTask.value = task
      if (task.status === 'completed' || task.status === 'failed') {
        stopDeleteTaskPolling()
        if (task.status === 'completed') {
          message.success('相机文件删除完成')
          deleteTask.value = null
        } else if (task.error_message) {
          message.error(`删除失败：${task.error_message}`)
        }
        deleteTaskId.value = null
        await loadFiles()
      }
    } catch {
      // ignore
    }
  }, 1000)
}

function stopDeleteTaskPolling() {
  if (deleteTaskTimer.value) {
    clearInterval(deleteTaskTimer.value)
    deleteTaskTimer.value = null
  }
}

async function handleDeleteItems(items) {
  if (deleteTask.value && ['running', 'preparing'].includes(deleteTask.value.status)) {
    message.warning('当前已有删除任务正在执行，请稍候')
    return
  }
  try {
    const payload = items.map(item => ({ path: item.path, type: item.type }))
    const task = await window.electronAPI.camera.deletePaths(payload)
    if (!task?.id) {
      message.error('无法启动文件删除任务')
      return
    }
    deleteTask.value = task
    deleteTaskId.value = task.id
    selectedFiles.value = []
    startDeleteTaskPolling()
  } catch (err) {
    message.error(`删除出错：${err.message}`)
  }
}

async function handleDeleteSelected() {
  const itemsToDelete = files.value.filter(f => selectedFiles.value.includes(f.path))
  if (itemsToDelete.length === 0) return
  await handleDeleteItems(itemsToDelete)
}

function openFormatSdModal() {
  formatConfirmText.value = ''
  formatModalVisible.value = true
}

async function confirmFormatSD() {
  if (formatConfirmText.value !== 'ERASE') {
    message.error('请准确输入大写 ERASE 以确认格式化操作')
    return
  }
  try {
    await window.electronAPI.camera.formatSDCard()
    message.success('相机 SD 存储卡已成功格式化')
    formatModalVisible.value = false
    formatConfirmText.value = ''
    currentPath.value = '/'
    await loadFiles()
    fetchQuickTelemetry()
  } catch (err) {
    message.error(`格式化失败：${err.message}`)
  }
}

// Formatting Helpers
function getDeleteProgress(task) {
  if (!task || !task.total) return 0
  return Math.round((task.completed / task.total) * 100)
}

function getFileName(remotePath = '') {
  return String(remotePath).split('/').filter(Boolean).pop() || remotePath
}

function getDownloadProgress(dl) {
  if (dl.total_bytes > 0) {
    return Math.round((dl.downloaded_bytes / dl.total_bytes) * 100)
  }
  if (dl.total_files > 0) {
    return Math.round(((dl.completed_files || 0) / dl.total_files) * 100)
  }
  return dl.status === 'completed' ? 100 : 0
}

function getDownloadProgressStatus(status) {
  if (status === 'completed') return 'success'
  if (status === 'failed') return 'exception'
  if (status === 'downloading') return 'active'
  return 'normal'
}

function getDownloadStatusColor(status) {
  const map = {
    pending: 'default',
    downloading: 'processing',
    paused: 'warning',
    completed: 'success',
    failed: 'error'
  }
  return map[status] || 'default'
}

function getDownloadStatusLabel(status) {
  const map = {
    pending: '排队中',
    downloading: '传输中',
    paused: '已暂停',
    completed: '已完成',
    failed: '失败'
  }
  return map[status] || status
}

function formatCaptureTypeLabel(type) {
  if (!type || String(type).toLowerCase() === 'manual') return '手动快门'
  return String(type)
}

function formatCaptureStatusLabel(status) {
  const key = String(status || 'pending').toLowerCase()
  const map = {
    pending: '写入中',
    downloading: '解码快视',
    complete: '已完成',
    failed: '失败',
    error: '异常',
    timeout: '等待超时'
  }
  return map[key] || status
}

function getCaptureStatusColor(status) {
  const key = String(status || 'pending').toLowerCase()
  if (key === 'complete') return 'green'
  if (key === 'downloading') return 'blue'
  if (key === 'failed' || key === 'error') return 'red'
  if (key === 'timeout') return 'orange'
  return 'default'
}

function formatShortTime(ts) {
  if (!ts) return '--'
  const d = new Date(ts)
  return Number.isNaN(d.getTime()) ? '--' : d.toLocaleTimeString('zh-CN')
}

function formatFullTime(ts) {
  if (!ts) return '--'
  const n = typeof ts === 'string' ? Number(ts) : ts
  const d = Number.isFinite(n) ? new Date(n) : new Date(ts)
  return Number.isNaN(d.getTime()) ? '--' : d.toLocaleString('zh-CN')
}

function formatBytes(bytes) {
  const num = Number(bytes) || 0
  if (num <= 0) return '0 B'
  const k = 1024
  const units = ['B', 'KB', 'MB', 'GB']
  const i = Math.min(units.length - 1, Math.floor(Math.log(num) / Math.log(k)))
  return `${(num / Math.pow(k, i)).toFixed(i === 0 ? 0 : 2)} ${units[i]}`
}
</script>

<style scoped>
.acquisition-view {
  padding-bottom: 16px;
}

.m-0 {
  margin: 0 !important;
}

.ml-2 {
  margin-left: 8px;
}

.subnav-count-pill {
  background: var(--agy-primary);
  color: #fff;
  border-radius: 999px;
  padding: 0 6px;
  font-size: 11px;
  line-height: 18px;
  font-weight: 600;
}

/* Compact Telemetry Strip */
.acq-telemetry-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  background: var(--agy-surface);
  border: 1px solid var(--agy-border);
  border-radius: var(--agy-radius-md);
  padding: 10px 16px;
  box-shadow: var(--agy-shadow-sm);
}

.acq-strip-left,
.acq-strip-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.strip-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--agy-text-secondary);
}

.telemetry-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  background: var(--agy-surface-subtle);
  border: 1px solid var(--agy-border);
  color: var(--agy-text-secondary);
}

.telemetry-pill.ok {
  background: #ecfdf5;
  border-color: #b7e4c7;
  color: #1b4332;
}

.telemetry-pill.warn {
  background: #fffbeb;
  border-color: #fde68a;
  color: #92400e;
}

.telemetry-pill.err {
  background: #fef2f2;
  border-color: #fecaca;
  color: #991b1b;
}

.telemetry-pill.project-pill {
  background: #f0f7f4;
  border-color: #cde5d8;
  color: var(--agy-primary);
  font-weight: 600;
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #9ca3af;
}

.telemetry-pill.ok .status-dot {
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.18);
}

.telemetry-pill.err .status-dot {
  background: #ef4444;
}

/* Live Tab */
.card-title-inline {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.title-accent-icon {
  color: var(--agy-primary);
}

.ctrl-inline-label {
  font-size: 12px;
  color: var(--agy-text-muted);
}

.live-viewport {
  position: relative;
  min-height: 520px;
  background: #101915;
  border-radius: 8px;
  border: 1px solid #1f332a;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.viewport-empty {
  width: 100%;
  min-height: 520px;
  background: var(--agy-surface-subtle);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 32px;
}

.viewport-standby {
  text-align: center;
  max-width: 440px;
}

.standby-icon {
  width: 56px;
  height: 56px;
  margin: 0 auto 12px;
  border-radius: 14px;
  background: var(--agy-primary-light);
  color: var(--agy-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
}

.standby-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--agy-text-primary);
}

.standby-desc {
  font-size: 12.5px;
  color: var(--agy-text-muted);
  margin-top: 6px;
  line-height: 1.6;
}

.viewport-frame-wrap {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 520px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.viewport-img {
  max-width: 100%;
  max-height: 540px;
  object-fit: contain;
}

.viewport-hud {
  position: absolute;
  left: 12px;
  bottom: 12px;
  display: inline-flex;
  align-items: center;
  gap: 12px;
  padding: 5px 12px;
  border-radius: 6px;
  background: rgba(16, 25, 21, 0.76);
  backdrop-filter: blur(6px);
  color: #e6f4ec;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.hud-live-badge {
  color: #34d399;
  font-weight: 700;
}

.viewport-corner-spin {
  position: absolute;
  top: 12px;
  right: 12px;
  background: rgba(255, 255, 255, 0.88);
  padding: 6px 8px;
  border-radius: 6px;
}

/* Capture Right Column */
.capture-box-header,
.timer-header-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.capture-box-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--agy-text-primary);
}

.capture-box-sub {
  font-size: 12px;
  color: var(--agy-text-muted);
  margin-top: 2px;
}

.timer-controls-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.recent-history-scroll {
  max-height: 360px;
  overflow-y: auto;
  padding-right: 4px;
}

.capture-history-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.capture-history-item {
  border: 1px solid var(--agy-border);
  border-radius: 8px;
  padding: 10px 12px;
  background: var(--agy-surface-subtle);
}

.ch-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
}

.ch-id {
  font-weight: 600;
  font-size: 13px;
  color: var(--agy-text-primary);
}

.ch-meta-tags {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.ch-time {
  font-size: 11.5px;
  color: var(--agy-text-muted);
  margin-left: 4px;
}

.ch-band-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 6px;
  margin-top: 8px;
}

.ch-band-cell {
  background: #ffffff;
  border: 1px solid var(--agy-border);
  border-radius: 6px;
  padding: 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}

.ch-band-cell :deep(img) {
  width: 100%;
  height: 54px;
  object-fit: cover;
  border-radius: 3px;
}

.ch-band-name {
  font-size: 10.5px;
  color: var(--agy-text-secondary);
  font-weight: 500;
  white-space: nowrap;
}

/* Tab 2: Sync Destination Panel */
.sync-dest-panel {
  background: linear-gradient(180deg, #f6fbf8 0%, #ffffff 100%);
  border: 1px solid var(--agy-primary-border);
  border-radius: var(--agy-radius-md);
  padding: 14px 18px;
  margin-bottom: 16px;
  box-shadow: var(--agy-shadow-sm);
}

.sync-dest-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.sync-dest-title-wrap {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.sync-badge {
  background: var(--agy-primary);
  color: #fff;
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
}

.sync-title {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--agy-text-primary);
}

.sync-subtitle {
  font-size: 12px;
  color: var(--agy-text-muted);
}

.sync-project-body {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px dashed #cfe5d8;
}

.field-mini-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--agy-text-secondary);
  margin-bottom: 4px;
}

.sync-path-preview {
  margin-top: 10px;
  font-size: 12px;
  color: var(--agy-text-muted);
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.sync-path-preview code {
  background: #edf5f0;
  color: #1b4332;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
}

.synced-handoff-bar {
  margin-top: 12px;
  padding: 10px 14px;
  background: #e9f5ee;
  border: 1px solid #b7e4c7;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.synced-handoff-info {
  display: flex;
  align-items: center;
  gap: 10px;
}

.synced-ok-icon {
  font-size: 20px;
  color: var(--agy-primary);
}

.synced-title {
  font-size: 13px;
  color: var(--agy-text-primary);
}

.synced-dir {
  font-size: 11.5px;
  color: var(--agy-text-secondary);
  margin-top: 2px;
}

/* File Browser & Download Queue */
.sd-breadcrumb-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: var(--agy-surface-subtle);
  border: 1px solid var(--agy-border);
  border-radius: 6px;
}

.sd-item-count {
  font-size: 12px;
  color: var(--agy-text-muted);
}

.dir-link {
  font-weight: 600;
  color: var(--agy-primary);
}

.file-label {
  color: var(--agy-text-primary);
}

.download-list-scroll {
  max-height: 490px;
  overflow-y: auto;
  padding-right: 4px;
}

.dl-item {
  padding: 10px 4px !important;
}

.dl-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 4px;
}

.dl-name {
  font-weight: 600;
  font-size: 13px;
  color: var(--agy-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dl-item-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--agy-text-muted);
  margin-top: 2px;
}

.dl-local-path {
  font-size: 11px;
  color: var(--agy-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-top: 2px;
}

.err-inline-text {
  font-size: 12px;
  color: #dc2626;
  margin-top: 4px;
}

/* Connect & Telemetry Subview Banners */
.subview-cta-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 12px 18px;
  background: var(--agy-surface);
  border: 1px solid var(--agy-primary-border);
  border-radius: var(--agy-radius-md);
  box-shadow: var(--agy-shadow-sm);
}

.cta-banner-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.cta-ok-icon {
  font-size: 22px;
  color: var(--agy-primary);
}

.cta-info-icon {
  font-size: 22px;
  color: #0891b2;
}

.cta-banner-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--agy-text-primary);
}

.cta-banner-url {
  font-weight: 400;
  font-size: 12.5px;
  color: var(--agy-text-secondary);
  margin-left: 6px;
}

.cta-banner-desc {
  font-size: 12px;
  color: var(--agy-text-muted);
  margin-top: 2px;
}

.embedded-view-wrapper :deep(.connect-view),
.embedded-view-wrapper :deep(.status-view) {
  max-width: none;
  margin: 0;
}
</style>
