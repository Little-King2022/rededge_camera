<template>
  <div class="ws-page pipeline-view">
    <!-- Top Workspace Header & Segmented Sub-Navigation -->
    <div class="ws-page-header">
      <div class="ws-page-title-group">
        <div class="ws-page-icon">
          <ApartmentOutlined />
        </div>
        <div>
          <h1 class="ws-page-title">数据资产与预处理流水线</h1>
          <div class="ws-page-subtitle">
            统一管理项目原始影像、辐射定标参数、多波段配准与标准反射率成果集
          </div>
        </div>
      </div>

      <div class="ws-subnav">
        <button
          type="button"
          class="ws-subnav-item"
          :class="{ active: activeTab === 'datasets' }"
          @click="switchTab('datasets')"
        >
          <DatabaseOutlined />
          <span>项目数据资产库</span>
          <span v-if="counts.all > 0" class="subnav-count-pill">{{ counts.all }}</span>
        </button>
        <button
          type="button"
          class="ws-subnav-item"
          :class="{ active: activeTab === 'smart' }"
          @click="switchTab('smart')"
        >
          <ThunderboltOutlined />
          <span>一键预处理流水线</span>
        </button>
        <button
          type="button"
          class="ws-subnav-item"
          :class="{ active: activeTab === 'calibration' }"
          @click="switchTab('calibration')"
        >
          <ExperimentOutlined />
          <span>辐射定标工作台</span>
        </button>
        <button
          type="button"
          class="ws-subnav-item"
          :class="{ active: activeTab === 'alignment' }"
          @click="switchTab('alignment')"
        >
          <BlockOutlined />
          <span>波段配准工作台</span>
        </button>
      </div>
    </div>

    <!-- ================= TAB 1: PROJECT DATASET ASSET LIBRARY ================= -->
    <div v-if="activeTab === 'datasets'" class="pipe-tab-pane">
      <!-- Filter & Action Toolbar -->
      <div class="ds-toolbar-card">
        <div class="ds-filter-pills">
          <button
            type="button"
            class="ds-cat-pill"
            :class="{ active: filterCategory === 'all' }"
            @click="filterCategory = 'all'"
          >
            全部数据 <span>{{ counts.all }}</span>
          </button>
          <button
            type="button"
            class="ds-cat-pill"
            :class="{ active: filterCategory === 'raw' }"
            @click="filterCategory = 'raw'"
          >
            原始影像集 Raw <span>{{ counts.raw }}</span>
          </button>
          <button
            type="button"
            class="ds-cat-pill"
            :class="{ active: filterCategory === 'calibrated' }"
            @click="filterCategory = 'calibrated'"
          >
            定标成果集 Calibrated <span>{{ counts.calibrated }}</span>
          </button>
          <button
            type="button"
            class="ds-cat-pill"
            :class="{ active: filterCategory === 'aligned' }"
            @click="filterCategory = 'aligned'"
          >
            配准成果集 / 正射图 Aligned <span>{{ counts.aligned }}</span>
          </button>
        </div>

        <div class="ds-toolbar-right">
          <a-input
            v-model:value="searchKeyword"
            allow-clear
            placeholder="搜索数据集名称、生育期或目录..."
            style="width: 230px"
          >
            <template #prefix><SearchOutlined style="color: #8c9c93" /></template>
          </a-input>

          <a-select
            v-model:value="filterFieldId"
            allow-clear
            placeholder="按关联地块筛选"
            style="width: 175px"
          >
            <a-select-option
              v-for="f in scopedFields"
              :key="f.id"
              :value="f.id"
            >
              {{ f.fieldNumber ? `${f.fieldNumber} · ` : '' }}{{ f.name }}
            </a-select-option>
          </a-select>

          <a-button @click="switchTab('smart')">
            <template #icon><ThunderboltOutlined /></template>
            新建一键预处理任务
          </a-button>

          <a-button type="primary" @click="openImportModal">
            <template #icon><FolderAddOutlined /></template>
            + 导入 / 挂载数据集
          </a-button>
        </div>
      </div>

      <!-- Empty State -->
      <div v-if="filteredDatasets.length === 0" class="ds-empty-panel">
        <a-empty
          :description="
            counts.all === 0
              ? '当前项目暂无已登记的数据集，可无损挂载本地多光谱 TIF 目录，或前往设备中心同步相机文件'
              : '没有符合当前筛选条件的数据集'
          "
        >
          <a-space>
            <a-button type="primary" @click="openImportModal">
              <template #icon><FolderAddOutlined /></template>
              无损挂载本地影像目录 / GeoTIFF
            </a-button>
            <a-button @click="router.push({ path: '/acquisition', query: { tab: 'files' } })">
              从多光谱相机同步采集数据
            </a-button>
          </a-space>
        </a-empty>
      </div>

      <!-- Dataset Cards Grid -->
      <a-row v-else :gutter="[16, 16]">
        <a-col
          v-for="ds in filteredDatasets"
          :key="ds.id"
          :xs="24"
          :lg="12"
          :xxl="8"
        >
          <div class="dataset-card">
            <!-- Top Badges Row -->
            <div class="ds-card-top">
              <div class="ds-badges-left">
                <a-tag :color="getDatasetTypeMeta(ds.type).color" class="m-0 font-semibold">
                  {{ getDatasetTypeMeta(ds.type).label }}
                </a-tag>
                <span
                  class="storage-badge"
                  :class="ds.storageMode === 'managed' ? 'managed' : 'external'"
                >
                  {{ ds.storageMode === 'managed' ? '项目托管' : '外部挂载' }}
                </span>
                <span v-if="ds.hasGpsExif" class="spatial-tag gps">EXIF GPS</span>
                <span v-if="ds.hasGeoReference" class="spatial-tag geo">GeoTIFF</span>
              </div>

              <span class="ds-date-text">{{ ds.acquisitionDate || '未记录日期' }}</span>
            </div>

            <!-- Title & Growth Stage -->
            <div class="ds-card-title-row">
              <h3 class="ds-card-title" :title="ds.name">{{ ds.name }}</h3>
              <a-tag v-if="ds.growthStage" color="green" class="m-0">
                {{ ds.growthStage }}
              </a-tag>
            </div>

            <!-- Key Metrics Grid -->
            <div class="ds-metrics-box">
              <div class="ds-metric-cell">
                <span class="dm-label">影像规模</span>
                <span class="dm-val">
                  <template v-if="ds.type === 'raw'">
                    {{ ds.rawCaptureCount || ds.captureCount || 0 }} 组 5波段
                  </template>
                  <template v-else>
                    {{ ds.stackedTifCount || ds.captureCount || ds.totalTifFiles || 0 }} 幅多波段 TIF
                  </template>
                </span>
              </div>
              <div class="ds-metric-cell">
                <span class="dm-label">数据体量</span>
                <span class="dm-val">{{ formatBytes(ds.totalBytes) }}</span>
              </div>
              <div class="ds-metric-cell">
                <span class="dm-label">关联地块</span>
                <span class="dm-val truncate-text" :title="getFieldLabel(ds.fieldId)">
                  {{ getFieldLabel(ds.fieldId) }}
                </span>
              </div>
            </div>

            <!-- Lineage Strip (if derived from a parent dataset) -->
            <div v-if="ds.sourceDatasetId" class="ds-lineage-bar">
              <BranchesOutlined />
              <span>数据谱系：源自「{{ getDatasetName(ds.sourceDatasetId) }}」</span>
              <span v-if="ds.calibrationId" class="lineage-chip">已辐射定标</span>
              <span v-if="ds.type === 'aligned'" class="lineage-chip">已波段配准</span>
            </div>

            <!-- Directory Path Strip -->
            <div class="ds-path-bar">
              <FolderOpenOutlined class="path-icon" />
              <code class="ds-path-code" :title="ds.targetPath || ds.directoryPath">
                {{ ds.targetPath || ds.directoryPath }}
              </code>
              <a-tooltip title="复制路径">
                <button
                  type="button"
                  class="icon-mini-btn"
                  @click="copyPathText(ds.targetPath || ds.directoryPath)"
                >
                  <CopyOutlined />
                </button>
              </a-tooltip>
              <a-tooltip title="在资源管理器中打开">
                <button
                  type="button"
                  class="icon-mini-btn"
                  @click="openLocalPath(ds.directoryPath)"
                >
                  <FolderOpenOutlined />
                </button>
              </a-tooltip>
            </div>

            <div v-if="ds.notes" class="ds-notes-line" :title="ds.notes">
              备注：{{ ds.notes }}
            </div>

            <!-- Organic Next-Step Action Bar -->
            <div class="ds-card-footer">
              <div class="ds-primary-actions">
                <template v-if="ds.type === 'raw'">
                  <a-button
                    type="primary"
                    size="small"
                    @click="launchSmartFromDataset(ds, { cal: true, align: true })"
                  >
                    一键定标配准 <ArrowRightOutlined />
                  </a-button>
                  <a-button
                    size="small"
                    @click="launchSmartFromDataset(ds, { cal: true, align: false })"
                  >
                    辐射定标
                  </a-button>
                </template>

                <template v-else-if="ds.type === 'calibrated'">
                  <a-button
                    type="primary"
                    size="small"
                    @click="launchSmartFromDataset(ds, { cal: false, align: true })"
                  >
                    去波段配准 <ArrowRightOutlined />
                  </a-button>
                  <a-button
                    size="small"
                    @click="handoffDatasetToAnalysis(ds)"
                  >
                    送入光谱分析
                  </a-button>
                </template>

                <template v-else>
                  <a-button
                    type="primary"
                    size="small"
                    @click="handoffDatasetToAnalysis(ds)"
                  >
                    送入影像与地块分析 <ArrowRightOutlined />
                  </a-button>
                </template>
              </div>

              <div class="ds-util-actions">
                <a-tooltip title="重新扫描目录更新文件统计">
                  <a-button
                    size="small"
                    type="text"
                    :loading="rescanningId === ds.id"
                    @click="handleRescanDataset(ds)"
                  >
                    <template #icon><ReloadOutlined /></template>
                  </a-button>
                </a-tooltip>

                <a-tooltip title="编辑数据集归属、生育期与日期">
                  <a-button
                    size="small"
                    type="text"
                    @click="openEditModal(ds)"
                  >
                    <template #icon><EditOutlined /></template>
                  </a-button>
                </a-tooltip>

                <a-popconfirm
                  title="确认从项目资产库移除该数据集索引？（不会删除磁盘上的原始影像文件）"
                  ok-text="移除索引"
                  cancel-text="取消"
                  @confirm="handleDeleteDataset(ds)"
                >
                  <a-tooltip title="移除索引">
                    <a-button size="small" type="text" danger>
                      <template #icon><DeleteOutlined /></template>
                    </a-button>
                  </a-tooltip>
                </a-popconfirm>
              </div>
            </div>
          </div>
        </a-col>
      </a-row>
    </div>

    <!-- ================= TAB 2: SMART ONE-CLICK PREPROCESSING PIPELINE ================= -->
    <div v-else-if="activeTab === 'smart'" class="pipe-tab-pane">
      <!-- Engine Status & Pipeline Ribbon -->
      <div class="smart-ribbon-bar">
        <div class="smart-flow-steps">
          <div class="sf-node active">
            <span class="sf-idx">1</span>
            <span>选择输入源与农情归属</span>
          </div>
          <ArrowRightOutlined class="sf-arrow" />
          <div class="sf-node" :class="{ active: smartForm.enableCalibration }">
            <span class="sf-idx">2</span>
            <span>辐射定标 (DN → 反射率)</span>
          </div>
          <ArrowRightOutlined class="sf-arrow" />
          <div class="sf-node" :class="{ active: smartForm.enableAlignment }">
            <span class="sf-idx">3</span>
            <span>多波段配准 (SIFT / 矩阵)</span>
          </div>
          <ArrowRightOutlined class="sf-arrow" />
          <div class="sf-node active">
            <span class="sf-idx">4</span>
            <span>自动归档注册成果数据集</span>
          </div>
        </div>

        <div class="engine-status-box">
          <span
            class="engine-pill"
            :class="isPythonHealthy ? 'healthy' : 'standby'"
          >
            <span class="dot"></span>
            {{ isPythonHealthy ? 'Python 遥感计算引擎在线' : 'Python 引擎待命（启动任务时自动唤醒）' }}
          </span>
          <a-button
            v-if="!isPythonHealthy"
            size="small"
            :loading="startingPython"
            @click="ensurePythonEngineReady(true)"
          >
            立即唤醒引擎
          </a-button>
        </div>
      </div>

      <!-- Completion Handoff Banner -->
      <div v-if="completedDataset && !pipelineRun.running" class="pipeline-complete-banner">
        <div class="pcb-left">
          <CheckCircleOutlined class="pcb-icon" />
          <div>
            <div class="pcb-title">
              全自动预处理完成！已自动注册成果数据集：<strong>{{ completedDataset.name }}</strong>
              <a-tag :color="getDatasetTypeMeta(completedDataset.type).color" class="ml-2">
                {{ getDatasetTypeMeta(completedDataset.type).label }}
              </a-tag>
            </div>
            <div class="pcb-desc">
              共生成 {{ completedDataset.stackedTifCount || completedDataset.captureCount || completedDataset.totalTifFiles || 0 }} 幅 5 波段标准成果影像
              （{{ formatBytes(completedDataset.totalBytes) }}） · 保存于 {{ completedDataset.directoryPath }}
            </div>
          </div>
        </div>
        <a-space wrap>
          <a-button @click="openLocalPath(completedDataset.directoryPath)">
            打开成果文件夹
          </a-button>
          <a-button @click="switchTab('datasets')">
            在数据资产库查看
          </a-button>
          <a-button type="primary" @click="handoffDatasetToAnalysis(completedDataset)">
            立即送入影像与地块时序分析 <ArrowRightOutlined />
          </a-button>
        </a-space>
      </div>

      <!-- Live Execution Progress Card (when running or failed) -->
      <a-card
        v-if="pipelineRun.running || pipelineRun.status === 'failed'"
        class="pipeline-progress-card"
      >
        <div class="pp-header">
          <div>
            <div class="pp-stage-title">{{ pipelineRun.stageLabel }}</div>
            <div class="pp-sub-info">
              <span v-if="pipelineRun.currentCapture">
                当前处理景号：<code>{{ pipelineRun.currentCapture }}</code> ·
              </span>
              <span>
                已完成 {{ pipelineRun.processedCaptures }} / {{ pipelineRun.totalCaptures || '--' }} 组影像
              </span>
            </div>
          </div>
          <a-button
            v-if="pipelineRun.running"
            danger
            size="small"
            @click="cancelRunningPipeline"
          >
            <template #icon><StopOutlined /></template>
            取消流水线任务
          </a-button>
        </div>

        <a-progress
          :percent="Math.round(pipelineRun.overallPercent)"
          :status="
            pipelineRun.status === 'failed'
              ? 'exception'
              : pipelineRun.running
                ? 'active'
                : 'success'
          "
          :stroke-color="{ '0%': '#2d6a4f', '100%': '#40916c' }"
        />

        <a-alert
          v-if="pipelineRun.errorMessage"
          type="error"
          show-icon
          class="mt-2"
          :message="pipelineRun.errorMessage"
        />
      </a-card>

      <!-- 3-Step Configuration Cards -->
      <a-row :gutter="[16, 16]">
        <!-- Left 14 Cols: Step 1 + Step 2 + Step 3 -->
        <a-col :xs="24" :xl="15">
          <!-- STEP 1: Input Dataset -->
          <a-card class="step-config-card mb-3">
            <template #title>
              <div class="step-card-header">
                <span class="step-num-badge">STEP 1</span>
                <span>选择输入数据集与农情元数据</span>
              </div>
            </template>
            <template #extra>
              <a-radio-group v-model:value="smartForm.sourceMode" size="small" button-style="solid">
                <a-radio-button value="dataset">从项目资产库选择</a-radio-button>
                <a-radio-button value="custom">浏览本地自定义目录</a-radio-button>
              </a-radio-group>
            </template>

            <a-form layout="vertical">
              <a-form-item
                v-if="smartForm.sourceMode === 'dataset'"
                label="选择待处理的项目数据集"
                class="mb-3"
              >
                <a-select
                  v-model:value="smartForm.sourceDatasetId"
                  placeholder="请选择原始影像集 (Raw) 或辐射定标集 (Calibrated)"
                  style="width: 100%"
                  show-search
                  option-filter-prop="label"
                  @change="handleSelectSourceDataset"
                >
                  <a-select-option
                    v-for="ds in preprocessCandidateDatasets"
                    :key="ds.id"
                    :value="ds.id"
                    :label="ds.name"
                  >
                    <div class="ds-select-opt">
                      <span>
                        <a-tag :color="getDatasetTypeMeta(ds.type).color" size="small">
                          {{ getDatasetTypeMeta(ds.type).label }}
                        </a-tag>
                        <strong>{{ ds.name }}</strong>
                      </span>
                      <span class="opt-sub">
                        {{ ds.captureCount || ds.totalTifFiles || 0 }} 组 · {{ ds.acquisitionDate || '' }}
                      </span>
                    </div>
                  </a-select-option>
                </a-select>
                <div v-if="selectedSourceDataset" class="form-helper-note">
                  源路径：<code>{{ selectedSourceDataset.directoryPath }}</code>
                </div>
              </a-form-item>

              <a-form-item v-else label="选择本地待处理多光谱影像目录" class="mb-3">
                <a-input-group compact>
                  <a-input
                    v-model:value="smartForm.customInputDir"
                    readonly
                    placeholder="请选择包含 5 波段单通道 TIF 或定标 TIF 的目录"
                    style="width: calc(100% - 104px)"
                  />
                  <a-button style="width: 104px" @click="pickSmartCustomInput">
                    浏览目录...
                  </a-button>
                </a-input-group>
                <div v-if="customInputScan" class="form-helper-note">
                  检出 {{ customInputScan.rawCaptureCount }} 组原始 5波段拍摄、{{ customInputScan.stackedTifCount }} 幅合成 TIF
                  （自动识别日期：{{ customInputScan.acquisitionDate }}）
                </div>
              </a-form-item>

              <a-row :gutter="12">
                <a-col :xs="24" :md="9">
                  <a-form-item label="输出成果数据集名称" class="mb-0">
                    <a-input
                      v-model:value="smartForm.outputDatasetName"
                      placeholder="自动根据源数据集命名"
                    />
                  </a-form-item>
                </a-col>
                <a-col :xs="12" :md="5">
                  <a-form-item label="采集日期" class="mb-0">
                    <a-input v-model:value="smartForm.acquisitionDate" type="date" />
                  </a-form-item>
                </a-col>
                <a-col :xs="12" :md="5">
                  <a-form-item label="作物生育期" class="mb-0">
                    <a-select
                      v-model:value="smartForm.growthStage"
                      allow-clear
                      placeholder="可选"
                    >
                      <a-select-option
                        v-for="st in GROWTH_STAGE_OPTIONS"
                        :key="st.value"
                        :value="st.value"
                      >
                        {{ st.label }}
                      </a-select-option>
                    </a-select>
                  </a-form-item>
                </a-col>
                <a-col :xs="24" :md="5">
                  <a-form-item label="关联地块" class="mb-0">
                    <a-select
                      v-model:value="smartForm.fieldId"
                      allow-clear
                      placeholder="自动空间匹配"
                    >
                      <a-select-option
                        v-for="f in scopedFields"
                        :key="f.id"
                        :value="f.id"
                      >
                        {{ f.fieldNumber ? `${f.fieldNumber}·` : '' }}{{ f.name }}
                      </a-select-option>
                    </a-select>
                  </a-form-item>
                </a-col>
              </a-row>
            </a-form>
          </a-card>

          <!-- STEP 2: Radiometric Calibration -->
          <a-card class="step-config-card mb-3" :class="{ muted: !smartForm.enableCalibration }">
            <template #title>
              <div class="step-card-header">
                <span class="step-num-badge">STEP 2</span>
                <span>辐射定标配置 (Radiometric Calibration)</span>
              </div>
            </template>
            <template #extra>
              <a-space>
                <span class="switch-hint">
                  {{ smartForm.enableCalibration ? '已启用辐射定标' : '跳过辐射定标' }}
                </span>
                <a-switch v-model:checked="smartForm.enableCalibration" @change="refreshAutoOutputName" />
              </a-space>
            </template>

            <div v-if="!smartForm.enableCalibration" class="step-skipped-hint">
              已跳过辐射定标阶段（适用于输入源本身已完成反射率校正的数据集）。
            </div>

            <div v-else>
              <a-alert
                v-if="calibrationStore.sortedRecords.length === 0"
                type="info"
                show-icon
                class="mb-3"
                message="当前尚未保存定标板反射率记录，您可先从定标板照片提取参数，或仅依赖相机 DLS 阳光传感器进行辐射校正。"
              >
                <template #action>
                  <a-button size="small" type="primary" ghost @click="switchTab('calibration')">
                    先从定标板照片提取定标参数 →
                  </a-button>
                </template>
              </a-alert>

              <a-row :gutter="16" align="middle">
                <a-col :xs="24" :md="14">
                  <div class="field-mini-label">选择辐射定标参数记录</div>
                  <a-select
                    v-model:value="smartForm.calibrationId"
                    allow-clear
                    placeholder="选择已保存的漫反射定标板参数（不选则仅用 DLS / 辐射亮度去畸变）"
                    style="width: 100%"
                  >
                    <a-select-option
                      v-for="rec in calibrationStore.sortedRecords"
                      :key="rec.id"
                      :value="rec.id"
                    >
                      {{ rec.serial || `定标记录 #${rec.id}` }}
                      <span v-if="rec.camera_model" style="color: #6b7f74">
                        ({{ rec.camera_model }})
                      </span>
                      <a-tag v-if="rec.is_active" color="green" size="small" class="ml-2">
                        当前默认
                      </a-tag>
                    </a-select-option>
                  </a-select>
                </a-col>

                <a-col :xs="24" :md="10">
                  <div class="dls-toggle-box">
                    <a-switch v-model:checked="smartForm.useDls" size="small" />
                    <div>
                      <div class="dls-title">启用 DLS 下行光强传感器校正</div>
                      <div class="dls-sub">融合太阳高度角与实时辐照度补偿</div>
                    </div>
                  </div>
                </a-col>
              </a-row>
            </div>
          </a-card>

          <!-- STEP 3: Multi-Band Alignment -->
          <a-card class="step-config-card" :class="{ muted: !smartForm.enableAlignment }">
            <template #title>
              <div class="step-card-header">
                <span class="step-num-badge">STEP 3</span>
                <span>多波段空间配准与合成配置 (Band Alignment)</span>
              </div>
            </template>
            <template #extra>
              <a-space>
                <span class="switch-hint">
                  {{ smartForm.enableAlignment ? '已启用多波段配准' : '跳过波段配准' }}
                </span>
                <a-switch v-model:checked="smartForm.enableAlignment" @change="refreshAutoOutputName" />
              </a-space>
            </template>

            <div v-if="!smartForm.enableAlignment" class="step-skipped-hint">
              已跳过多波段配准阶段，流水线将在完成辐射定标后直接归档为「辐射定标集」。
            </div>

            <div v-else>
              <a-form layout="vertical">
                <a-form-item label="波段配准策略" class="mb-3">
                  <a-radio-group v-model:value="smartForm.alignmentMode" button-style="solid">
                    <a-radio-button value="per_image">
                      逐张自适应 SIFT 配准（推荐，无需预生成矩阵）
                    </a-radio-button>
                    <a-radio-button value="fixed">
                      使用固定配准矩阵 (Warp Matrix)
                    </a-radio-button>
                  </a-radio-group>
                </a-form-item>

                <a-row :gutter="16">
                  <a-col v-if="smartForm.alignmentMode === 'per_image'" :xs="24" :md="10">
                    <a-form-item label="特征提取与优化算法" class="mb-3">
                      <a-select v-model:value="smartForm.alignmentMethod" style="width: 100%">
                        <a-select-option value="sift">SIFT 特征点匹配（推荐高鲁棒性）</a-select-option>
                        <a-select-option value="opencv">OpenCV ECC 增强相关系数</a-select-option>
                      </a-select>
                    </a-form-item>
                  </a-col>

                  <a-col :xs="24" :md="smartForm.alignmentMode === 'per_image' ? 14 : 24">
                    <a-form-item
                      :label="
                        smartForm.alignmentMode === 'per_image'
                          ? '备用回退配准矩阵（可选，当极个别水面/纯色景特征点不足时回退）'
                          : '选择固定相机配准矩阵（必选）'
                      "
                      class="mb-3"
                    >
                      <div class="matrix-select-row">
                        <a-select
                          v-model:value="smartForm.warpMatrixId"
                          :allow-clear="smartForm.alignmentMode === 'per_image'"
                          placeholder="选择已计算的相机配准矩阵"
                          style="flex: 1"
                        >
                          <a-select-option
                            v-for="m in alignmentStore.sortedWarpMatrices"
                            :key="m.id"
                            :value="m.id"
                          >
                            {{ m.camera_serial || '未知序列号' }} · {{ (m.alignment_method || 'sift').toUpperCase() }}
                            <a-tag v-if="m.is_active" color="green" size="small" class="ml-2">
                              默认矩阵
                            </a-tag>
                          </a-select-option>
                        </a-select>

                        <a-button
                          v-if="smartForm.alignmentMode === 'fixed' && alignmentStore.sortedWarpMatrices.length === 0"
                          @click="switchTab('alignment')"
                        >
                          去计算矩阵 →
                        </a-button>
                      </div>
                    </a-form-item>
                  </a-col>
                </a-row>

                <div class="align-checkbox-strip">
                  <a-checkbox v-model:checked="smartForm.sortByWavelength">
                    按中心波长升序重排通道 (Blue → Green → Red → RedEdge → NIR)
                  </a-checkbox>
                  <a-checkbox v-model:checked="smartForm.generateRgbPreview">
                    生成真彩色 RGB 快视图 (_rgb.jpg)
                  </a-checkbox>
                  <a-checkbox v-model:checked="smartForm.generateNdvi">
                    生成单景 NDVI 快视图 (_ndvi.jpg)
                  </a-checkbox>
                </div>
              </a-form>
            </div>
          </a-card>
        </a-col>

        <!-- Right 9 Cols: Output Destination Summary & Launch Pad -->
        <a-col :xs="24" :xl="9">
          <a-card title="流水线归档路径与执行摘要" class="launch-summary-card">
            <div class="summary-block">
              <div class="sum-label">所属监测项目</div>
              <div class="sum-value">
                <span v-if="projectStore.activeProject" class="prj-highlight">
                  {{ projectStore.activeProject.name }}
                </span>
                <span v-else style="color: #6b7f74">未绑定项目（需指定输出文件夹）</span>
              </div>
            </div>

            <div class="summary-block">
              <div class="sum-label">执行工序链路</div>
              <div class="sum-tags">
                <a-tag v-if="smartForm.enableCalibration" color="cyan">
                  工序 A：反射率辐射定标 + 镜头去畸变
                </a-tag>
                <a-tag v-if="smartForm.enableAlignment" color="green">
                  工序 B：{{ smartForm.alignmentMode === 'per_image' ? `自适应 ${smartForm.alignmentMethod.toUpperCase()} 配准` : '固定矩阵配准' }}
                </a-tag>
                <a-tag color="purple">工序 C：自动扫描并注册成果数据集</a-tag>
              </div>
            </div>

            <div class="summary-block">
              <div class="sum-label-row">
                <span class="sum-label">最终成果输出目录</span>
                <a-space :size="4">
                  <a-button
                    v-if="smartForm.customOutputDir && projectStore.activeProject"
                    type="link"
                    size="small"
                    @click="smartForm.customOutputDir = ''"
                  >
                    恢复项目托管路径
                  </a-button>
                  <a-button type="link" size="small" @click="pickSmartCustomOutput">
                    自定义目录...
                  </a-button>
                </a-space>
              </div>
              <code class="output-path-box">{{ resolvedFinalOutputDir || '请先选择输入源或指定输出目录' }}</code>
              <div
                v-if="smartForm.enableCalibration && smartForm.enableAlignment && resolvedIntermediateCalDir"
                class="intermediate-path-hint"
              >
                中间定标缓存目录：<code>{{ resolvedIntermediateCalDir }}</code>
              </div>
            </div>

            <a-divider style="margin: 14px 0" />

            <ul class="pipeline-guarantees">
              <li>保留相机原始 EXIF GPS 经纬度与拍摄时间戳，支持后续自动落入地块多边形</li>
              <li>输出标准 5 波段浮点反射率 TIFF，可直接用于 NDVI / NDRE / LCI 与长势反演</li>
              <li>流水线完成后自动建立与源数据集的谱系溯源关系</li>
            </ul>

            <a-button
              type="primary"
              size="large"
              block
              class="mt-3"
              :loading="pipelineRun.running"
              :disabled="!canStartSmartPipeline"
              @click="runSmartPipeline"
            >
              <template #icon><ThunderboltOutlined /></template>
              启动全自动预处理流水线
            </a-button>
          </a-card>
        </a-col>
      </a-row>
    </div>

    <!-- ================= TAB 3: RADIOMETRIC CALIBRATION WORKBENCH ================= -->
    <div v-else-if="activeTab === 'calibration'" class="pipe-tab-pane">
      <div class="workbench-context-bar mb-3">
        <div class="wcb-left">
          <SafetyCertificateOutlined class="wcb-icon" />
          <div>
            <div class="wcb-title">
              漫反射定标板检测与反射率参数库
              <a-tag v-if="calibrationStore.activeRecord" color="green" class="ml-2">
                当前默认参数：{{ calibrationStore.activeRecord.serial }}
              </a-tag>
              <a-tag v-else color="default" class="ml-2">暂未设置默认定标记录</a-tag>
            </div>
            <div class="wcb-sub">
              支持从 5 波段定标板 TIF 自动识别二维码与面板辐照度，保存后可在「一键预处理流水线」直接选用。
            </div>
          </div>
        </div>
        <a-button type="primary" ghost @click="switchTab('smart')">
          使用当前定标参数前往一键流水线 <ArrowRightOutlined />
        </a-button>
      </div>

      <div class="embedded-workbench-box">
        <CalibrationView />
      </div>
    </div>

    <!-- ================= TAB 4: BAND ALIGNMENT WORKBENCH ================= -->
    <div v-else-if="activeTab === 'alignment'" class="pipe-tab-pane">
      <div class="workbench-context-bar mb-3">
        <div class="wcb-left">
          <BlockOutlined class="wcb-icon" />
          <div>
            <div class="wcb-title">
              五通道相机配准矩阵计算与单景精调预览
              <a-tag color="blue" class="ml-2">
                已保存矩阵：{{ alignmentStore.sortedWarpMatrices.length }} 组
              </a-tag>
            </div>
            <div class="wcb-sub">
              需要固定高度批量快速配准或验证单景特征匹配质量时，可在此预计算相机专属仿射/透视变换矩阵。
            </div>
          </div>
        </div>
        <a-button type="primary" ghost @click="switchTab('smart')">
          返回一键预处理流水线 <ArrowRightOutlined />
        </a-button>
      </div>

      <div class="embedded-workbench-box">
        <AlignmentView />
      </div>
    </div>

    <!-- ================= MODAL: IMPORT / MOUNT DATASET ================= -->
    <a-modal
      v-model:open="importModalVisible"
      title="导入 / 无损挂载项目数据集"
      width="680px"
      ok-text="确认登记入库"
      cancel-text="取消"
      :confirm-loading="creatingDataset"
      @ok="handleConfirmImportDataset"
    >
      <a-form layout="vertical">
        <a-form-item label="数据存储与接入方式" required>
          <a-radio-group
            v-model:value="importForm.mountKind"
            class="mount-radio-stack"
            @change="handleMountKindChange"
          >
            <a-radio value="external_dir">
              <strong>外部目录无损挂载</strong>（推荐：不复制大体积 TIF，直接扫描建立项目索引）
            </a-radio>
            <a-radio value="external_file">
              <strong>挂载单幅 5 波段 / 正射 GeoTIFF 文件</strong>（适用于无人机拼接后的全区正射图）
            </a-radio>
            <a-radio value="managed_empty" :disabled="!projectStore.activeProject">
              <strong>在当前项目空间新建托管空目录</strong>
              <span v-if="!projectStore.activeProject" style="color: #9ca3af">
                （需先激活监测项目）
              </span>
            </a-radio>
          </a-radio-group>
        </a-form-item>

        <!-- Path Picker for External Mount -->
        <a-form-item
          v-if="importForm.mountKind !== 'managed_empty'"
          :label="importForm.mountKind === 'external_file' ? '选择 5 波段 / 正射 GeoTIFF 文件' : '选择本地影像文件夹'"
          required
        >
          <a-input-group compact>
            <a-input
              v-model:value="importForm.selectedPath"
              readonly
              :placeholder="
                importForm.mountKind === 'external_file'
                  ? '点击右侧按钮选择 .tif / .tiff 文件'
                  : '点击右侧按钮选择包含多光谱影像的文件夹'
              "
              style="width: calc(100% - 116px)"
            />
            <a-button
              type="primary"
              ghost
              style="width: 116px"
              :loading="scanningImportPath"
              @click="handlePickImportPath"
            >
              {{ importForm.mountKind === 'external_file' ? '选择文件...' : '选择目录...' }}
            </a-button>
          </a-input-group>
        </a-form-item>

        <!-- Crisp Real-Time Scan Summary Card -->
        <div v-if="importScanSummary" class="scan-summary-card mb-3">
          <div class="ssc-header">
            <span class="ssc-title">实时影像头信息扫描摘要 (TIFF / EXIF / GeoTIFF)</span>
            <a-tag color="green" class="m-0">扫描成功</a-tag>
          </div>
          <div class="ssc-grid">
            <div class="ssc-item">
              <span class="k">5波段原始拍摄组</span>
              <span class="v">{{ importScanSummary.rawCaptureCount }} 组</span>
            </div>
            <div class="ssc-item">
              <span class="k">5波段合成/成果TIF</span>
              <span class="v">{{ importScanSummary.stackedTifCount }} 幅</span>
            </div>
            <div class="ssc-item">
              <span class="k">总计数据体积</span>
              <span class="v">{{ formatBytes(importScanSummary.totalBytes) }}</span>
            </div>
            <div class="ssc-item">
              <span class="k">自动识别拍摄日</span>
              <span class="v">{{ importScanSummary.acquisitionDate || '--' }}</span>
            </div>
          </div>
          <div class="ssc-tags">
            <a-tag :color="importScanSummary.hasGpsExif ? 'blue' : 'default'">
              {{ importScanSummary.hasGpsExif ? '✓ 含 EXIF GPS 经纬度标签' : '未检出 EXIF GPS' }}
            </a-tag>
            <a-tag :color="importScanSummary.hasGeoReference ? 'purple' : 'default'">
              {{ importScanSummary.hasGeoReference ? '✓ 含 GeoTIFF 空间地理参考' : '普通像素坐标 TIFF' }}
            </a-tag>
          </div>
        </div>

        <a-row :gutter="12">
          <a-col :span="14">
            <a-form-item label="数据集名称" required>
              <a-input
                v-model:value="importForm.name"
                placeholder="例如：2026-05-15_试验田拔节期原始航拍"
              />
            </a-form-item>
          </a-col>
          <a-col :span="10">
            <a-form-item label="数据集类型" required>
              <a-select v-model:value="importForm.type">
                <a-select-option value="raw">原始影像集 (Raw 5-Band)</a-select-option>
                <a-select-option value="calibrated">辐射定标集 (Calibrated)</a-select-option>
                <a-select-option value="aligned">配准成果集 (Aligned)</a-select-option>
                <a-select-option value="orthomosaic">正射影像图 (Orthomosaic)</a-select-option>
              </a-select>
            </a-form-item>
          </a-col>
        </a-row>

        <a-row :gutter="12">
          <a-col :span="8">
            <a-form-item label="采集日期 (YYYY-MM-DD)">
              <a-input v-model:value="importForm.acquisitionDate" type="date" />
            </a-form-item>
          </a-col>
          <a-col :span="8">
            <a-form-item label="作物生育期">
              <a-select v-model:value="importForm.growthStage" allow-clear placeholder="选择生育期">
                <a-select-option
                  v-for="st in GROWTH_STAGE_OPTIONS"
                  :key="st.value"
                  :value="st.value"
                >
                  {{ st.label }}
                </a-select-option>
              </a-select>
            </a-form-item>
          </a-col>
          <a-col :span="8">
            <a-form-item label="关联地块（可选）">
              <a-select v-model:value="importForm.fieldId" allow-clear placeholder="自动空间匹配">
                <a-select-option
                  v-for="f in scopedFields"
                  :key="f.id"
                  :value="f.id"
                >
                  {{ f.fieldNumber ? `${f.fieldNumber} · ` : '' }}{{ f.name }}
                </a-select-option>
              </a-select>
            </a-form-item>
          </a-col>
        </a-row>

        <a-form-item label="数据集备注" class="mb-0">
          <a-textarea
            v-model:value="importForm.notes"
            :rows="2"
            placeholder="可选：记录航高、光照天气、拼接软件或试验小区说明..."
          />
        </a-form-item>
      </a-form>
    </a-modal>

    <!-- ================= MODAL: EDIT DATASET METADATA ================= -->
    <a-modal
      v-model:open="editModalVisible"
      title="编辑数据集归属与农情元数据"
      ok-text="保存修改"
      cancel-text="取消"
      :confirm-loading="updatingDataset"
      @ok="handleSaveDatasetEdit"
    >
      <a-form layout="vertical">
        <a-form-item label="数据集名称" required>
          <a-input v-model:value="editForm.name" />
        </a-form-item>

        <a-row :gutter="12">
          <a-col :span="12">
            <a-form-item label="数据集类型">
              <a-select v-model:value="editForm.type">
                <a-select-option value="raw">原始影像集 (Raw)</a-select-option>
                <a-select-option value="calibrated">辐射定标集 (Calibrated)</a-select-option>
                <a-select-option value="aligned">配准成果集 (Aligned)</a-select-option>
                <a-select-option value="orthomosaic">正射影像图 (Orthomosaic)</a-select-option>
              </a-select>
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="采集日期">
              <a-input v-model:value="editForm.acquisitionDate" type="date" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-row :gutter="12">
          <a-col :span="12">
            <a-form-item label="作物生育期">
              <a-select v-model:value="editForm.growthStage" allow-clear placeholder="未标注">
                <a-select-option
                  v-for="st in GROWTH_STAGE_OPTIONS"
                  :key="st.value"
                  :value="st.value"
                >
                  {{ st.label }}
                </a-select-option>
              </a-select>
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="关联地块">
              <a-select v-model:value="editForm.fieldId" allow-clear placeholder="自动空间匹配">
                <a-select-option
                  v-for="f in scopedFields"
                  :key="f.id"
                  :value="f.id"
                >
                  {{ f.fieldNumber ? `${f.fieldNumber} · ` : '' }}{{ f.name }}
                </a-select-option>
              </a-select>
            </a-form-item>
          </a-col>
        </a-row>

        <a-form-item label="备注" class="mb-0">
          <a-textarea v-model:value="editForm.notes" :rows="2" />
        </a-form-item>
      </a-form>
    </a-modal>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import {
  ApartmentOutlined,
  DatabaseOutlined,
  ThunderboltOutlined,
  ExperimentOutlined,
  BlockOutlined,
  SearchOutlined,
  FolderAddOutlined,
  FolderOpenOutlined,
  BranchesOutlined,
  CopyOutlined,
  ArrowRightOutlined,
  ReloadOutlined,
  EditOutlined,
  DeleteOutlined,
  CheckCircleOutlined,
  StopOutlined,
  SafetyCertificateOutlined
} from '@ant-design/icons-vue'

import {
  useProjectStore,
  GROWTH_STAGE_OPTIONS,
  DATASET_TYPE_META
} from '../stores/project'
import { useCalibrationStore } from '../stores/calibration'
import { useAlignmentStore } from '../stores/alignment'
import { useAnalysisStore } from '../stores/analysis'

import CalibrationView from './CalibrationView.vue'
import AlignmentView from './AlignmentView.vue'

const VALID_TABS = ['datasets', 'smart', 'calibration', 'alignment']

const route = useRoute()
const router = useRouter()
const projectStore = useProjectStore()
const calibrationStore = useCalibrationStore()
const alignmentStore = useAlignmentStore()
const analysisStore = useAnalysisStore()

const todayStr = new Date().toISOString().slice(0, 10)

// Tab State
const activeTab = ref('datasets')

// Tab 1: Dataset Library Filter & Modals State
const filterCategory = ref('all') // 'all' | 'raw' | 'calibrated' | 'aligned'
const searchKeyword = ref('')
const filterFieldId = ref(undefined)
const rescanningId = ref(null)

const importModalVisible = ref(false)
const scanningImportPath = ref(false)
const creatingDataset = ref(false)
const importScanSummary = ref(null)
const importForm = reactive({
  mountKind: 'external_dir', // 'external_dir' | 'external_file' | 'managed_empty'
  selectedPath: '',
  name: '',
  type: 'raw',
  acquisitionDate: todayStr,
  growthStage: undefined,
  fieldId: undefined,
  notes: ''
})

const editModalVisible = ref(false)
const updatingDataset = ref(false)
const editingDatasetId = ref(null)
const editForm = reactive({
  name: '',
  type: 'raw',
  acquisitionDate: '',
  growthStage: undefined,
  fieldId: undefined,
  notes: ''
})

// Tab 2: Smart One-Click Pipeline State
const startingPython = ref(false)
const customInputScan = ref(null)
const completedDataset = ref(null)

const smartForm = reactive({
  sourceMode: 'dataset', // 'dataset' | 'custom'
  sourceDatasetId: undefined,
  customInputDir: '',
  customOutputDir: '',
  outputDatasetName: '',
  acquisitionDate: todayStr,
  growthStage: undefined,
  fieldId: undefined,
  enableCalibration: true,
  calibrationId: undefined,
  useDls: true,
  enableAlignment: true,
  alignmentMode: 'per_image', // 'per_image' | 'fixed'
  alignmentMethod: 'sift', // 'sift' | 'opencv'
  warpMatrixId: undefined,
  sortByWavelength: true,
  generateRgbPreview: true,
  generateNdvi: false
})

const pipelineRun = reactive({
  running: false,
  status: 'idle', // 'idle' | 'running' | 'completed' | 'failed' | 'cancelled'
  stageLabel: '',
  processedCaptures: 0,
  totalCaptures: 0,
  currentCapture: '',
  overallPercent: 0,
  errorMessage: ''
})

let isUnmounted = false
let cancelRequested = false
let activeRunningJob = null // { kind: 'batch' | 'alignment', jobId: string }

// Computed Properties
const scopedFields = computed(() => {
  const pid = projectStore.activeProjectId
  if (!pid) return analysisStore.fields
  return analysisStore.fields.filter(f => !f.projectId || f.projectId === pid)
})

const counts = computed(() => {
  const list = projectStore.currentProjectDatasets
  return {
    all: list.length,
    raw: list.filter(d => d.type === 'raw').length,
    calibrated: list.filter(d => d.type === 'calibrated').length,
    aligned: list.filter(d => d.type === 'aligned' || d.type === 'orthomosaic').length
  }
})

const filteredDatasets = computed(() => {
  const kw = searchKeyword.value.trim().toLowerCase()
  return projectStore.currentProjectDatasets.filter(ds => {
    if (filterCategory.value === 'raw' && ds.type !== 'raw') return false
    if (filterCategory.value === 'calibrated' && ds.type !== 'calibrated') return false
    if (filterCategory.value === 'aligned' && !['aligned', 'orthomosaic'].includes(ds.type)) {
      return false
    }
    if (filterFieldId.value && Number(ds.fieldId) !== Number(filterFieldId.value)) {
      return false
    }
    if (kw) {
      const hay = `${ds.name || ''} ${ds.directoryPath || ''} ${ds.growthStage || ''} ${ds.notes || ''}`.toLowerCase()
      if (!hay.includes(kw)) return false
    }
    return true
  })
})

const preprocessCandidateDatasets = computed(() => {
  return [...projectStore.currentProjectDatasets].sort((a, b) => {
    const order = { raw: 0, calibrated: 1, aligned: 2, orthomosaic: 3 }
    return (order[a.type] ?? 9) - (order[b.type] ?? 9)
  })
})

const selectedSourceDataset = computed(() =>
  projectStore.datasets.find(d => d.id === smartForm.sourceDatasetId) || null
)

const isPythonHealthy = computed(
  () =>
    Boolean(calibrationStore.pythonServiceStatus?.isHealthy) ||
    Boolean(alignmentStore.pythonServiceStatus?.isHealthy) ||
    Boolean(analysisStore.pythonServiceStatus?.isHealthy)
)

const baseOutputSlug = computed(() => {
  const rawName =
    smartForm.outputDatasetName.trim() ||
    selectedSourceDataset.value?.name ||
    getPathBaseName(smartForm.customInputDir) ||
    `batch_${todayStr}`
  return sanitizeFolderSlug(rawName.replace(/_(aligned|calibrated|cal)$/i, ''))
})

const resolvedIntermediateCalDir = computed(() => {
  if (!smartForm.enableCalibration || !smartForm.enableAlignment) return ''
  const wsDir = projectStore.activeProject?.workspaceDir
  if (wsDir) {
    return joinLocalPath(wsDir, 'calibrated', `${baseOutputSlug.value}_cal`)
  }
  if (smartForm.customOutputDir) {
    const parent = getPathParent(smartForm.customOutputDir)
    return joinLocalPath(parent, `${baseOutputSlug.value}_cal_temp`)
  }
  if (smartForm.sourceMode === 'custom' && smartForm.customInputDir) {
    const parent = getPathParent(smartForm.customInputDir)
    return joinLocalPath(parent, `${baseOutputSlug.value}_cal_temp`)
  }
  return ''
})

const resolvedFinalOutputDir = computed(() => {
  if (smartForm.customOutputDir) {
    return smartForm.customOutputDir
  }
  const wsDir = projectStore.activeProject?.workspaceDir
  if (wsDir) {
    if (smartForm.enableAlignment) {
      return joinLocalPath(wsDir, 'aligned', `${baseOutputSlug.value}_aligned`)
    }
    return joinLocalPath(wsDir, 'calibrated', `${baseOutputSlug.value}_cal`)
  }
  const fallbackInput =
    smartForm.sourceMode === 'dataset'
      ? selectedSourceDataset.value?.directoryPath
      : smartForm.customInputDir
  if (fallbackInput) {
    const parent = getPathParent(fallbackInput)
    const suffix = smartForm.enableAlignment ? 'aligned' : 'calibrated'
    return joinLocalPath(parent, `${baseOutputSlug.value}_${suffix}`)
  }
  return ''
})

const canStartSmartPipeline = computed(() => {
  if (pipelineRun.running) return false
  if (!smartForm.enableCalibration && !smartForm.enableAlignment) return false
  const hasInput =
    smartForm.sourceMode === 'dataset'
      ? Boolean(selectedSourceDataset.value?.directoryPath)
      : Boolean(smartForm.customInputDir)
  if (!hasInput) return false
  if (!resolvedFinalOutputDir.value) return false
  if (
    smartForm.enableAlignment &&
    smartForm.alignmentMode === 'fixed' &&
    !smartForm.warpMatrixId
  ) {
    return false
  }
  return true
})

// Lifecycle & Watchers
onMounted(async () => {
  await Promise.all([
    projectStore.loadProjects(),
    projectStore.loadDatasets(),
    analysisStore.loadFields(),
    calibrationStore.loadRecords(),
    alignmentStore.loadWarpMatrices(),
    alignmentStore.loadJobHistory(),
    checkAllPythonStatuses()
  ])

  // Default active calibration & active warp matrix
  if (calibrationStore.activeRecord && !smartForm.calibrationId) {
    smartForm.calibrationId = calibrationStore.activeRecord.id
  }
  const activeMatrix = alignmentStore.sortedWarpMatrices.find(m => m.is_active)
  if (activeMatrix && !smartForm.warpMatrixId) {
    smartForm.warpMatrixId = activeMatrix.id
  }

  // Handle cross-module workflow intent or route query
  const consumed = applyWorkflowIntentIfPresent()
  if (!consumed) {
    const qTab = typeof route.query.tab === 'string' ? route.query.tab : ''
    if (VALID_TABS.includes(qTab)) {
      activeTab.value = qTab
    }
    if (route.query.datasetId) {
      const dsId = Number(route.query.datasetId) || route.query.datasetId
      const targetDs = projectStore.datasets.find(d => String(d.id) === String(dsId))
      if (targetDs) {
        smartForm.sourceMode = 'dataset'
        smartForm.sourceDatasetId = targetDs.id
        handleSelectSourceDataset(targetDs.id)
      }
    } else if (projectStore.rawDatasets.length > 0 && !smartForm.sourceDatasetId) {
      smartForm.sourceDatasetId = projectStore.rawDatasets[0].id
      handleSelectSourceDataset(smartForm.sourceDatasetId)
    }
  }

  syncRouteTabQuery(activeTab.value)
})

onUnmounted(() => {
  isUnmounted = true
})

watch(
  () => projectStore.workflowIntent,
  (intent) => {
    if (intent?.target === 'pipeline') {
      applyWorkflowIntentIfPresent()
    }
  }
)

watch(
  () => route.query.tab,
  (qTab) => {
    if (typeof qTab === 'string' && VALID_TABS.includes(qTab) && qTab !== activeTab.value) {
      activeTab.value = qTab
    }
  }
)

watch(
  () => calibrationStore.activeRecord,
  (rec) => {
    if (rec && !smartForm.calibrationId) {
      smartForm.calibrationId = rec.id
    }
  }
)

function applyWorkflowIntentIfPresent() {
  const intent = projectStore.consumeWorkflowIntent('pipeline')
  if (!intent) return false

  if (intent.tab && VALID_TABS.includes(intent.tab)) {
    activeTab.value = intent.tab
    syncRouteTabQuery(intent.tab)
  }
  if (intent.datasetId) {
    const match = projectStore.datasets.find(d => String(d.id) === String(intent.datasetId))
    if (match) {
      smartForm.sourceMode = 'dataset'
      smartForm.sourceDatasetId = match.id
      handleSelectSourceDataset(match.id)
    }
  }
  return true
}

function syncRouteTabQuery(tab) {
  if (route.query.tab === tab) return
  router.replace({ path: route.path, query: { ...route.query, tab } }).catch(() => {})
}

function switchTab(tab) {
  if (!VALID_TABS.includes(tab) || tab === activeTab.value) return
  activeTab.value = tab
  syncRouteTabQuery(tab)
  if (tab === 'smart') {
    calibrationStore.loadRecords()
    alignmentStore.loadWarpMatrices()
    checkAllPythonStatuses()
  }
}

async function checkAllPythonStatuses() {
  await Promise.all([
    analysisStore.checkPythonService(),
    calibrationStore.checkPythonService(),
    alignmentStore.checkPythonService()
  ])
}

async function ensurePythonEngineReady(manualToast = false) {
  const current = await analysisStore.checkPythonService()
  if (current?.isHealthy) return true

  startingPython.value = true
  try {
    const ok = await analysisStore.startPythonService()
    await checkAllPythonStatuses()
    if (ok && manualToast) {
      message.success('Python 遥感计算引擎已成功启动')
    } else if (!ok && manualToast) {
      message.error('Python 引擎启动失败，请检查环境配置')
    }
    return ok
  } finally {
    startingPython.value = false
  }
}

// ================= Tab 1: Dataset Management Actions =================
function getDatasetTypeMeta(type) {
  return DATASET_TYPE_META[type] || { label: type || '数据集', color: 'default' }
}

function getDatasetName(id) {
  const found = projectStore.datasets.find(d => String(d.id) === String(id))
  return found ? found.name : `数据集 #${id}`
}

function getFieldLabel(fieldId) {
  if (!fieldId) return '自动空间匹配'
  const f = analysisStore.fields.find(item => Number(item.id) === Number(fieldId))
  if (!f) return '自动空间匹配'
  return f.fieldNumber ? `${f.fieldNumber} · ${f.name}` : f.name
}

function openImportModal() {
  importForm.mountKind = 'external_dir'
  importForm.selectedPath = ''
  importForm.name = ''
  importForm.type = 'raw'
  importForm.acquisitionDate = todayStr
  importForm.growthStage = undefined
  importForm.fieldId = undefined
  importForm.notes = ''
  importScanSummary.value = null
  importModalVisible.value = true
}

function handleMountKindChange() {
  importForm.selectedPath = ''
  importScanSummary.value = null
  if (importForm.mountKind === 'external_file') {
    importForm.type = 'orthomosaic'
  } else {
    importForm.type = 'raw'
  }
}

async function handlePickImportPath() {
  let targetPath = ''
  if (importForm.mountKind === 'external_file') {
    const res = await window.electronAPI.dataset.selectFile('选择 5 波段或正射 GeoTIFF 文件')
    if (res?.canceled || !res?.success) return
    targetPath = res.filePath
  } else {
    const res = await window.electronAPI.dataset.selectDirectory('选择多光谱影像数据目录')
    if (res?.canceled || !res?.success) return
    targetPath = res.directory
  }

  importForm.selectedPath = targetPath
  scanningImportPath.value = true
  try {
    const scanRes = await projectStore.scanPath(targetPath)
    if (scanRes?.success && scanRes.scan) {
      const sc = scanRes.scan
      importScanSummary.value = sc
      importForm.type = sc.suggestedType || 'raw'
      if (sc.acquisitionDate) {
        importForm.acquisitionDate = sc.acquisitionDate
      }
      const baseName = getPathBaseName(targetPath).replace(/\.(tif|tiff)$/i, '')
      if (!importForm.name) {
        importForm.name = baseName
      }
    } else {
      importScanSummary.value = null
      message.warning(scanRes?.error || '未能解析该路径下的 TIFF 影像')
    }
  } finally {
    scanningImportPath.value = false
  }
}

async function handleConfirmImportDataset() {
  const cleanName = importForm.name.trim()
  if (!cleanName) {
    message.warning('请输入数据集名称')
    return
  }

  if (importForm.mountKind !== 'managed_empty' && !importForm.selectedPath) {
    message.warning('请先选择本地文件夹或 GeoTIFF 文件路径')
    return
  }

  creatingDataset.value = true
  try {
    const isManaged = importForm.mountKind === 'managed_empty'
    const payload = {
      projectId: projectStore.activeProjectId,
      fieldId: importForm.fieldId ?? null,
      name: cleanName,
      folderName: cleanName,
      type: importForm.type,
      storageMode: isManaged ? 'managed' : 'external',
      directoryPath: isManaged
        ? ''
        : importScanSummary.value?.directoryPath || importForm.selectedPath,
      targetPath: isManaged ? '' : importForm.selectedPath,
      acquisitionDate: importForm.acquisitionDate || todayStr,
      growthStage: importForm.growthStage || '',
      notes: importForm.notes.trim()
    }

    const res = await projectStore.createDataset(payload)
    if (res?.success) {
      message.success(`数据集「${res.dataset.name}」已成功登记入库`)
      importModalVisible.value = false
    } else {
      message.error(res?.error || '创建数据集失败')
    }
  } finally {
    creatingDataset.value = false
  }
}

function openEditModal(ds) {
  editingDatasetId.value = ds.id
  editForm.name = ds.name || ''
  editForm.type = ds.type || 'raw'
  editForm.acquisitionDate = ds.acquisitionDate || ''
  editForm.growthStage = ds.growthStage || undefined
  editForm.fieldId = ds.fieldId ?? undefined
  editForm.notes = ds.notes || ''
  editModalVisible.value = true
}

async function handleSaveDatasetEdit() {
  if (!editingDatasetId.value || !editForm.name.trim()) {
    message.warning('数据集名称不能为空')
    return
  }
  updatingDataset.value = true
  try {
    const res = await projectStore.updateDataset(editingDatasetId.value, {
      name: editForm.name.trim(),
      type: editForm.type,
      acquisitionDate: editForm.acquisitionDate || '',
      growthStage: editForm.growthStage || '',
      fieldId: editForm.fieldId ?? null,
      notes: editForm.notes.trim()
    })
    if (res?.success) {
      message.success('数据集归属信息已更新')
      editModalVisible.value = false
    } else {
      message.error(res?.error || '更新失败')
    }
  } finally {
    updatingDataset.value = false
  }
}

async function handleRescanDataset(ds) {
  rescanningId.value = ds.id
  try {
    const res = await projectStore.rescanDataset(ds.id)
    if (res?.success) {
      message.success(`重新扫描完成：共 ${res.dataset.captureCount || res.dataset.totalTifFiles || 0} 组影像`)
    } else {
      message.error(res?.error || '扫描失败')
    }
  } finally {
    rescanningId.value = null
  }
}

async function handleDeleteDataset(ds) {
  const res = await projectStore.deleteDataset(ds.id)
  if (res?.success) {
    message.success('已从项目资产库移除该数据集索引')
  } else {
    message.error(res?.error || '移除失败')
  }
}

async function openLocalPath(targetPath) {
  if (!targetPath) return
  const res = await window.electronAPI?.app?.openPath?.(targetPath)
  if (res && !res.success && res.error) {
    message.warning(`无法打开路径：${res.error}`)
  }
}

async function copyPathText(text) {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    message.success('目录路径已复制到剪贴板')
  } catch {
    message.info(text)
  }
}

function launchSmartFromDataset(ds, { cal = true, align = true } = {}) {
  completedDataset.value = null
  smartForm.sourceMode = 'dataset'
  smartForm.sourceDatasetId = ds.id
  handleSelectSourceDataset(ds.id)
  smartForm.enableCalibration = cal
  smartForm.enableAlignment = align
  refreshAutoOutputName()
  switchTab('smart')
}

function handoffDatasetToAnalysis(ds) {
  projectStore.setWorkflowIntent({
    target: 'analysis',
    subView: 'spectral',
    datasetId: ds.id
  })
  router.push('/analysis')
}

// ================= Tab 2: Smart Pipeline Orchestrator =================
function handleSelectSourceDataset(dsId) {
  const ds = projectStore.datasets.find(d => d.id === dsId)
  if (!ds) return

  smartForm.acquisitionDate = ds.acquisitionDate || todayStr
  smartForm.growthStage = ds.growthStage || undefined
  smartForm.fieldId = ds.fieldId ?? undefined
  smartForm.enableCalibration = ds.type === 'raw'
  smartForm.enableAlignment = true
  smartForm.customOutputDir = ''
  refreshAutoOutputName()
}

function refreshAutoOutputName() {
  const srcBase =
    smartForm.sourceMode === 'dataset'
      ? (selectedSourceDataset.value?.name || '').replace(/_(raw|calibrated|cal|aligned)$/i, '')
      : getPathBaseName(smartForm.customInputDir)
  if (!srcBase) return
  const suffix = smartForm.enableAlignment ? '配准成果' : '定标成果'
  smartForm.outputDatasetName = `${srcBase}_${suffix}`
}

async function pickSmartCustomInput() {
  const res = await window.electronAPI.dataset.selectDirectory('选择待处理多光谱影像目录')
  if (res?.canceled || !res?.success) return
  smartForm.customInputDir = res.directory
  const scanRes = await projectStore.scanPath(res.directory)
  if (scanRes?.success && scanRes.scan) {
    customInputScan.value = scanRes.scan
    smartForm.acquisitionDate = scanRes.scan.acquisitionDate || todayStr
    smartForm.enableCalibration = scanRes.scan.rawCaptureCount > 0
  } else {
    customInputScan.value = null
  }
  refreshAutoOutputName()
}

async function pickSmartCustomOutput() {
  const res = await window.electronAPI.alignment.selectOutputDirectory()
  if (res?.success && res.directory) {
    smartForm.customOutputDir = res.directory
  }
}

function resolveCaptureDirectories(baseDir, sampleItems) {
  if (Array.isArray(sampleItems) && sampleItems.length > 0) {
    const dirSet = new Set()
    for (const item of sampleItems) {
      if (item?.primaryPath) {
        const parent = getPathParent(item.primaryPath)
        if (parent) dirSet.add(parent)
      }
    }
    if (dirSet.size > 0) {
      return Array.from(dirSet)
    }
  }
  return [baseDir]
}

function buildCalibrationPayload(inputDir, outputDir) {
  const selectedCal = calibrationStore.records.find(r => r.id === smartForm.calibrationId)
  let panelReflectances
  if (selectedCal?.band_reflectances && typeof selectedCal.band_reflectances === 'object') {
    panelReflectances = Object.keys(selectedCal.band_reflectances)
      .sort((a, b) => Number(a) - Number(b))
      .map(k => selectedCal.band_reflectances[k])
  }
  const panelIrradiance =
    Array.isArray(selectedCal?.panel_irradiance) && selectedCal.panel_irradiance.length >= 5
      ? Array.from(selectedCal.panel_irradiance)
      : undefined

  return {
    inputDirectory: inputDir,
    outputDirectory: outputDir,
    calibrationId: smartForm.calibrationId || null,
    panelReflectances,
    panelIrradiance,
    options: {
      use_dls: smartForm.useDls,
      useDls: smartForm.useDls,
      generate_thumbnails: false,
      generateThumbnails: false,
      generate_rgb_preview: !smartForm.enableAlignment && smartForm.generateRgbPreview,
      generateRgbPreview: !smartForm.enableAlignment && smartForm.generateRgbPreview,
      generate_ndvi: !smartForm.enableAlignment && smartForm.generateNdvi,
      generateNdvi: !smartForm.enableAlignment && smartForm.generateNdvi
    }
  }
}

function pollBatchJobUntilDone(jobId, onProgress) {
  activeRunningJob = { kind: 'batch', jobId }
  return new Promise((resolve, reject) => {
    const timer = setInterval(async () => {
      if (isUnmounted || cancelRequested) {
        clearInterval(timer)
        reject(new Error('流水线已取消'))
        return
      }
      try {
        const st = await window.electronAPI.batch.getStatus(jobId)
        if (!st?.success) {
          clearInterval(timer)
          reject(new Error(st?.error || '获取辐射定标进度失败'))
          return
        }
        onProgress(st)
        if (st.status === 'completed') {
          clearInterval(timer)
          resolve(st)
        } else if (st.status === 'failed' || st.status === 'cancelled') {
          clearInterval(timer)
          reject(new Error(st.error_message || '辐射定标阶段执行失败'))
        }
      } catch (err) {
        clearInterval(timer)
        reject(err)
      }
    }, 800)
  })
}

function pollAlignmentJobUntilDone(jobId, onProgress) {
  activeRunningJob = { kind: 'alignment', jobId }
  return new Promise((resolve, reject) => {
    const timer = setInterval(async () => {
      if (isUnmounted || cancelRequested) {
        clearInterval(timer)
        reject(new Error('流水线已取消'))
        return
      }
      try {
        const st = await window.electronAPI.alignment.getJobStatus(jobId)
        if (!st?.success) {
          clearInterval(timer)
          reject(new Error(st?.error || '获取波段配准进度失败'))
          return
        }
        onProgress(st)
        if (st.status === 'completed') {
          clearInterval(timer)
          resolve(st)
        } else if (st.status === 'failed' || st.status === 'cancelled') {
          clearInterval(timer)
          reject(new Error(st.error_message || '多波段配准阶段执行失败'))
        }
      } catch (err) {
        clearInterval(timer)
        reject(err)
      }
    }, 800)
  })
}

async function runSmartPipeline() {
  if (!canStartSmartPipeline.value) return

  completedDataset.value = null
  cancelRequested = false
  pipelineRun.running = true
  pipelineRun.status = 'running'
  pipelineRun.processedCaptures = 0
  pipelineRun.totalCaptures = 0
  pipelineRun.currentCapture = ''
  pipelineRun.overallPercent = 2
  pipelineRun.errorMessage = ''
  pipelineRun.stageLabel = '正在检查并唤醒 Python 多光谱遥感计算引擎...'

  try {
    const engineOk = await ensurePythonEngineReady(false)
    if (!engineOk) {
      throw new Error('无法启动 Python 多光谱遥感计算服务，请检查运行环境后重试')
    }

    if (projectStore.activeProject) {
      await projectStore.ensureProjectDirs()
    }

    // Resolve input directories (supports camera SD subfolders like 0000SET/000)
    let rawInputDir = ''
    let sampleItems = []
    if (smartForm.sourceMode === 'dataset' && selectedSourceDataset.value) {
      rawInputDir = selectedSourceDataset.value.directoryPath
      sampleItems = selectedSourceDataset.value.sampleItems || []
      if (sampleItems.length === 0) {
        const rescan = await projectStore.rescanDataset(selectedSourceDataset.value.id)
        sampleItems = rescan?.dataset?.sampleItems || []
      }
    } else {
      rawInputDir = smartForm.customInputDir
      const sc = await projectStore.scanPath(rawInputDir)
      sampleItems = sc?.scan?.items || []
    }

    const inputDirs = resolveCaptureDirectories(rawInputDir, sampleItems)
    const finalOutputDir = resolvedFinalOutputDir.value
    const bothStages = smartForm.enableCalibration && smartForm.enableAlignment
    const stageACalDir = bothStages ? resolvedIntermediateCalDir.value : finalOutputDir

    // Stage A: Radiometric Calibration
    if (smartForm.enableCalibration) {
      pipelineRun.stageLabel = bothStages
        ? '阶段 1/2：正在进行辐射定标与镜头畸变校正...'
        : '阶段 1/1：正在进行辐射定标与镜头畸变校正...'

      for (let i = 0; i < inputDirs.length; i += 1) {
        const subInDir = inputDirs[i]
        const calPayload = JSON.parse(
          JSON.stringify(buildCalibrationPayload(subInDir, stageACalDir))
        )
        const startRes = await window.electronAPI.batch.start(calPayload)
        if (!startRes?.success || !startRes.job_id) {
          throw new Error(startRes?.error || '启动辐射定标批处理任务失败')
        }
        pipelineRun.totalCaptures = startRes.total_captures || 0

        await pollBatchJobUntilDone(startRes.job_id, (st) => {
          pipelineRun.processedCaptures = st.processed_captures || 0
          pipelineRun.totalCaptures = st.total_captures || pipelineRun.totalCaptures
          pipelineRun.currentCapture = st.current_capture || ''
          const subPct = ((i + (st.progress || 0) / 100) / inputDirs.length) * 100
          pipelineRun.overallPercent = bothStages ? Math.min(49, subPct * 0.5) : subPct
        })
      }
    }

    // Stage B: Multi-Band Alignment
    if (smartForm.enableAlignment) {
      pipelineRun.stageLabel = bothStages
        ? '阶段 2/2：正在进行多波段特征配准与图层合成...'
        : '阶段 1/1：正在进行多波段特征配准与图层合成...'

      const alignInputDirs = smartForm.enableCalibration ? [stageACalDir] : inputDirs
      const alignOptions = JSON.parse(
        JSON.stringify({
          alignment_mode: smartForm.alignmentMode,
          alignmentMode: smartForm.alignmentMode,
          alignment_method: smartForm.alignmentMethod,
          alignmentMethod: smartForm.alignmentMethod,
          method: smartForm.alignmentMethod,
          sort_by_wavelength: smartForm.sortByWavelength,
          sortByWavelength: smartForm.sortByWavelength,
          generate_rgb_preview: smartForm.generateRgbPreview,
          generateRgbPreview: smartForm.generateRgbPreview,
          generate_ndvi: smartForm.generateNdvi,
          generateNdvi: smartForm.generateNdvi
        })
      )

      for (let i = 0; i < alignInputDirs.length; i += 1) {
        const alignIn = alignInputDirs[i]
        const startAlign = await window.electronAPI.alignment.alignBatch(
          alignIn,
          finalOutputDir,
          smartForm.warpMatrixId || null,
          alignOptions
        )
        if (!startAlign?.success || !startAlign.job_id) {
          throw new Error(startAlign?.error || '启动多波段配准批处理任务失败')
        }
        pipelineRun.totalCaptures = startAlign.total_captures || 0
        pipelineRun.processedCaptures = 0

        await pollAlignmentJobUntilDone(startAlign.job_id, (st) => {
          pipelineRun.processedCaptures = st.processed_captures || 0
          pipelineRun.totalCaptures = st.total_captures || pipelineRun.totalCaptures
          pipelineRun.currentCapture = st.current_capture || ''
          const subPct = ((i + (st.progress || 0) / 100) / alignInputDirs.length) * 100
          pipelineRun.overallPercent = bothStages ? 50 + subPct * 0.48 : subPct * 0.98
        })
      }
      await alignmentStore.loadJobHistory()
    }

    // Stage C: Auto-Register Processed Dataset into Project
    pipelineRun.stageLabel = '正在扫描输出目录并自动注册项目成果数据集...'
    pipelineRun.overallPercent = 99

    const finalName =
      smartForm.outputDatasetName.trim() ||
      `${baseOutputSlug.value}_${smartForm.enableAlignment ? '配准成果' : '定标成果'}`

    const lineageParts = []
    if (smartForm.enableCalibration) lineageParts.push('已完成反射率辐射定标')
    if (smartForm.enableAlignment) {
      lineageParts.push(
        smartForm.alignmentMode === 'per_image'
          ? `已完成逐景自适应 ${smartForm.alignmentMethod.toUpperCase()} 配准`
          : '已完成固定矩阵配准'
      )
    }

    const regRes = await projectStore.createDataset({
      projectId: projectStore.activeProjectId,
      fieldId: smartForm.fieldId ?? null,
      name: finalName,
      type: smartForm.enableAlignment ? 'aligned' : 'calibrated',
      storageMode: projectStore.activeProject ? 'managed' : 'external',
      directoryPath: finalOutputDir,
      targetPath: finalOutputDir,
      acquisitionDate: smartForm.acquisitionDate || todayStr,
      growthStage: smartForm.growthStage || '',
      sourceDatasetId:
        smartForm.sourceMode === 'dataset' ? (smartForm.sourceDatasetId ?? null) : null,
      calibrationId: smartForm.enableCalibration ? (smartForm.calibrationId ?? null) : null,
      warpMatrixId: smartForm.enableAlignment ? (smartForm.warpMatrixId ?? null) : null,
      notes: lineageParts.join(' · ')
    })

    if (!regRes?.success || !regRes.dataset) {
      throw new Error(regRes?.error || '成果文件已生成，但自动登记数据集失败')
    }

    completedDataset.value = regRes.dataset
    pipelineRun.overallPercent = 100
    pipelineRun.status = 'completed'
    message.success(`全自动预处理完成，成果集「${regRes.dataset.name}」已入库！`)
  } catch (err) {
    if (cancelRequested) {
      pipelineRun.status = 'cancelled'
      message.info('已取消当前预处理流水线任务')
    } else {
      pipelineRun.status = 'failed'
      pipelineRun.errorMessage = err.message || '预处理流水线执行异常'
      message.error(pipelineRun.errorMessage)
    }
  } finally {
    pipelineRun.running = false
    activeRunningJob = null
  }
}

async function cancelRunningPipeline() {
  cancelRequested = true
  if (!activeRunningJob) return
  try {
    if (activeRunningJob.kind === 'batch') {
      await window.electronAPI.batch.cancel(activeRunningJob.jobId)
    } else if (activeRunningJob.kind === 'alignment') {
      await window.electronAPI.alignment.cancelJob(activeRunningJob.jobId)
    }
  } catch {
    // ignore
  }
}

// Path & Format Utilities
function sanitizeFolderSlug(input = '') {
  return (
    String(input)
      .trim()
      .replace(/[<>:"/\\|?*]/g, '_')
      .replace(/\s+/g, '_')
      .slice(0, 56) || 'dataset'
  )
}

function getPathBaseName(p = '') {
  const cleaned = String(p).replace(/[\\/]+$/, '')
  const parts = cleaned.split(/[\\/]/)
  return parts[parts.length - 1] || ''
}

function getPathParent(p = '') {
  const cleaned = String(p).replace(/[\\/]+$/, '')
  const sep = cleaned.includes('\\') ? '\\' : '/'
  const idx = Math.max(cleaned.lastIndexOf('\\'), cleaned.lastIndexOf('/'))
  return idx > 0 ? cleaned.slice(0, idx) : cleaned + sep
}

function joinLocalPath(...segments) {
  const valid = segments.filter(Boolean).map(s => String(s))
  if (valid.length === 0) return ''
  const sep = valid[0].includes('\\') ? '\\' : '/'
  return valid
    .map((seg, idx) => (idx === 0 ? seg.replace(/[\\/]+$/, '') : seg.replace(/^[\\/]+|[\\/]+$/g, '')))
    .join(sep)
}

function formatBytes(bytes) {
  const n = Number(bytes) || 0
  if (n <= 0) return '0 MB'
  if (n >= 1024 * 1024 * 1024) return `${(n / 1024 / 1024 / 1024).toFixed(2)} GB`
  if (n >= 1024 * 1024) return `${(n / 1024 / 1024).toFixed(1)} MB`
  return `${(n / 1024).toFixed(0)} KB`
}
</script>

<style scoped>
.pipeline-view {
  padding-bottom: 16px;
}

.m-0 {
  margin: 0 !important;
}

.ml-2 {
  margin-left: 8px;
}

.font-semibold {
  font-weight: 600;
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

/* ================= Tab 1: Dataset Toolbar & Cards ================= */
.ds-toolbar-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  background: var(--agy-surface);
  border: 1px solid var(--agy-border);
  border-radius: var(--agy-radius-md);
  padding: 12px 16px;
  margin-bottom: 16px;
  box-shadow: var(--agy-shadow-sm);
}

.ds-filter-pills {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.ds-cat-pill {
  border: 1px solid var(--agy-border);
  background: var(--agy-surface-subtle);
  color: var(--agy-text-secondary);
  font-size: 12.5px;
  font-weight: 500;
  padding: 5px 12px;
  border-radius: 999px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: all 0.18s ease;
}

.ds-cat-pill span {
  background: rgba(18, 41, 30, 0.07);
  border-radius: 999px;
  padding: 0 6px;
  font-size: 11px;
}

.ds-cat-pill:hover {
  border-color: var(--agy-primary-border);
  color: var(--agy-primary);
}

.ds-cat-pill.active {
  background: var(--agy-primary);
  border-color: var(--agy-primary);
  color: #ffffff;
  font-weight: 600;
}

.ds-cat-pill.active span {
  background: rgba(255, 255, 255, 0.22);
  color: #ffffff;
}

.ds-toolbar-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.ds-empty-panel {
  background: var(--agy-surface);
  border: 1px dashed var(--agy-border-strong);
  border-radius: var(--agy-radius-md);
  padding: 56px 24px;
}

.dataset-card {
  background: var(--agy-surface);
  border: 1px solid var(--agy-border);
  border-radius: var(--agy-radius-md);
  padding: 16px;
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 10px;
  box-shadow: var(--agy-shadow-sm);
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.dataset-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--agy-shadow-md);
  border-color: var(--agy-primary-border);
}

.ds-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.ds-badges-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
}

.storage-badge {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 4px;
}

.storage-badge.managed {
  background: #e9f5ee;
  color: #2d6a4f;
  border: 1px solid #b7e4c7;
}

.storage-badge.external {
  background: #f1f5f9;
  color: #475569;
  border: 1px solid #cbd5e1;
}

.spatial-tag {
  font-size: 10.5px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
}

.spatial-tag.gps {
  background: #eff6ff;
  color: #1d4ed8;
}

.spatial-tag.geo {
  background: #f5f3ff;
  color: #6d28d9;
}

.ds-date-text {
  font-size: 12px;
  color: var(--agy-text-muted);
  font-variant-numeric: tabular-nums;
}

.ds-card-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.ds-card-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--agy-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ds-metrics-box {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  background: var(--agy-surface-subtle);
  border: 1px solid #edf2ef;
  border-radius: 8px;
  padding: 8px 10px;
}

.ds-metric-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.dm-label {
  font-size: 11px;
  color: var(--agy-text-muted);
}

.dm-val {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--agy-text-primary);
}

.truncate-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ds-lineage-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  padding: 5px 10px;
  background: #f3f9f6;
  border: 1px dashed #c2dfd0;
  border-radius: 6px;
  font-size: 12px;
  color: #1b4332;
}

.lineage-chip {
  background: #ffffff;
  border: 1px solid #b7e4c7;
  padding: 0 6px;
  border-radius: 4px;
  font-size: 11px;
  color: var(--agy-primary);
}

.ds-path-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  background: #f7faf8;
  border: 1px solid var(--agy-border);
  border-radius: 6px;
  padding: 4px 8px;
}

.path-icon {
  color: var(--agy-text-muted);
  font-size: 12px;
  flex-shrink: 0;
}

.ds-path-code {
  flex: 1;
  font-size: 11.5px;
  color: var(--agy-text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.icon-mini-btn {
  border: none;
  background: transparent;
  color: var(--agy-text-muted);
  cursor: pointer;
  padding: 2px 4px;
  border-radius: 4px;
}

.icon-mini-btn:hover {
  background: #e9f5ee;
  color: var(--agy-primary);
}

.ds-notes-line {
  font-size: 12px;
  color: var(--agy-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ds-card-footer {
  margin-top: auto;
  padding-top: 10px;
  border-top: 1px solid #edf2ef;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.ds-primary-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.ds-util-actions {
  display: inline-flex;
  align-items: center;
  gap: 2px;
}

/* ================= Tab 2: Smart Pipeline ================= */
.smart-ribbon-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  background: var(--agy-surface);
  border: 1px solid var(--agy-border);
  border-radius: var(--agy-radius-md);
  padding: 12px 18px;
  margin-bottom: 16px;
  box-shadow: var(--agy-shadow-sm);
}

.smart-flow-steps {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.sf-node {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--agy-text-muted);
  font-weight: 500;
}

.sf-node.active {
  color: var(--agy-text-primary);
  font-weight: 600;
}

.sf-idx {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #e5ece8;
  color: var(--agy-text-secondary);
  font-size: 11px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.sf-node.active .sf-idx {
  background: var(--agy-primary);
  color: #fff;
}

.sf-arrow {
  font-size: 11px;
  color: #9cb0a5;
}

.engine-status-box {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.engine-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 500;
  padding: 4px 10px;
  border-radius: 999px;
}

.engine-pill .dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.engine-pill.healthy {
  background: #ecfdf5;
  color: #1b4332;
  border: 1px solid #b7e4c7;
}

.engine-pill.healthy .dot {
  background: #10b981;
}

.engine-pill.standby {
  background: #fffbeb;
  color: #92400e;
  border: 1px solid #fde68a;
}

.engine-pill.standby .dot {
  background: #f59e0b;
}

.pipeline-complete-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
  background: linear-gradient(135deg, #e9f5ee 0%, #f4fbf7 100%);
  border: 1px solid #8fd1ae;
  border-radius: var(--agy-radius-md);
  padding: 14px 18px;
  margin-bottom: 16px;
}

.pcb-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.pcb-icon {
  font-size: 26px;
  color: var(--agy-primary);
}

.pcb-title {
  font-size: 14.5px;
  color: var(--agy-text-primary);
}

.pcb-desc {
  font-size: 12px;
  color: var(--agy-text-secondary);
  margin-top: 3px;
}

.pipeline-progress-card {
  margin-bottom: 16px;
  border-color: var(--agy-primary-border) !important;
}

.pp-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.pp-stage-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--agy-primary);
}

.pp-sub-info {
  font-size: 12px;
  color: var(--agy-text-secondary);
  margin-top: 2px;
}

.step-config-card.muted {
  opacity: 0.78;
}

.step-card-header {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.step-num-badge {
  background: var(--agy-primary-light);
  color: var(--agy-primary);
  border: 1px solid var(--agy-primary-border);
  font-size: 11px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 4px;
}

.switch-hint {
  font-size: 12px;
  color: var(--agy-text-muted);
}

.step-skipped-hint {
  font-size: 12.5px;
  color: var(--agy-text-muted);
  padding: 4px 0;
}

.ds-select-opt {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.opt-sub {
  font-size: 12px;
  color: #7b8e84;
}

.form-helper-note {
  margin-top: 5px;
  font-size: 12px;
  color: var(--agy-text-muted);
}

.field-mini-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--agy-text-secondary);
  margin-bottom: 6px;
}

.dls-toggle-box {
  display: flex;
  align-items: center;
  gap: 10px;
  background: var(--agy-surface-subtle);
  border: 1px solid var(--agy-border);
  border-radius: 8px;
  padding: 8px 12px;
}

.dls-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--agy-text-primary);
}

.dls-sub {
  font-size: 11.5px;
  color: var(--agy-text-muted);
}

.matrix-select-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.align-checkbox-strip {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  background: var(--agy-surface-subtle);
  border-radius: 8px;
  border: 1px solid var(--agy-border);
}

/* Right Summary Launch Card */
.launch-summary-card {
  position: sticky;
  top: 0;
}

.summary-block {
  margin-bottom: 14px;
}

.sum-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.sum-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--agy-text-muted);
  margin-bottom: 4px;
}

.sum-value {
  font-size: 14px;
  font-weight: 600;
}

.prj-highlight {
  color: var(--agy-primary);
}

.sum-tags {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  margin-top: 4px;
}

.output-path-box {
  display: block;
  background: #f4f8f5;
  border: 1px solid var(--agy-border);
  border-radius: 6px;
  padding: 8px 10px;
  font-size: 12px;
  color: #1b4332;
  word-break: break-all;
}

.intermediate-path-hint {
  font-size: 11.5px;
  color: var(--agy-text-muted);
  margin-top: 5px;
  word-break: break-all;
}

.pipeline-guarantees {
  padding-left: 18px;
  margin: 0;
  font-size: 12px;
  color: var(--agy-text-secondary);
  line-height: 1.75;
}

/* Embedded Workbenches (Tab 3 & Tab 4) */
.workbench-context-bar {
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

.wcb-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.wcb-icon {
  font-size: 22px;
  color: var(--agy-primary);
}

.wcb-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--agy-text-primary);
}

.wcb-sub {
  font-size: 12px;
  color: var(--agy-text-muted);
  margin-top: 2px;
}

.embedded-workbench-box :deep(.calibration-view),
.embedded-workbench-box :deep(.alignment-view) {
  padding: 0;
  height: auto;
  overflow: visible;
}

/* Import Modal Scan Card */
.mount-radio-stack {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.scan-summary-card {
  background: #f4faf6;
  border: 1px solid #b7e4c7;
  border-radius: 8px;
  padding: 12px 14px;
}

.ssc-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.ssc-title {
  font-size: 12.5px;
  font-weight: 700;
  color: #1b4332;
}

.ssc-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 8px;
}

.ssc-item {
  background: #ffffff;
  border: 1px solid #dcefe3;
  border-radius: 6px;
  padding: 6px 8px;
  display: flex;
  flex-direction: column;
}

.ssc-item .k {
  font-size: 11px;
  color: var(--agy-text-muted);
}

.ssc-item .v {
  font-size: 13px;
  font-weight: 700;
  color: var(--agy-text-primary);
}

.ssc-tags {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
</style>
