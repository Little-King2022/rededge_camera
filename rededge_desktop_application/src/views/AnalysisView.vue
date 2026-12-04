<template>
  <div class="analysis-root">
    <!-- ==================== 1. Left Sub-Nav Rail (208px) ==================== -->
    <aside class="an-nav-rail">
      <div class="an-rail-head">
        <div class="an-rail-icon">
          <ExperimentOutlined />
        </div>
        <div class="an-rail-titles">
          <div class="an-rail-title">影像与时序分析</div>
          <div class="an-rail-sub">定量遥感与长势诊断</div>
        </div>
      </div>

      <div class="an-rail-menu">
        <button
          v-for="nav in subNavItems"
          :key="nav.key"
          type="button"
          class="an-rail-item"
          :class="{ active: activeSubView === nav.key }"
          @click="activeSubView = nav.key"
        >
          <component :is="nav.icon" class="an-rail-item-icon" />
          <div class="an-rail-item-text">
            <div class="an-rail-item-name">
              <span>{{ nav.label }}</span>
              <span v-if="nav.badge !== null" class="an-rail-badge">{{ nav.badge }}</span>
            </div>
            <div class="an-rail-item-desc">{{ nav.desc }}</div>
          </div>
        </button>
      </div>

      <!-- Running job indicator when right queue is hidden -->
      <div
        v-if="!showRightJobQueue && store.pendingJobs.length > 0"
        class="an-rail-running"
        @click="activeSubView = 'spectral'; jobQueueCollapsed = false"
      >
        <span class="an-pulse-dot" />
        <span>{{ store.pendingJobs.length }} 个分析任务运行中</span>
        <RightOutlined style="font-size: 10px; margin-left: auto" />
      </div>

      <div class="an-rail-foot">
        <div class="an-rail-stat-row">
          <span>当前项目地块</span>
          <strong>{{ projectFields.length }} 块</strong>
        </div>
        <div class="an-rail-stat-row">
          <span>可分析数据集</span>
          <strong>{{ projectStore.analyzableDatasets.length }} 组</strong>
        </div>
        <button type="button" class="an-rail-link-btn" @click="router.push('/fields')">
          <EnvironmentOutlined />
          <span>管理地块边界档案 →</span>
        </button>
      </div>
    </aside>

    <!-- ==================== 2. Center Workspace Area ==================== -->
    <section class="an-center-pane">
      <!-- Python Engine Status Banner -->
      <a-alert
        v-if="!store.pythonServiceStatus.isHealthy && (activeSubView === 'spectral' || activeSubView === 'agrimodel')"
        message="本地 Python 多光谱算法引擎尚未就绪，提交光谱指数或农情反演任务前请先启动引擎。"
        type="warning"
        show-icon
        banner
        class="an-engine-alert"
      >
        <template #action>
          <a-button
            size="small"
            type="primary"
            :loading="isStartingService"
            @click="handleStartService"
          >
            启动算法引擎
          </a-button>
        </template>
      </a-alert>

      <!-- =====================================================================
           SUB-WORKSPACE A: timeseries (地块时序长势分析)
           ===================================================================== -->
      <div v-if="activeSubView === 'timeseries'" class="an-workspace-scroll">
        <!-- Top Filter & Action Toolbar -->
        <div class="an-surface-card ts-toolbar-card">
          <div class="ts-filter-row">
            <div class="ts-filter-item">
              <label class="ts-filter-label">主分析地块</label>
              <a-select
                v-model:value="tsPrimaryFieldId"
                placeholder="选择监测地块"
                style="width: 200px"
                show-search
                option-filter-prop="label"
                :options="tsFieldOptions"
              />
            </div>

            <div class="ts-filter-item">
              <label class="ts-filter-label">对比地块（可选）</label>
              <a-select
                v-model:value="tsCompareFieldIds"
                mode="multiple"
                :max-tag-count="1"
                allow-clear
                :disabled="tsMultiMetricOverlay"
                placeholder="多地块同指标对比"
                style="width: 200px"
                option-filter-prop="label"
                :options="tsCompareFieldOptions"
              />
            </div>

            <div class="ts-filter-item">
              <div class="ts-label-with-toggle">
                <label class="ts-filter-label">监测指标</label>
                <a-tooltip title="开启后可在同一地块上叠加多条不同光谱/农情指标曲线">
                  <label class="ts-inline-switch">
                    <a-switch v-model:checked="tsMultiMetricOverlay" size="small" />
                    <span>多指标同图</span>
                  </label>
                </a-tooltip>
              </div>
              <a-select
                v-if="!tsMultiMetricOverlay"
                v-model:value="tsSelectedIndex"
                style="width: 175px"
                :options="tsAvailableMetricOptions"
              />
              <a-select
                v-else
                v-model:value="tsOverlayIndices"
                mode="multiple"
                :max-tag-count="2"
                placeholder="选择叠加指标"
                style="width: 220px"
                :options="tsAvailableMetricOptions"
              />
            </div>

            <div class="ts-toolbar-actions">
              <a-button @click="openCompareModalDefault" :disabled="projectStore.currentProjectTimeSeries.length === 0">
                <template #icon><ColumnWidthOutlined /></template>
                双期影像卷帘对比
              </a-button>
              <a-button @click="openManualRecordModal">
                <template #icon><PlusOutlined /></template>
                手动录入期次数据
              </a-button>
              <a-button
                type="primary"
                ghost
                :disabled="tsTableRecords.length === 0"
                @click="handleExportTimeSeriesCsv"
              >
                <template #icon><DownloadOutlined /></template>
                导出 CSV 报表
              </a-button>
            </div>
          </div>
        </div>

        <!-- Thoughtful Empty State when Project has 0 Time-Series Records -->
        <div v-if="projectStore.currentProjectTimeSeries.length === 0" class="an-surface-card ts-onboarding-card">
          <div class="ts-onboard-badge">多期农情追踪指南</div>
          <h3 class="ts-onboard-title">当前项目尚无地块级时序分析记录</h3>
          <p class="ts-onboard-desc">
            将无人机多光谱影像与试验田空间边界关联后，系统将自动按生育期沉淀各块均值、标准差、变异系数与成果预览图，形成跨期农情生长曲线。
          </p>

          <div class="ts-steps-grid">
            <div class="ts-step-box">
              <div class="ts-step-num">1</div>
              <div class="ts-step-title">建立地块空间档案</div>
              <div class="ts-step-text">在「地块档案管理」中绘制或导入试验田 GeoJSON / Shapefile 矢量边界。</div>
            </div>
            <div class="ts-step-box">
              <div class="ts-step-num">2</div>
              <div class="ts-step-title">准备定标配准数据集</div>
              <div class="ts-step-text">按采集日期与作物生育期管理多波段配准 TIF 或正射拼接影像集。</div>
            </div>
            <div class="ts-step-box">
              <div class="ts-step-num">3</div>
              <div class="ts-step-title">自动空间掩膜归档</div>
              <div class="ts-step-text">运行光谱指数或农情反演模型，自动按 GeoTIFF 掩膜或 EXIF-GPS 写入时序库。</div>
            </div>
          </div>

          <div class="ts-onboard-actions">
            <a-button type="primary" size="large" @click="activeSubView = 'spectral'">
              <template #icon><ThunderboltOutlined /></template>
              立即使用光谱计算器生成首期地块数据 →
            </a-button>
            <a-button size="large" @click="openManualRecordModal">
              <template #icon><PlusOutlined /></template>
              手动录入田间实测 / 历史期次数据
            </a-button>
            <a-button v-if="projectFields.length === 0" size="large" type="dashed" @click="router.push('/fields')">
              前往创建地块边界 →
            </a-button>
          </div>
        </div>

        <!-- Rich Time-Series Dashboard when Records Exist -->
        <template v-else>
          <!-- 4 Agronomic Diagnostic Summary Cards -->
          <div class="ws-stat-grid">
            <div class="ws-stat-card">
              <div>
                <div class="ws-stat-label">最新期次均值 ({{ activeMetricLabel }})</div>
                <div class="ws-stat-value">
                  {{ tsDiagnostics.latestMean }}
                  <span v-if="tsDiagnostics.unit" class="stat-unit">{{ tsDiagnostics.unit }}</span>
                </div>
                <div class="ws-stat-foot">
                  <span>{{ tsDiagnostics.latestDate }}</span>
                  <a-tag v-if="tsDiagnostics.latestStage" color="green" class="mini-tag">
                    {{ tsDiagnostics.latestStage }}
                  </a-tag>
                </div>
              </div>
              <div class="ws-stat-badge" style="background: #e9f5ee; color: #2d6a4f">
                <LineChartOutlined />
              </div>
            </div>

            <div class="ws-stat-card">
              <div>
                <div class="ws-stat-label">较上期环比变化</div>
                <div class="ws-stat-value" :style="{ color: tsDiagnostics.deltaColor }">
                  {{ tsDiagnostics.deltaPctText }}
                </div>
                <div class="ws-stat-foot">
                  <span>{{ tsDiagnostics.deltaSubText }}</span>
                </div>
              </div>
              <div class="ws-stat-badge" style="background: #eff6ff; color: #2563eb">
                <RadarChartOutlined />
              </div>
            </div>

            <div class="ws-stat-card">
              <div>
                <div class="ws-stat-label">监测峰值期次</div>
                <div class="ws-stat-value">{{ tsDiagnostics.peakMean }}</div>
                <div class="ws-stat-foot">
                  <span>{{ tsDiagnostics.peakMeta }}</span>
                </div>
              </div>
              <div class="ws-stat-badge" style="background: #fef3c7; color: #d97706">
                <CompassOutlined />
              </div>
            </div>

            <div class="ws-stat-card">
              <div>
                <div class="ws-stat-label">田间均匀度 (1 − CV)</div>
                <div class="ws-stat-value">{{ tsDiagnostics.uniformityText }}</div>
                <div class="ws-stat-foot">
                  <span>{{ tsDiagnostics.uniformitySub }}</span>
                </div>
              </div>
              <div class="ws-stat-badge" style="background: #f3e8ff; color: #7c3aed">
                <SlidersOutlined />
              </div>
            </div>
          </div>

          <!-- Interactive Multi-Temporal Chart Card -->
          <div class="an-surface-card ts-chart-card">
            <div class="an-card-head">
              <div class="an-card-title-wrap">
                <span class="an-card-title">多期长势动态演变曲线</span>
                <div class="ts-legend-pills">
                  <span
                    v-for="s in chartSeriesList"
                    :key="s.id"
                    class="ts-series-pill"
                  >
                    <i :style="{ background: s.color }" />
                    {{ s.name }}
                  </span>
                </div>
              </div>

              <a-space :size="16">
                <label class="ts-inline-switch">
                  <a-switch v-model:checked="tsShowStdBand" size="small" />
                  <span>显示标准差置信带 (±1σ)</span>
                </label>
                <label class="ts-inline-switch">
                  <a-switch v-model:checked="tsShowStageLabels" size="small" />
                  <span>显示生育期节点</span>
                </label>
              </a-space>
            </div>

            <div class="ts-chart-body">
              <TimeSeriesChart
                :series-list="chartSeriesList"
                :show-std-band="tsShowStdBand"
                :show-stage-labels="tsShowStageLabels"
                :height="300"
                @select-point="handleSelectChartPoint"
              />
            </div>
          </div>

          <!-- Temporal Thumbnail Timeline Gallery -->
          <div v-if="primaryFieldChronoRecords.length > 0" class="an-surface-card ts-gallery-card">
            <div class="an-card-head">
              <div class="an-card-title-wrap">
                <PictureOutlined style="color: var(--agy-primary)" />
                <span class="an-card-title">多期成果影像时间轴画廊</span>
                <span class="an-card-hint">点击缩略图可放大检视，勾选任意两期可启动卷帘对比</span>
              </div>
              <a-space :size="8">
                <span v-if="timelineCompareIds.length > 0" class="cmp-picked-hint">
                  已选对比期次: {{ timelineCompareIds.length }} / 2
                </span>
                <a-button
                  v-if="timelineCompareIds.length === 2"
                  type="primary"
                  size="small"
                  @click="openCompareFromTimelineSelection"
                >
                  <template #icon><ColumnWidthOutlined /></template>
                  立即卷帘对比所选两期
                </a-button>
                <a-button
                  v-if="timelineCompareIds.length > 0"
                  size="small"
                  type="text"
                  @click="timelineCompareIds = []"
                >
                  清空勾选
                </a-button>
              </a-space>
            </div>

            <div class="ts-timeline-strip">
              <div
                v-for="rec in primaryFieldChronoRecords"
                :key="rec.id"
                class="ts-thumb-card"
                :class="{ 'is-picked': timelineCompareIds.includes(rec.id) }"
              >
                <div class="ts-thumb-top">
                  <span class="ts-thumb-date">{{ rec.observationDate }}</span>
                  <span v-if="rec.growthStage" class="ts-thumb-stage">{{ rec.growthStage }}</span>
                </div>

                <div class="ts-thumb-img-wrap" @click="openRecordPreviewModal(rec)">
                  <img
                    v-if="rec.previewPngPath && thumbDataUrlMap[rec.previewPngPath]"
                    :src="thumbDataUrlMap[rec.previewPngPath]"
                    alt=""
                    class="ts-thumb-img"
                  />
                  <div v-else-if="rec.previewPngPath && thumbLoadingMap[rec.previewPngPath]" class="ts-thumb-placeholder">
                    <a-spin size="small" />
                  </div>
                  <div v-else class="ts-thumb-placeholder">
                    <FileImageOutlined style="font-size: 20px; opacity: 0.55" />
                    <span>{{ rec.previewPngPath ? '点击加载图件' : '实测/数值记录' }}</span>
                  </div>
                  <span class="ts-thumb-metric-badge">{{ rec.indexName }}</span>
                </div>

                <div class="ts-thumb-foot">
                  <div class="ts-thumb-val">
                    <strong>{{ formatNum(rec.stats?.mean) }}</strong>
                    <small v-if="hasFinite(rec.stats?.std)">±{{ formatNum(rec.stats?.std) }}</small>
                  </div>
                  <button
                    type="button"
                    class="ts-pick-cmp-btn"
                    :class="{ active: timelineCompareIds.includes(rec.id) }"
                    @click.stop="toggleTimelineComparePick(rec.id)"
                  >
                    {{ getCompareSlotLabel(rec.id) }}
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- Detailed Time-Series Data Management Table -->
          <div class="an-surface-card ts-table-card">
            <div class="an-card-head">
              <div class="an-card-title-wrap">
                <DatabaseOutlined style="color: var(--agy-primary)" />
                <span class="an-card-title">地块时序数据明细台账 ({{ tsTableRecords.length }})</span>
              </div>
              <a-radio-group v-model:value="tsTableScope" size="small" button-style="solid">
                <a-radio-button value="filtered">当前筛选地块/指标</a-radio-button>
                <a-radio-button value="all">项目全部时序记录</a-radio-button>
              </a-radio-group>
            </div>

            <a-table
              :data-source="tsTableRecords"
              :columns="tsTableColumns"
              row-key="id"
              size="small"
              :pagination="{ pageSize: 8, showSizeChanger: false, showTotal: total => `共 ${total} 条期次记录` }"
            >
              <template #bodyCell="{ column, record }">
                <template v-if="column.key === 'observationDate'">
                  <span class="num-mono font-600">{{ record.observationDate }}</span>
                </template>

                <template v-else-if="column.key === 'growthStage'">
                  <a-tag v-if="record.growthStage" color="green">{{ record.growthStage }}</a-tag>
                  <span v-else class="text-muted">--</span>
                </template>

                <template v-else-if="column.key === 'field'">
                  <span class="font-600">{{ getFieldDisplayName(record.fieldId) }}</span>
                </template>

                <template v-else-if="column.key === 'metric'">
                  <a-tag :color="record.metricType === 'agrimodel' ? 'cyan' : 'blue'">
                    {{ record.indexName || record.indexType?.toUpperCase() }}
                  </a-tag>
                </template>

                <template v-else-if="column.key === 'meanStd'">
                  <span class="num-mono font-600">{{ formatNum(record.stats?.mean) }}</span>
                  <span v-if="hasFinite(record.stats?.std)" class="text-muted num-mono">
                    ± {{ formatNum(record.stats?.std) }}
                  </span>
                  <span v-if="record.unit" class="text-muted" style="font-size: 11px; margin-left: 2px">
                    {{ record.unit }}
                  </span>
                </template>

                <template v-else-if="column.key === 'quantiles'">
                  <span v-if="hasFinite(record.stats?.p10) && hasFinite(record.stats?.p90)" class="num-mono">
                    {{ formatNum(record.stats.p10) }} ~ {{ formatNum(record.stats.p90) }}
                  </span>
                  <span v-else-if="hasFinite(record.stats?.min) && hasFinite(record.stats?.max)" class="num-mono text-muted">
                    {{ formatNum(record.stats.min) }} ~ {{ formatNum(record.stats.max) }}
                  </span>
                  <span v-else class="text-muted">--</span>
                </template>

                <template v-else-if="column.key === 'vegRatio'">
                  <span v-if="hasFinite(record.stats?.vegetation_ratio)" class="num-mono">
                    {{ Number(record.stats.vegetation_ratio).toFixed(1) }}%
                  </span>
                  <span v-else class="text-muted">--</span>
                </template>

                <template v-else-if="column.key === 'matchMethod'">
                  <a-tag :color="matchMethodMeta(record.matchMethod).color">
                    {{ matchMethodMeta(record.matchMethod).label }}
                  </a-tag>
                </template>

                <template v-else-if="column.key === 'actions'">
                  <a-space :size="2">
                    <a-tooltip title="预览成果图件与分布统计">
                      <a-button type="text" size="small" @click="openRecordPreviewModal(record)">
                        <template #icon><EyeOutlined /></template>
                      </a-button>
                    </a-tooltip>
                    <a-tooltip title="编辑生育期 / 指标数值 / 备注">
                      <a-button type="text" size="small" @click="openEditRecordModal(record)">
                        <template #icon><EditOutlined /></template>
                      </a-button>
                    </a-tooltip>
                    <a-popconfirm
                      title="确定从时序库删除该条期次记录吗？（磁盘结果文件将保留）"
                      placement="left"
                      @confirm="handleDeleteTsRecord(record.id)"
                    >
                      <a-button type="text" size="small" danger>
                        <template #icon><DeleteOutlined /></template>
                      </a-button>
                    </a-popconfirm>
                  </a-space>
                </template>
              </template>
            </a-table>
          </div>
        </template>
      </div>

      <!-- =====================================================================
           SUB-WORKSPACE B: spectral (光谱指数计算器)
           ===================================================================== -->
      <div v-else-if="activeSubView === 'spectral'" class="an-workspace-scroll">
        <div class="an-form-stack">
          <!-- Card 1: Input Source (Dataset / Single TIF / Multi-TIF Batch) -->
          <div class="an-surface-card">
            <div class="an-card-head">
              <div class="an-card-title-wrap">
                <UploadOutlined style="color: var(--agy-primary)" />
                <span class="an-card-title">1. 输入多光谱影像源</span>
              </div>
              <div class="ws-subnav">
                <button
                  type="button"
                  class="ws-subnav-item"
                  :class="{ active: inputConfig.mode === 'dataset' }"
                  @click="inputConfig.mode = 'dataset'"
                >
                  从项目数据集选择（推荐）
                </button>
                <button
                  type="button"
                  class="ws-subnav-item"
                  :class="{ active: inputConfig.mode === 'single' }"
                  @click="inputConfig.mode = 'single'"
                >
                  单张 5 波段 TIF
                </button>
                <button
                  type="button"
                  class="ws-subnav-item"
                  :class="{ active: inputConfig.mode === 'batch' }"
                  @click="inputConfig.mode = 'batch'"
                >
                  多张 TIF 批量分析
                </button>
              </div>
            </div>

            <div class="an-card-body">
              <!-- Mode: Project Dataset -->
              <template v-if="inputConfig.mode === 'dataset'">
                <div v-if="projectStore.analyzableDatasets.length === 0" class="ds-empty-banner">
                  <div>
                    <strong>当前项目暂无已登记的可分析数据集</strong>
                    <div class="text-muted" style="font-size: 12px; margin-top: 2px">
                      建议先前往「数据与预处理」完成辐射定标/波段配准或挂载本地多光谱成果目录，也可切换为直接选择单张/多张 TIF。
                    </div>
                  </div>
                  <a-button size="small" type="primary" ghost @click="router.push('/pipeline')">
                    前往数据流水线 →
                  </a-button>
                </div>

                <template v-else>
                  <a-select
                    v-model:value="inputConfig.datasetId"
                    placeholder="选择项目中的配准成果集 / 正射影像 / 辐射定标数据集"
                    style="width: 100%"
                    show-search
                    option-filter-prop="label"
                    @change="handleDatasetSelectChange"
                  >
                    <a-select-option
                      v-for="ds in projectStore.analyzableDatasets"
                      :key="ds.id"
                      :value="ds.id"
                      :label="`${ds.name} ${ds.acquisitionDate || ''}`"
                    >
                      <div class="ds-opt-row">
                        <a-tag :color="datasetTypeMeta(ds.type).color" class="mb-0">
                          {{ datasetTypeMeta(ds.type).label }}
                        </a-tag>
                        <span class="ds-opt-name">{{ ds.name }}</span>
                        <span class="ds-opt-meta">
                          {{ ds.acquisitionDate || '' }} · {{ getDatasetImageCount(ds) }} 景
                        </span>
                      </div>
                    </a-select-option>
                  </a-select>

                  <!-- Selected Dataset Metadata Badge Strip -->
                  <div v-if="selectedDataset" class="ds-meta-strip">
                    <span class="ds-meta-pill">
                      <CalendarOutlined />
                      采集日期: <strong>{{ selectedDataset.acquisitionDate || '未知' }}</strong>
                    </span>
                    <span class="ds-meta-pill">
                      <TagOutlined />
                      生育期: <strong>{{ selectedDataset.growthStage || '未标注' }}</strong>
                    </span>
                    <span class="ds-meta-pill">
                      <FileImageOutlined />
                      影像规模: <strong>{{ getDatasetImageCount(selectedDataset) }} 景</strong>
                    </span>
                    <span
                      class="ds-meta-pill"
                      :class="selectedDataset.hasGeoReference || selectedDataset.hasGpsExif ? 'geo-ok' : 'geo-warn'"
                    >
                      <EnvironmentOutlined />
                      {{ getDatasetGeoLabel(selectedDataset) }}
                    </span>
                  </div>
                </template>
              </template>

              <!-- Mode: Single TIF -->
              <template v-else-if="inputConfig.mode === 'single'">
                <a-input
                  v-model:value="inputConfig.tifPath"
                  placeholder="请选择已完成波段配准的 5 波段多光谱 TIF / GeoTIFF 文件..."
                  readonly
                >
                  <template #addonAfter>
                    <a-button type="link" size="small" class="addon-btn" @click="handleSelectSingleTif">
                      浏览选择文件...
                    </a-button>
                  </template>
                </a-input>
                <div class="an-field-tip">
                  支持 RedEdge 5 波段合成 TIF（Blue / Green / Red / RedEdge / NIR）及带地理坐标的正射拼接 GeoTIFF。
                </div>
              </template>

              <!-- Mode: Multi-TIF Batch -->
              <template v-else>
                <div class="batch-picker-bar">
                  <a-button type="primary" ghost @click="handleSelectBatchTifs">
                    <template #icon><FolderOpenOutlined /></template>
                    批量选择多张 5 波段 TIF 影像...
                  </a-button>
                  <span class="batch-count-label">
                    已选 <strong>{{ inputConfig.tifPaths.length }}</strong> 张 TIF 影像
                  </span>
                  <a-button
                    v-if="inputConfig.tifPaths.length > 0"
                    type="link"
                    danger
                    size="small"
                    @click="inputConfig.tifPaths = []"
                  >
                    清空列表
                  </a-button>
                </div>
                <div v-if="inputConfig.tifPaths.length > 0" class="batch-file-chips">
                  <span
                    v-for="(fp, idx) in inputConfig.tifPaths.slice(0, 18)"
                    :key="fp"
                    class="batch-chip"
                    :title="fp"
                  >
                    {{ getBasename(fp) }}
                    <CloseOutlined class="chip-rm" @click="inputConfig.tifPaths.splice(idx, 1)" />
                  </span>
                  <span v-if="inputConfig.tifPaths.length > 18" class="batch-chip more">
                    + 其余 {{ inputConfig.tifPaths.length - 18 }} 张影像
                  </span>
                </div>
              </template>
            </div>
          </div>

          <!-- Card 2: Spectral Index Preset / Custom Formula Calculator + Colormap -->
          <div class="an-surface-card">
            <div class="an-card-head">
              <div class="an-card-title-wrap">
                <FunctionOutlined style="color: var(--agy-primary)" />
                <span class="an-card-title">2. 光谱指数选择与波段运算公式</span>
              </div>
              <div class="ws-subnav">
                <button
                  type="button"
                  class="ws-subnav-item"
                  :class="{ active: spectralForm.indexMode === 'preset' }"
                  @click="spectralForm.indexMode = 'preset'"
                >
                  标准预设指数 (11种)
                </button>
                <button
                  type="button"
                  class="ws-subnav-item"
                  :class="{ active: spectralForm.indexMode === 'custom' }"
                  @click="spectralForm.indexMode = 'custom'"
                >
                  自定义公式计算器
                </button>
              </div>
            </div>

            <div class="an-card-body">
              <!-- 11 Preset Indices Grid -->
              <template v-if="spectralForm.indexMode === 'preset'">
                <div class="preset-cards-grid">
                  <div
                    v-for="(info, key) in mergedPresetOptions"
                    :key="key"
                    class="preset-idx-card"
                    :class="{ active: spectralForm.presetIndex === key }"
                    @click="handlePickPreset(key, info)"
                  >
                    <div class="preset-idx-top">
                      <span class="preset-idx-code">{{ info.name }}</span>
                      <span class="preset-idx-cn">{{ info.description }}</span>
                    </div>
                    <code class="preset-idx-formula">{{ info.formula_display }}</code>
                  </div>
                </div>
              </template>

              <!-- Custom Formula Calculator -->
              <template v-else>
                <div class="custom-name-row">
                  <a-input
                    v-model:value="spectralForm.customIndexName"
                    placeholder="自定义指标名称（如：红边氮素比值 RENDVI，可选）"
                    style="max-width: 340px"
                    size="small"
                  />
                </div>
                <div class="calc-panel">
                  <div class="calc-display">
                    <a-textarea
                      ref="formulaRef"
                      v-model:value="spectralForm.customFormula"
                      placeholder="输入波段代数表达式，例如：(nir - rededge) / (nir + rededge + 1e-6)"
                      :auto-size="{ minRows: 2, maxRows: 4 }"
                      class="formula-input"
                    />
                    <a-button
                      v-if="spectralForm.customFormula"
                      type="text"
                      size="small"
                      class="calc-clear-btn"
                      @click="spectralForm.customFormula = ''"
                    >
                      <CloseCircleOutlined />
                    </a-button>
                  </div>

                  <div class="calc-section">
                    <span class="calc-section-label">波段</span>
                    <div class="calc-btn-group">
                      <a-button
                        v-for="band in BAND_BUTTONS"
                        :key="band.value"
                        size="small"
                        class="calc-btn band-btn"
                        :style="{ '--band-color': band.color }"
                        @click="insertFormula(band.value)"
                      >
                        {{ band.label }}
                        <span class="band-wave">{{ band.wave }}</span>
                      </a-button>
                    </div>
                  </div>

                  <div class="calc-section">
                    <span class="calc-section-label">运算</span>
                    <div class="calc-btn-group">
                      <a-button
                        v-for="op in OP_BUTTONS"
                        :key="op.value"
                        size="small"
                        class="calc-btn op-btn"
                        @click="insertFormula(op.value)"
                      >
                        {{ op.label }}
                      </a-button>
                    </div>
                  </div>

                  <div class="calc-section">
                    <span class="calc-section-label">函数</span>
                    <div class="calc-btn-group">
                      <a-button
                        v-for="fn in FN_BUTTONS"
                        :key="fn.value"
                        size="small"
                        class="calc-btn fn-btn"
                        @click="insertFormula(fn.value)"
                      >
                        {{ fn.label }}
                      </a-button>
                    </div>
                  </div>
                </div>
                <div class="an-field-tip">
                  支持波段变量 <code>blue</code>, <code>green</code>, <code>red</code>, <code>rededge</code>, <code>nir</code> 及 NumPy 数学函数，自动输出单波段浮点 GeoTIFF 与专题渲染图。
                </div>
              </template>

              <!-- Colormap Selector -->
              <div class="colormap-bar">
                <span class="colormap-label">伪彩色渲染色带：</span>
                <div class="colormap-swatches">
                  <button
                    v-for="cm in COLORMAP_OPTIONS"
                    :key="cm.value"
                    type="button"
                    class="cm-pill"
                    :class="{ active: spectralForm.colormap === cm.value }"
                    @click="spectralForm.colormap = cm.value"
                  >
                    <span class="cm-ramp" :style="{ background: cm.gradient }" />
                    <span>{{ cm.label }}</span>
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- Card 3: Field Spatial Association & Temporal Archiving -->
          <div class="an-surface-card">
            <div class="an-card-head">
              <div class="an-card-title-wrap">
                <NodeIndexOutlined style="color: var(--agy-primary)" />
                <span class="an-card-title">3. 地块空间关联与时序归档设置</span>
              </div>
              <div class="ws-subnav">
                <button
                  type="button"
                  class="ws-subnav-item"
                  :class="{ active: inputConfig.fieldMatchMode === 'auto' }"
                  @click="inputConfig.fieldMatchMode = 'auto'"
                >
                  自动空间匹配
                </button>
                <button
                  type="button"
                  class="ws-subnav-item"
                  :class="{ active: inputConfig.fieldMatchMode === 'manual' }"
                  @click="inputConfig.fieldMatchMode = 'manual'"
                >
                  指定目标地块
                </button>
                <button
                  type="button"
                  class="ws-subnav-item"
                  :class="{ active: inputConfig.fieldMatchMode === 'none' }"
                  @click="inputConfig.fieldMatchMode = 'none'"
                >
                  不关联地块
                </button>
              </div>
            </div>

            <div class="an-card-body">
              <div v-if="inputConfig.fieldMatchMode === 'auto'" class="match-mode-banner">
                <CheckCircleOutlined style="color: #2d6a4f; margin-top: 2px" />
                <div>
                  <strong>智能空间分区提取已开启：</strong>
                  带地理参考的正射/配准 GeoTIFF 将自动按项目内 {{ projectFields.length }} 个地块多边形逐块裁剪掩膜统计；单景航拍 TIF 自动读取 EXIF GPS（WGS84→GCJ02 纠偏）落入匹配。
                </div>
              </div>

              <a-row v-if="inputConfig.fieldMatchMode !== 'none'" :gutter="12" class="mt-2">
                <a-col :span="9">
                  <div class="compact-field">
                    <label>{{ inputConfig.fieldMatchMode === 'manual' ? '目标归档地块 *' : '未命中空间范围时的兜底地块（可选）' }}</label>
                    <a-select
                      v-model:value="inputConfig.targetFieldId"
                      :placeholder="inputConfig.fieldMatchMode === 'manual' ? '请选择归属地块' : '不设兜底（仅归档空间命中的地块）'"
                      allow-clear
                      style="width: 100%"
                      :options="fieldSelectOptions"
                    />
                  </div>
                </a-col>
                <a-col :span="7">
                  <div class="compact-field">
                    <label>观测 / 采集日期</label>
                    <input
                      v-model="inputConfig.observationDate"
                      type="date"
                      class="agy-date-input"
                    />
                  </div>
                </a-col>
                <a-col :span="8">
                  <div class="compact-field">
                    <label>作物生育期（支持选择或手动输入）</label>
                    <a-auto-complete
                      v-model:value="inputConfig.growthStage"
                      :options="GROWTH_STAGE_OPTIONS"
                      placeholder="例如：拔节期 / 孕穗期"
                      allow-clear
                      style="width: 100%"
                    />
                  </div>
                </a-col>
              </a-row>

              <a-divider style="margin: 12px 0" />

              <!-- Output Directory & Basename -->
              <a-row :gutter="12">
                <a-col :span="16">
                  <div class="compact-field">
                    <div class="field-label-flex">
                      <label>成果输出目录</label>
                      <a
                        v-if="inputConfig.customOutputDir && projectStore.projectDirs?.analysisDir"
                        class="reset-dir-link"
                        @click="inputConfig.customOutputDir = ''"
                      >
                        恢复项目默认目录
                      </a>
                    </div>
                    <a-input
                      :value="effectiveSpectralOutputDir"
                      readonly
                      placeholder="自动分配至当前项目 analysis 目录，或点击右侧浏览自定义..."
                    >
                      <template #addonAfter>
                        <a-button type="link" size="small" class="addon-btn" @click="handleSelectCustomOutputDir">
                          浏览...
                        </a-button>
                      </template>
                    </a-input>
                  </div>
                </a-col>
                <a-col :span="8">
                  <div class="compact-field">
                    <label>输出文件名前缀（可选）</label>
                    <a-input
                      v-model:value="spectralForm.outputBasename"
                      placeholder="留空则按指数名与日期自动命名"
                    />
                  </div>
                </a-col>
              </a-row>
            </div>
          </div>

          <!-- Submit Button -->
          <a-button
            type="primary"
            size="large"
            block
            class="an-submit-btn"
            :loading="isSubmitting"
            :disabled="!store.pythonServiceStatus.isHealthy"
            @click="handleSubmitAnalysis('spectral')"
          >
            <template #icon><ThunderboltOutlined /></template>
            提交光谱指数分析{{ inputConfig.fieldMatchMode !== 'none' ? '并自动归档地块时序' : '' }}
          </a-button>
        </div>
      </div>

      <!-- =====================================================================
           SUB-WORKSPACE C: agrimodel (农情反演与神农AI模型库)
           ===================================================================== -->
      <div v-else-if="activeSubView === 'agrimodel'" class="an-workspace-fixed">
        <!-- Top Sub-Mode Bar -->
        <div class="an-surface-card agri-mode-bar">
          <div class="ws-subnav">
            <button
              type="button"
              class="ws-subnav-item"
              :class="{ active: agriSubTab === 'local' }"
              @click="agriSubTab = 'local'"
            >
              <ExperimentOutlined />
              本地定量农情反演模型（可离线直接运行）
            </button>
            <button
              type="button"
              class="ws-subnav-item"
              :class="{ active: agriSubTab === 'cloud' }"
              @click="switchToCloudModels"
            >
              <CloudOutlined />
              神农大脑云端模型库
            </button>
          </div>
          <span class="agri-mode-hint">
            {{ agriSubTab === 'local' ? '基于 5 波段反射率定量反演农学理化参量并沉淀地块时序' : '检索云端农情算法资产，支持一键映射至本地等效多光谱管线' }}
          </span>
        </div>

        <!-- Local Runnable Quantitative Models -->
        <div v-if="agriSubTab === 'local'" class="an-workspace-scroll" style="padding-top: 2px">
          <div class="an-form-stack">
            <!-- 5 Local Agronomic Models Grid -->
            <div class="agri-models-grid">
              <div
                v-for="(m, key) in mergedAgriModels"
                :key="key"
                class="agri-model-card"
                :class="{ active: selectedAgriKey === key }"
                @click="handleSelectLocalAgriModel(key, m)"
              >
                <div class="agri-card-head">
                  <span class="agri-card-badge" :style="{ background: m.badgeBg, color: m.badgeColor }">
                    {{ m.shortTag }}
                  </span>
                  <span v-if="m.unit" class="agri-card-unit">单位: {{ m.unit }}</span>
                </div>
                <div class="agri-card-title">{{ m.name }}</div>
                <div class="agri-card-desc">{{ m.description }}</div>
                <div class="agri-card-formula">
                  <code>{{ m.formula_display }}</code>
                </div>
              </div>
            </div>

            <!-- Input + Field Binding Card for Selected Local Agronomic Model -->
            <div class="an-surface-card">
              <div class="an-card-head">
                <div class="an-card-title-wrap">
                  <SlidersOutlined style="color: var(--agy-primary)" />
                  <span class="an-card-title">
                    反演数据源与地块归档配置 — {{ mergedAgriModels[selectedAgriKey]?.name }}
                  </span>
                </div>
                <div class="ws-subnav">
                  <button
                    type="button"
                    class="ws-subnav-item"
                    :class="{ active: inputConfig.mode === 'dataset' }"
                    @click="inputConfig.mode = 'dataset'"
                  >
                    项目数据集
                  </button>
                  <button
                    type="button"
                    class="ws-subnav-item"
                    :class="{ active: inputConfig.mode === 'single' }"
                    @click="inputConfig.mode = 'single'"
                  >
                    单张 TIF
                  </button>
                  <button
                    type="button"
                    class="ws-subnav-item"
                    :class="{ active: inputConfig.mode === 'batch' }"
                    @click="inputConfig.mode = 'batch'"
                  >
                    批量多张 TIF
                  </button>
                </div>
              </div>

              <div class="an-card-body">
                <!-- Input selector reuse -->
                <div class="mb-3">
                  <template v-if="inputConfig.mode === 'dataset'">
                    <a-select
                      v-model:value="inputConfig.datasetId"
                      placeholder="选择待反演的项目多光谱数据集"
                      style="width: 100%"
                      show-search
                      option-filter-prop="label"
                      @change="handleDatasetSelectChange"
                    >
                      <a-select-option
                        v-for="ds in projectStore.analyzableDatasets"
                        :key="ds.id"
                        :value="ds.id"
                        :label="ds.name"
                      >
                        <div class="ds-opt-row">
                          <a-tag :color="datasetTypeMeta(ds.type).color" class="mb-0">
                            {{ datasetTypeMeta(ds.type).label }}
                          </a-tag>
                          <span class="ds-opt-name">{{ ds.name }}</span>
                          <span class="ds-opt-meta">{{ ds.acquisitionDate || '' }} · {{ getDatasetImageCount(ds) }} 景</span>
                        </div>
                      </a-select-option>
                    </a-select>
                  </template>
                  <template v-else-if="inputConfig.mode === 'single'">
                    <a-input
                      v-model:value="inputConfig.tifPath"
                      placeholder="选择 5 波段反射率/配准 TIF 文件..."
                      readonly
                    >
                      <template #addonAfter>
                        <a-button type="link" size="small" class="addon-btn" @click="handleSelectSingleTif">
                          浏览...
                        </a-button>
                      </template>
                    </a-input>
                  </template>
                  <template v-else>
                    <div class="batch-picker-bar">
                      <a-button type="primary" ghost @click="handleSelectBatchTifs">
                        <template #icon><FolderOpenOutlined /></template>
                        选择多张 TIF 影像 ({{ inputConfig.tifPaths.length }})
                      </a-button>
                    </div>
                  </template>
                </div>

                <!-- Field & Date Binding -->
                <a-row :gutter="12">
                  <a-col :span="7">
                    <div class="compact-field">
                      <label>空间关联方式</label>
                      <a-select v-model:value="inputConfig.fieldMatchMode" style="width: 100%">
                        <a-select-option value="auto">自动空间匹配 (掩膜/GPS)</a-select-option>
                        <a-select-option value="manual">指定目标地块</a-select-option>
                        <a-select-option value="none">不关联地块</a-select-option>
                      </a-select>
                    </div>
                  </a-col>
                  <a-col :span="6">
                    <div class="compact-field">
                      <label>{{ inputConfig.fieldMatchMode === 'manual' ? '目标地块 *' : '兜底地块（可选）' }}</label>
                      <a-select
                        v-model:value="inputConfig.targetFieldId"
                        :disabled="inputConfig.fieldMatchMode === 'none'"
                        allow-clear
                        placeholder="选择地块"
                        style="width: 100%"
                        :options="fieldSelectOptions"
                      />
                    </div>
                  </a-col>
                  <a-col :span="5">
                    <div class="compact-field">
                      <label>观测日期</label>
                      <input v-model="inputConfig.observationDate" type="date" class="agy-date-input" />
                    </div>
                  </a-col>
                  <a-col :span="6">
                    <div class="compact-field">
                      <label>作物生育期</label>
                      <a-auto-complete
                        v-model:value="inputConfig.growthStage"
                        :options="GROWTH_STAGE_OPTIONS"
                        placeholder="如：拔节期"
                        allow-clear
                        style="width: 100%"
                      />
                    </div>
                  </a-col>
                </a-row>

                <a-row :gutter="12" class="mt-3">
                  <a-col :span="14">
                    <div class="compact-field">
                      <label>成果输出目录</label>
                      <a-input :value="effectiveAgriOutputDir" readonly>
                        <template #addonAfter>
                          <a-button type="link" size="small" class="addon-btn" @click="handleSelectCustomOutputDir">
                            浏览...
                          </a-button>
                        </template>
                      </a-input>
                    </div>
                  </a-col>
                  <a-col :span="10">
                    <div class="compact-field">
                      <label>专题渲染色带</label>
                      <a-select v-model:value="agriColormap" style="width: 100%">
                        <a-select-option v-for="cm in COLORMAP_OPTIONS" :key="cm.value" :value="cm.value">
                          {{ cm.label }} ({{ cm.value }})
                        </a-select-option>
                      </a-select>
                    </div>
                  </a-col>
                </a-row>
              </div>
            </div>

            <a-button
              type="primary"
              size="large"
              block
              class="an-submit-btn"
              :loading="isSubmitting"
              :disabled="!store.pythonServiceStatus.isHealthy"
              @click="handleSubmitAnalysis('agrimodel')"
            >
              <template #icon><ThunderboltOutlined /></template>
              执行「{{ mergedAgriModels[selectedAgriKey]?.name }}」反演并归档时序
            </a-button>
          </div>
        </div>

        <!-- Shennong Cloud Model Catalog -->
        <div v-else class="an-surface-card cloud-catalog-wrap">
          <div class="cloud-list-col">
            <div class="cloud-list-head">
              <a-input
                v-model:value="modelSearch"
                placeholder="搜索模型名称、作物或农情关键词..."
                allow-clear
                size="small"
              >
                <template #prefix><SearchOutlined style="color: #94a39b" /></template>
              </a-input>
              <a-radio-group v-model:value="modelTypeFilter" size="small" button-style="solid" class="mt-2">
                <a-radio-button value="">全部</a-radio-button>
                <a-radio-button value="classic">机理/传统</a-radio-button>
                <a-radio-button value="DL Model">深度学习</a-radio-button>
                <a-radio-button value="detection">目标检测</a-radio-button>
              </a-radio-group>
              <div class="cloud-count">共检索到 {{ filteredModels.length }} 个云端模型</div>
            </div>

            <div class="cloud-list-scroll">
              <div v-if="store.modelsLoading" class="cloud-empty">
                <a-spin tip="正在连接神农模型仓库..." />
              </div>
              <div v-else-if="store.modelsError" class="cloud-empty">
                <WarningOutlined style="font-size: 28px; color: #d97706" />
                <span>模型目录获取失败：{{ store.modelsError }}</span>
                <a-button size="small" @click="store.loadModels()">重试加载</a-button>
              </div>
              <div v-else-if="filteredModels.length === 0" class="cloud-empty">
                <InboxOutlined style="font-size: 28px; color: #94a39b" />
                <span>未找到匹配的模型条目</span>
              </div>
              <div
                v-for="m in filteredModels"
                :key="m.modelCode"
                class="cloud-item-card"
                :class="{ active: store.selectedModel?.modelCode === m.modelCode }"
                @click="store.selectModel(m)"
              >
                <div class="cloud-item-top">
                  <span class="cloud-item-name">{{ m.modelName }}</span>
                  <a-tag :color="modelTypeColor(m.modelType)" class="mb-0">{{ m.modelType }}</a-tag>
                </div>
                <div class="cloud-item-desc">{{ m.modelDescription }}</div>
                <div class="cloud-item-meta">
                  <span>v{{ m.modelVersion || '1.0' }}</span>
                  <span><ThunderboltOutlined /> {{ m.callCount ?? 0 }} 次调用</span>
                </div>
              </div>
            </div>
          </div>

          <div class="cloud-detail-col">
            <div v-if="!store.selectedModel" class="cloud-empty full">
              <RobotOutlined style="font-size: 42px; color: #c4d3cb" />
              <span>请从左侧列表选择农情模型查看参数规格</span>
            </div>
            <div v-else class="cloud-detail-body">
              <div class="cloud-detail-head">
                <div class="cloud-detail-title-row">
                  <h3>{{ store.selectedModel.modelName }}</h3>
                  <a-tag :color="modelTypeColor(store.selectedModel.modelType)">
                    {{ store.selectedModel.modelType }}
                  </a-tag>
                </div>
                <div class="cloud-detail-sub">
                  模型编码: <code>{{ store.selectedModel.modelCode }}</code> · 版本 v{{ store.selectedModel.modelVersion || '1.0' }}
                </div>
              </div>

              <div class="cloud-desc-box">
                <div class="box-label"><FileTextOutlined /> 模型功能与适用场景说明</div>
                <p>{{ store.selectedModel.modelDescription || '暂无详细说明' }}</p>
              </div>

              <div class="cloud-spec-grid">
                <div class="spec-item">
                  <span>输入数据格式</span>
                  <div>
                    <a-tag v-for="fmt in parseFormats(store.selectedModel.inputFormat)" :key="fmt" color="blue">
                      {{ fmt.toUpperCase() }}
                    </a-tag>
                  </div>
                </div>
                <div class="spec-item">
                  <span>输出结果格式</span>
                  <div>
                    <a-tag v-for="fmt in parseFormats(store.selectedModel.outputFormat)" :key="fmt" color="green">
                      {{ fmt.toUpperCase() }}
                    </a-tag>
                  </div>
                </div>
                <div class="spec-item">
                  <span>累计调用频次</span>
                  <strong class="spec-num">{{ store.selectedModel.callCount ?? 0 }}</strong>
                </div>
                <div class="spec-item">
                  <span>最近更新时间</span>
                  <strong>{{ store.selectedModel.lastCallTime || '云端常态化服务' }}</strong>
                </div>
              </div>

              <div class="cloud-actions-box">
                <a-button
                  type="primary"
                  size="large"
                  block
                  @click="mapCloudModelToLocalPipeline(store.selectedModel)"
                >
                  <template #icon><SendOutlined /></template>
                  使用等效本地多光谱管线运行（推荐 · 支持离线地块归档）
                </a-button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- =====================================================================
           SUB-WORKSPACE D: spatial_map (地块空间农情专题分布图)
           ===================================================================== -->
      <div v-else-if="activeSubView === 'spatial_map'" class="an-workspace-fixed spatial-root">
        <div class="an-surface-card spatial-toolbar">
          <div class="spatial-toolbar-left">
            <HeatMapOutlined style="color: var(--agy-primary); font-size: 17px" />
            <span class="an-card-title">地块空间农情专题染色图</span>

            <a-divider type="vertical" />

            <span class="spatial-ctrl-label">专题指标:</span>
            <a-select
              v-model:value="spatialIndex"
              size="small"
              style="width: 155px"
              :options="tsAvailableMetricOptions"
            />

            <span class="spatial-ctrl-label">观测期次:</span>
            <a-select
              v-model:value="spatialDateFilter"
              size="small"
              style="width: 185px"
              :options="spatialDateOptions"
            />
          </div>

          <a-space :size="8">
            <a-button
              size="small"
              :type="spatialSatellite ? 'primary' : 'default'"
              ghost
              @click="toggleSpatialSatellite"
            >
              <template #icon><GlobalOutlined /></template>
              {{ spatialSatellite ? '卫星混合底图' : '标准矢量底图' }}
            </a-button>
            <a-button size="small" @click="fitSpatialMapBounds">
              <template #icon><AimOutlined /></template>
              自适应地块视野
            </a-button>
          </a-space>
        </div>

        <div class="spatial-stage-wrap">
          <div ref="spatialMapContainer" class="spatial-map-canvas" />

          <!-- Empty Fields Overlay Hint -->
          <div v-if="projectFields.length === 0" class="spatial-empty-overlay">
            <EnvironmentOutlined style="font-size: 32px; color: var(--agy-primary)" />
            <div class="font-600">当前项目尚未建立地块空间多边形边界</div>
            <div class="text-muted" style="font-size: 12px">请先创建或导入试验田边界，即可在此查看全田农情等级分布</div>
            <a-button type="primary" size="small" @click="router.push('/fields')">
              前往地块档案管理 →
            </a-button>
          </div>

          <!-- Bottom-Left Agronomic 5-Stop Legend Card -->
          <div class="spatial-legend-card">
            <div class="legend-title">
              <span>{{ activeSpatialScale.title }} 图例</span>
              <span class="legend-count">已赋色 {{ coloredFieldCount }}/{{ projectFields.length }} 块</span>
            </div>
            <div class="legend-stops">
              <div v-for="st in activeSpatialScale.stops" :key="st.label" class="legend-row">
                <span class="legend-swatch" :style="{ background: st.color }" />
                <span class="legend-range num-mono">{{ st.range }}</span>
                <span class="legend-desc">{{ st.label }}</span>
              </div>
              <div class="legend-row">
                <span class="legend-swatch" style="background: #94a3b8" />
                <span class="legend-range">--</span>
                <span class="legend-desc">暂无该指标期次数据</span>
              </div>
            </div>
          </div>

          <!-- Floating Right Field Inspector Panel -->
          <div class="spatial-inspector-card">
            <div class="inspector-head">
              <span class="font-600">地块农情检视器</span>
              <a-select
                v-model:value="spatialSelectedFieldId"
                size="small"
                placeholder="点击地图或选择地块"
                style="width: 150px"
                :options="fieldSelectOptions"
                @change="focusFieldOnSpatialMap"
              />
            </div>

            <template v-if="spatialInspectedField">
              <div class="inspector-field-meta">
                <div class="inspector-name-row">
                  <strong>{{ spatialInspectedField.name || spatialInspectedField.fieldNumber || '未命名地块' }}</strong>
                  <span class="inspector-area">{{ formatFieldArea(spatialInspectedField.area) }}</span>
                </div>
                <div class="inspector-tags">
                  <a-tag v-if="spatialInspectedField.fieldNumber" class="mini-tag">{{ spatialInspectedField.fieldNumber }}</a-tag>
                  <a-tag v-if="spatialInspectedField.cropType" color="green" class="mini-tag">{{ spatialInspectedField.cropType }}</a-tag>
                  <a-tag v-if="spatialInspectedField.cropVariety" class="mini-tag">{{ spatialInspectedField.cropVariety }}</a-tag>
                </div>
              </div>

              <template v-if="spatialInspectedRecord">
                <div class="inspector-kpi-box" :style="{ borderLeftColor: getSpatialColor(spatialInspectedRecord.stats?.mean) }">
                  <div class="inspector-kpi-top">
                    <span>{{ spatialInspectedRecord.indexName }} 均值</span>
                    <span class="num-mono">{{ spatialInspectedRecord.observationDate }}</span>
                  </div>
                  <div class="inspector-kpi-val num-mono">
                    {{ formatNum(spatialInspectedRecord.stats?.mean) }}
                    <small v-if="hasFinite(spatialInspectedRecord.stats?.std)">± {{ formatNum(spatialInspectedRecord.stats?.std) }}</small>
                    <small>{{ spatialInspectedRecord.unit || '' }}</small>
                  </div>
                  <div class="inspector-kpi-sub">
                    <span v-if="spatialInspectedRecord.growthStage">{{ spatialInspectedRecord.growthStage }} · </span>
                    <span>均匀度 {{ formatUniformityFromStats(spatialInspectedRecord.stats) }}</span>
                    <span v-if="hasFinite(spatialInspectedRecord.stats?.vegetation_ratio)">
                      · 覆盖 {{ Number(spatialInspectedRecord.stats.vegetation_ratio).toFixed(1) }}%
                    </span>
                  </div>
                </div>

                <div v-if="spatialInspectedRecord.histogram?.counts?.length" class="inspector-hist">
                  <div class="inspector-sub-label">像元值域分布直方图</div>
                  <HistogramMiniChart
                    :histogram="spatialInspectedRecord.histogram"
                    :mean="spatialInspectedRecord.stats?.mean"
                    :height="102"
                  />
                </div>
              </template>

              <div v-else class="inspector-no-data">
                该地块在所选指标（{{ spatialIndex.toUpperCase() }}）下暂无归档记录。
              </div>

              <div class="inspector-foot">
                <span class="text-muted" style="font-size: 11.5px">
                  累计归档 {{ getFieldTotalRecords(spatialInspectedField.id) }} 期数据
                </span>
                <a-button type="primary" size="small" @click="jumpFromSpatialToTimeSeries(spatialInspectedField.id)">
                  查看完整时序曲线 →
                </a-button>
              </div>
            </template>

            <div v-else class="inspector-empty">
              <CompassOutlined style="font-size: 26px; color: #b7c8bf" />
              <span>在地图上点击任意染色地块，即可检视其定量农情与像元分布</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ==================== 3. Right Collapsible Job Queue & Inspector (330px) ==================== -->
    <aside
      v-if="showRightJobQueue"
      class="an-queue-rail"
      :class="{ collapsed: jobQueueCollapsed }"
    >
      <!-- Collapsed Strip -->
      <div v-if="jobQueueCollapsed" class="an-queue-strip" @click="jobQueueCollapsed = false">
        <a-badge :count="store.pendingJobs.length" :offset="[4, 0]" size="small">
          <UnorderedListOutlined style="font-size: 17px; color: var(--agy-primary)" />
        </a-badge>
        <span class="an-strip-text">分析任务与结果检视</span>
        <LeftOutlined style="font-size: 11px; color: var(--agy-text-muted)" />
      </div>

      <!-- Expanded Queue Panel -->
      <template v-else>
        <div class="an-queue-head">
          <div class="an-queue-title">
            <span>分析任务队列</span>
            <a-badge
              v-if="store.pendingJobs.length > 0"
              :count="store.pendingJobs.length"
              class="queue-badge"
            />
          </div>
          <a-space :size="2">
            <a-tooltip title="刷新任务列表">
              <a-button size="small" type="text" :loading="store.isLoading" @click="store.loadJobs()">
                <template #icon><ReloadOutlined /></template>
              </a-button>
            </a-tooltip>
            <a-tooltip title="收起侧栏">
              <a-button size="small" type="text" @click="jobQueueCollapsed = true">
                <template #icon><RightOutlined /></template>
              </a-button>
            </a-tooltip>
          </a-space>
        </div>

        <div class="an-queue-tabs">
          <button
            v-for="qf in jobFilterTabs"
            :key="qf.key"
            type="button"
            class="an-qtab"
            :class="{ active: jobFilter === qf.key }"
            @click="jobFilter = qf.key"
          >
            {{ qf.label }} ({{ qf.count }})
          </button>
        </div>

        <div class="an-queue-list">
          <div v-if="filteredQueueJobs.length === 0" class="an-queue-empty">
            <InboxOutlined style="font-size: 32px; color: #c5d3cc" />
            <span>暂无符合条件的分析任务</span>
          </div>

          <div
            v-for="job in filteredQueueJobs"
            :key="job.id"
            class="an-job-card"
            :class="`st-${job.status}`"
          >
            <div class="an-job-top">
              <a-tag :color="statusColor(job.status)" class="mb-0">
                {{ statusLabel(job.status) }}
              </a-tag>
              <span class="an-job-idx">{{ job.index_name || job.index_type?.toUpperCase() }}</span>
              <span v-if="getJobBatchCount(job) > 1" class="an-batch-pill">
                批量 {{ getJobBatchCount(job) }} 景
              </span>
            </div>

            <div class="an-job-file" :title="job.tif_path || job.input_directory">
              <FileImageOutlined />
              <span>{{ getBasename(job.input_directory || job.tif_path) || '数据集任务' }}</span>
              <span class="an-job-time">{{ formatShortTime(job.created_at) }}</span>
            </div>

            <!-- Archived Field Count Badge -->
            <div v-if="getJobArchivedFieldCount(job) > 0" class="an-job-archived" @click="jumpToJobTimeSeries(job)">
              <CheckCircleOutlined />
              <span>已归档 {{ getJobArchivedFieldCount(job) }} 个地块时序</span>
              <ArrowRightOutlined style="margin-left: auto; font-size: 10px" />
            </div>

            <a-progress
              v-if="job.status === 'running' || job.status === 'pending'"
              :percent="job.progress || 0"
              :status="job.status === 'running' ? 'active' : 'normal'"
              size="small"
              :stroke-width="5"
              class="mt-2 mb-0"
            />

            <a-alert
              v-if="job.status === 'failed' && job.error_message"
              type="error"
              :message="job.error_message"
              class="an-job-err"
            />

            <div class="an-job-actions">
              <template v-if="job.status === 'completed' && job.result">
                <a-button type="link" size="small" class="report-btn" @click="openJobReportModal(job)">
                  <EyeOutlined /> 查看详细报告
                </a-button>
                <a-tooltip title="打开结果 TIF">
                  <a-button
                    v-if="job.result.tif_path"
                    type="text"
                    size="small"
                    @click="store.openOutputFile(job.result.tif_path)"
                  >
                    <FileOutlined />
                  </a-button>
                </a-tooltip>
                <a-tooltip title="在文件夹中显示">
                  <a-button
                    type="text"
                    size="small"
                    @click="store.showInFolder(job.result.tif_path || job.result.png_path || job.output_dir)"
                  >
                    <FolderOpenOutlined />
                  </a-button>
                </a-tooltip>
              </template>

              <div style="flex: 1" />

              <a-button
                v-if="job.status === 'pending' || job.status === 'running'"
                type="text"
                size="small"
                danger
                @click="handleCancelJob(job)"
              >
                <CloseOutlined />
              </a-button>

              <a-popconfirm
                v-if="['completed', 'failed', 'cancelled'].includes(job.status)"
                title="删除该条任务记录？"
                placement="left"
                @confirm="handleDeleteJob(job)"
              >
                <a-button type="text" size="small">
                  <DeleteOutlined />
                </a-button>
              </a-popconfirm>
            </div>
          </div>
        </div>
      </template>
    </aside>

    <!-- ==================== MODALS ==================== -->

    <!-- 1. Enriched Job Result Report + One-Click Archive Modal -->
    <a-modal
      v-model:open="reportModalVisible"
      :title="reportJob ? `定量遥感分析报告 — ${reportJob.index_name || reportJob.index_type?.toUpperCase()}` : '分析报告'"
      width="960px"
      centered
      :footer="null"
    >
      <div v-if="reportJob" class="rep-modal-body">
        <!-- Scope Switcher: Full Scene vs Matched Field Zonal Results -->
        <div v-if="reportJob.result?.field_results?.length > 0" class="rep-scope-bar">
          <span class="rep-scope-label">检视范围：</span>
          <div class="ws-subnav">
            <button
              type="button"
              class="ws-subnav-item"
              :class="{ active: reportScopeKey === 'global' }"
              @click="selectReportScope('global')"
            >
              全幅成果统计
            </button>
            <button
              v-for="fr in reportJob.result.field_results"
              :key="fr.field_id"
              type="button"
              class="ws-subnav-item"
              :class="{ active: reportScopeKey === `field_${fr.field_id}` }"
              @click="selectReportScope(`field_${fr.field_id}`, fr)"
            >
              {{ fr.field_name || getFieldDisplayName(fr.field_id) }}
            </button>
          </div>
        </div>

        <div class="rep-main-grid">
          <!-- Left: High-res PNG Preview -->
          <div class="rep-img-col">
            <div class="rep-img-stage">
              <a-spin v-if="reportPngLoading" tip="加载专题渲染图..." />
              <img v-else-if="reportPngUrl" :src="reportPngUrl" alt="Preview" class="rep-img" />
              <div v-else class="rep-img-empty">
                <PictureOutlined style="font-size: 32px; opacity: 0.5" />
                <span>{{ reportPngError || '暂无可预览的 PNG 渲染图' }}</span>
              </div>
            </div>
            <div class="rep-file-btns">
              <a-button
                v-if="activeReportPngPath"
                size="small"
                type="primary"
                ghost
                @click="store.openOutputFile(activeReportPngPath)"
              >
                <template #icon><PictureOutlined /></template>
                系统看图打开 PNG
              </a-button>
              <a-button
                v-if="activeReportTifPath"
                size="small"
                @click="store.openOutputFile(activeReportTifPath)"
              >
                <template #icon><FileOutlined /></template>
                打开单波段 TIF
              </a-button>
              <a-button
                size="small"
                @click="store.showInFolder(activeReportTifPath || activeReportPngPath || reportJob.output_dir)"
              >
                <template #icon><FolderOpenOutlined /></template>
                打开输出目录
              </a-button>
            </div>
          </div>

          <!-- Right: Histogram + 8-Metric Agronomic Grid -->
          <div class="rep-stats-col">
            <div class="rep-hist-card">
              <div class="rep-sec-title">像元数值频率分布直方图</div>
              <HistogramMiniChart
                :histogram="activeReportHistogram"
                :mean="activeReportStats?.mean"
                :unit="reportJob.result?.unit || ''"
                :height="124"
              />
            </div>

            <div class="rep-metrics-grid">
              <div class="rep-m-cell">
                <span>均值 (Mean)</span>
                <strong>{{ formatNum(activeReportStats?.mean) }} {{ reportJob.result?.unit || '' }}</strong>
              </div>
              <div class="rep-m-cell">
                <span>标准差 (Std)</span>
                <strong>{{ formatNum(activeReportStats?.std) }}</strong>
              </div>
              <div class="rep-m-cell">
                <span>中位数 (Median)</span>
                <strong>{{ formatNum(activeReportStats?.median) }}</strong>
              </div>
              <div class="rep-m-cell">
                <span>变异系数 / 均匀度</span>
                <strong>
                  {{ hasFinite(activeReportStats?.cv) ? `${(Number(activeReportStats.cv) * 100).toFixed(1)}%` : '--' }}
                  <small v-if="hasFinite(activeReportStats?.cv)">(均度 {{ formatUniformityFromStats(activeReportStats) }})</small>
                </strong>
              </div>
              <div class="rep-m-cell">
                <span>极值区间 (Min ~ Max)</span>
                <strong>{{ formatNum(activeReportStats?.min) }} ~ {{ formatNum(activeReportStats?.max) }}</strong>
              </div>
              <div class="rep-m-cell">
                <span>分位区间 (P10 ~ P90)</span>
                <strong>{{ formatNum(activeReportStats?.p10) }} ~ {{ formatNum(activeReportStats?.p90) }}</strong>
              </div>
              <div class="rep-m-cell">
                <span>植被覆盖占比</span>
                <strong>{{ hasFinite(activeReportStats?.vegetation_ratio) ? `${Number(activeReportStats.vegetation_ratio).toFixed(1)}%` : '--' }}</strong>
              </div>
              <div class="rep-m-cell">
                <span>有效统计像元数</span>
                <strong>{{ activeReportStats?.valid_pixels ? Number(activeReportStats.valid_pixels).toLocaleString() : '--' }}</strong>
              </div>
            </div>
          </div>
        </div>

        <!-- Per-Field Zonal Summary List -->
        <div v-if="reportJob.result?.field_results?.length > 0" class="rep-zonal-box">
          <div class="rep-sec-title">已自动空间关联并写入时序库的地块明细 ({{ reportJob.result.field_results.length }})</div>
          <div class="rep-zonal-list">
            <div v-for="fr in reportJob.result.field_results" :key="fr.field_id" class="rep-zonal-row">
              <strong>{{ fr.field_name || getFieldDisplayName(fr.field_id) }}</strong>
              <a-tag :color="matchMethodMeta(fr.match_method).color" class="mb-0">
                {{ matchMethodMeta(fr.match_method).label }}
              </a-tag>
              <span class="text-muted">样本 {{ fr.sample_count || 1 }} 景</span>
              <span class="num-mono">均值 <strong>{{ formatNum(fr.stats?.mean) }}</strong> ± {{ formatNum(fr.stats?.std) }}</span>
              <span v-if="hasFinite(fr.stats?.vegetation_ratio)" class="num-mono">
                覆盖度 {{ Number(fr.stats.vegetation_ratio).toFixed(1) }}%
              </span>
              <a-button
                type="link"
                size="small"
                style="margin-left: auto"
                @click="reportModalVisible = false; jumpFromSpatialToTimeSeries(fr.field_id, reportJob.result?.index_type || reportJob.index_type)"
              >
                查看该地块时序曲线 →
              </a-button>
            </div>
          </div>
        </div>

        <!-- Manual Archive / Bind Any Completed Job to Field Time-Series -->
        <div class="rep-bind-card">
          <div class="rep-sec-title">
            <NodeIndexOutlined style="color: var(--agy-primary)" />
            手动归档 / 补充绑定该成果至地块时序库（支持历史任务回溯建档）
          </div>
          <div class="rep-bind-row">
            <a-select
              v-model:value="bindJobForm.fieldId"
              placeholder="选择目标地块"
              style="width: 190px"
              :options="fieldSelectOptions"
            />
            <input v-model="bindJobForm.observationDate" type="date" class="agy-date-input" style="width: 150px" />
            <a-auto-complete
              v-model:value="bindJobForm.growthStage"
              :options="GROWTH_STAGE_OPTIONS"
              placeholder="作物生育期（如：拔节期）"
              style="width: 170px"
            />
            <a-input
              v-model:value="bindJobForm.notes"
              placeholder="备注说明（可选）"
              style="flex: 1; min-width: 120px"
            />
            <a-button type="primary" :loading="bindingJobLoading" @click="handleManualBindJobToTimeSeries">
              一键归档并查看趋势 →
            </a-button>
          </div>
        </div>
      </div>
    </a-modal>

    <!-- 2. Single Time-Series Record Preview Modal -->
    <a-modal
      v-model:open="recordPreviewVisible"
      :title="previewingRecord ? `${getFieldDisplayName(previewingRecord.fieldId)} · ${previewingRecord.observationDate} (${previewingRecord.indexName})` : '期次成果详情'"
      width="780px"
      centered
      :footer="null"
    >
      <div v-if="previewingRecord" class="rec-prev-body">
        <div v-if="previewingRecord.previewPngPath" class="rec-prev-img-box">
          <a-spin v-if="thumbLoadingMap[previewingRecord.previewPngPath]" />
          <img
            v-else-if="thumbDataUrlMap[previewingRecord.previewPngPath]"
            :src="thumbDataUrlMap[previewingRecord.previewPngPath]"
            alt="Record Preview"
            class="rec-prev-img"
          />
        </div>
        <div v-if="previewingRecord.histogram?.counts?.length" class="mt-3">
          <HistogramMiniChart
            :histogram="previewingRecord.histogram"
            :mean="previewingRecord.stats?.mean"
            :unit="previewingRecord.unit || ''"
          />
        </div>
        <div class="rep-metrics-grid mt-3">
          <div class="rep-m-cell"><span>观测日期 / 生育期</span><strong>{{ previewingRecord.observationDate }} · {{ previewingRecord.growthStage || '未标注' }}</strong></div>
          <div class="rep-m-cell"><span>均值 ± 标准差</span><strong>{{ formatNum(previewingRecord.stats?.mean) }} ± {{ formatNum(previewingRecord.stats?.std) }} {{ previewingRecord.unit || '' }}</strong></div>
          <div class="rep-m-cell"><span>极值区间 (Min ~ Max)</span><strong>{{ formatNum(previewingRecord.stats?.min) }} ~ {{ formatNum(previewingRecord.stats?.max) }}</strong></div>
          <div class="rep-m-cell"><span>植被覆盖度 / 均匀度</span><strong>{{ hasFinite(previewingRecord.stats?.vegetation_ratio) ? `${Number(previewingRecord.stats.vegetation_ratio).toFixed(1)}%` : '--' }} / {{ formatUniformityFromStats(previewingRecord.stats) }}</strong></div>
        </div>
        <div v-if="previewingRecord.notes" class="rec-notes-line">
          备注：{{ previewingRecord.notes }}
        </div>
        <div class="rec-prev-foot">
          <a-space>
            <a-button
              v-if="previewingRecord.previewPngPath"
              size="small"
              type="primary"
              ghost
              @click="store.openOutputFile(previewingRecord.previewPngPath)"
            >
              打开 PNG 图件
            </a-button>
            <a-button
              v-if="previewingRecord.resultTifPath"
              size="small"
              @click="store.openOutputFile(previewingRecord.resultTifPath)"
            >
              打开结果 TIF
            </a-button>
            <a-button size="small" @click="recordPreviewVisible = false; openEditRecordModal(previewingRecord)">
              编辑该期记录
            </a-button>
          </a-space>
        </div>
      </div>
    </a-modal>

    <!-- 3. Manual Entry / Edit Time-Series Record Modal -->
    <a-modal
      v-model:open="tsFormModalVisible"
      :title="tsFormMode === 'create' ? '手动录入地块期次农情/实测数据' : '编辑地块时序期次记录'"
      width="580px"
      ok-text="保存记录"
      cancel-text="取消"
      :confirm-loading="tsFormSaving"
      @ok="handleSaveTsFormModal"
    >
      <a-form layout="vertical" class="mt-2">
        <a-row :gutter="12">
          <a-col :span="12">
            <a-form-item label="所属地块" required>
              <a-select
                v-model:value="tsForm.fieldId"
                placeholder="选择地块"
                :options="fieldSelectOptions"
              />
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="观测 / 采样日期" required>
              <input v-model="tsForm.observationDate" type="date" class="agy-date-input" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-row :gutter="12">
          <a-col :span="12">
            <a-form-item label="作物生育期">
              <a-auto-complete
                v-model:value="tsForm.growthStage"
                :options="GROWTH_STAGE_OPTIONS"
                placeholder="选择或输入生育期"
              />
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="农情指标类型" required>
              <a-select
                v-model:value="tsForm.indexType"
                :disabled="tsFormMode === 'edit'"
                @change="handleTsFormIndexChange"
              >
                <a-select-opt-group label="光谱植被指数">
                  <a-select-option v-for="(info, k) in DEFAULT_PRESETS" :key="k" :value="k">
                    {{ info.name }} ({{ info.description }})
                  </a-select-option>
                </a-select-opt-group>
                <a-select-opt-group label="农情定量参数 / 地面实测">
                  <a-select-option v-for="(m, k) in DEFAULT_AGRI_MODELS" :key="k" :value="k">
                    {{ m.shortTag }} ({{ m.name }})
                  </a-select-option>
                </a-select-opt-group>
              </a-select>
            </a-form-item>
          </a-col>
        </a-row>

        <a-row :gutter="12">
          <a-col :span="8">
            <a-form-item label="均值 (Mean) *" required>
              <a-input-number v-model:value="tsForm.mean" :step="0.01" style="width: 100%" placeholder="必填" />
            </a-form-item>
          </a-col>
          <a-col :span="8">
            <a-form-item label="标准差 (Std)">
              <a-input-number v-model:value="tsForm.std" :min="0" :step="0.01" style="width: 100%" placeholder="可选" />
            </a-form-item>
          </a-col>
          <a-col :span="8">
            <a-form-item label="植被覆盖占比 (%)">
              <a-input-number v-model:value="tsForm.vegetationRatio" :min="0" :max="100" :step="1" style="width: 100%" placeholder="0~100" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-row :gutter="12">
          <a-col :span="12">
            <a-form-item label="最小值 (Min，可选)">
              <a-input-number v-model:value="tsForm.min" :step="0.01" style="width: 100%" />
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="最大值 (Max，可选)">
              <a-input-number v-model:value="tsForm.max" :step="0.01" style="width: 100%" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-form-item label="农艺观测备注" class="mb-0">
          <a-textarea
            v-model:value="tsForm.notes"
            :rows="2"
            placeholder="例如：手持 SPAD-502 五点取样均值、追施拔节肥后第7天复测..."
          />
        </a-form-item>
      </a-form>
    </a-modal>

    <!-- 4. Multi-Date Visual Curtain / Side-by-Side Comparison Modal -->
    <ImageCompareModal
      v-model:open="compareModalOpen"
      :left-record="compareLeftRecord"
      :right-record="compareRightRecord"
      :all-records="projectStore.currentProjectTimeSeries"
      :fields-map="fieldsNameMap"
    />
  </div>
</template>

<script setup>
import { ref, reactive, shallowRef, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { message } from 'ant-design-vue'
import AMapLoader from '@amap/amap-jsapi-loader'
import {
  ExperimentOutlined,
  EnvironmentOutlined,
  LineChartOutlined,
  CloudOutlined,
  UploadOutlined,
  FunctionOutlined,
  ThunderboltOutlined,
  ReloadOutlined,
  RightOutlined,
  LeftOutlined,
  PictureOutlined,
  FileOutlined,
  FileTextOutlined,
  FileImageOutlined,
  FolderOpenOutlined,
  UnorderedListOutlined,
  InboxOutlined,
  CloseOutlined,
  CloseCircleOutlined,
  DeleteOutlined,
  SearchOutlined,
  WarningOutlined,
  SendOutlined,
  AimOutlined,
  EditOutlined,
  CheckCircleOutlined,
  PlusOutlined,
  DownloadOutlined,
  ColumnWidthOutlined,
  GlobalOutlined,
  RobotOutlined,
  DatabaseOutlined,
  NodeIndexOutlined,
  RadarChartOutlined,
  HeatMapOutlined,
  CalendarOutlined,
  TagOutlined,
  EyeOutlined,
  ArrowRightOutlined,
  CompassOutlined,
  SlidersOutlined
} from '@ant-design/icons-vue'

import { useAnalysisStore } from '../stores/analysis'
import { useProjectStore, GROWTH_STAGE_OPTIONS, DATASET_TYPE_META } from '../stores/project'
import HistogramMiniChart from '../components/analysis/HistogramMiniChart.vue'
import TimeSeriesChart from '../components/analysis/TimeSeriesChart.vue'
import ImageCompareModal from '../components/analysis/ImageCompareModal.vue'

const router = useRouter()
const route = useRoute()
const store = useAnalysisStore()
const projectStore = useProjectStore()

// ==================== Constants & Built-in Definitions ====================

const DEFAULT_PRESETS = {
  ndvi: {
    name: 'NDVI',
    description: '归一化植被指数',
    formula_display: '(NIR - Red) / (NIR + Red)',
    colormap: 'RdYlGn'
  },
  ndre: {
    name: 'NDRE',
    description: '归一化红边指数',
    formula_display: '(NIR - RedEdge) / (NIR + RedEdge)',
    colormap: 'RdYlGn'
  },
  gndvi: {
    name: 'GNDVI',
    description: '绿光归一化植被指数',
    formula_display: '(NIR - Green) / (NIR + Green)',
    colormap: 'RdYlGn'
  },
  evi: {
    name: 'EVI',
    description: '增强植被指数',
    formula_display: '2.5×(NIR-Red)/(NIR+6×Red-7.5×Blue+1)',
    colormap: 'RdYlGn'
  },
  savi: {
    name: 'SAVI',
    description: '土壤调节植被指数',
    formula_display: '1.5×(NIR - Red) / (NIR + Red + 0.5)',
    colormap: 'RdYlGn'
  },
  osavi: {
    name: 'OSAVI',
    description: '优化土壤调节指数',
    formula_display: '1.16×(NIR - Red) / (NIR + Red + 0.16)',
    colormap: 'RdYlGn'
  },
  cire: {
    name: 'CIre',
    description: '红边叶绿素指数',
    formula_display: '(NIR / RedEdge) - 1',
    colormap: 'YlGn'
  },
  mcari: {
    name: 'MCARI',
    description: '改进叶绿素吸收比值',
    formula_display: '((RE-R)-0.2×(RE-G))×(RE/R)',
    colormap: 'YlOrRd'
  },
  ndwi: {
    name: 'NDWI',
    description: '冠层水分/水体指数',
    formula_display: '(Green - NIR) / (Green + NIR)',
    colormap: 'Spectral'
  },
  exg: {
    name: 'ExG',
    description: '超绿植被指数',
    formula_display: '2×Green - Red - Blue',
    colormap: 'Greens'
  },
  ccci: {
    name: 'CCCI',
    description: '冠层叶绿素含量指数',
    formula_display: 'NDRE / NDVI',
    colormap: 'YlOrRd'
  }
}

const DEFAULT_AGRI_MODELS = {
  spad: {
    shortTag: 'SPAD 叶绿素',
    name: 'SPAD 冠层叶绿素估算',
    unit: 'SPAD',
    description: '融合红边指数 CIre 与 NDRE 定量反演作物冠层相对叶绿素含量，适用于拔节至灌浆期追肥诊断。',
    formula_display: 'SPAD = f(CIre, NDRE) 红边经验反演模型',
    colormap: 'YlGn',
    badgeBg: '#e9f5ee',
    badgeColor: '#1f5c41'
  },
  lai: {
    shortTag: 'LAI 叶面积',
    name: 'LAI 叶面积指数反演',
    unit: 'm²/m²',
    description: '结合 EVI 与 OSAVI 抑制土壤背景干扰与高密度冠层饱和效应，反演单位地表面积绿叶总面积。',
    formula_display: 'LAI = f(EVI, OSAVI) 冠层结构反演模型',
    colormap: 'Greens',
    badgeBg: '#ecfdf5',
    badgeColor: '#047857'
  },
  fvc: {
    shortTag: 'FVC 覆盖度',
    name: 'FVC 植被覆盖度提取',
    unit: '%',
    description: '基于 NDVI 像元二分模型自适应标定纯裸土与纯植被端元，提取作物垂直投影覆盖百分比。',
    formula_display: 'FVC = (NDVI - NDVIsoil) / (NDVIveg - NDVIsoil)',
    colormap: 'RdYlGn',
    badgeBg: '#f0fdf4',
    badgeColor: '#15803d'
  },
  nni: {
    shortTag: 'NNI 氮营养',
    name: 'NNI 氮素营养指数诊断',
    unit: 'NNI',
    description: '耦合冠层叶绿素浓度 (CCCI) 与生物量指标评估植株氮素丰缺水平（<0.9 亏缺，0.9~1.1 适宜）。',
    formula_display: 'NNI = N_actual(CCCI, NDRE) / N_critical',
    colormap: 'RdYlGn',
    badgeBg: '#eff6ff',
    badgeColor: '#1d4ed8'
  },
  vigor_zone: {
    shortTag: '五级处方图',
    name: '长势五级处方图分类',
    unit: '等级',
    description: '对田间有效冠层像元按分位数聚类划分为「弱苗/低值 → 偏弱 → 中等 → 良好 → 旺长」5 级农事管理分区。',
    formula_display: 'Zone 1..5 = QuantileClassify(NDVI, RedEdge)',
    colormap: 'RdYlGn',
    badgeBg: '#fef3c7',
    badgeColor: '#b45309'
  }
}

const COLORMAP_OPTIONS = [
  { value: 'RdYlGn', label: '红黄绿农情', gradient: 'linear-gradient(90deg, #d73027, #fee08b, #1a9850)' },
  { value: 'YlGn', label: '浅黄-深绿', gradient: 'linear-gradient(90deg, #ffffcc, #78c679, #006837)' },
  { value: 'Greens', label: '翠绿覆盖', gradient: 'linear-gradient(90deg, #f7fcf5, #74c476, #00441b)' },
  { value: 'Viridis', label: '科研感知', gradient: 'linear-gradient(90deg, #440154, #21918c, #fde725)' },
  { value: 'Spectral', label: '全光谱色阶', gradient: 'linear-gradient(90deg, #9e0142, #ffffbf, #3288bd)' },
  { value: 'YlOrRd', label: '黄橙红叶绿素', gradient: 'linear-gradient(90deg, #ffffb2, #fd8d3c, #bd0026)' }
]

const BAND_BUTTONS = [
  { label: 'Blue', value: 'blue', wave: '475nm', color: '#2563eb' },
  { label: 'Green', value: 'green', wave: '560nm', color: '#16a34a' },
  { label: 'Red', value: 'red', wave: '668nm', color: '#dc2626' },
  { label: 'RedEdge', value: 'rededge', wave: '717nm', color: '#db2777' },
  { label: 'NIR', value: 'nir', wave: '840nm', color: '#7c3aed' }
]

const OP_BUTTONS = [
  { label: '+', value: ' + ' },
  { label: '−', value: ' - ' },
  { label: '×', value: ' * ' },
  { label: '÷', value: ' / ' },
  { label: '(', value: '(' },
  { label: ')', value: ')' },
  { label: '**', value: '**' }
]

const FN_BUTTONS = [
  { label: 'abs()', value: 'abs()' },
  { label: 'sqrt()', value: 'np.sqrt()' },
  { label: 'log()', value: 'np.log()' },
  { label: 'exp()', value: 'np.exp()' },
  { label: '0.16', value: '0.16' },
  { label: '0.5', value: '0.5' },
  { label: '1.5', value: '1.5' },
  { label: '2.5', value: '2.5' }
]

const SERIES_PALETTE = ['#2d6a4f', '#2563eb', '#d97706', '#7c3aed', '#e11d48', '#0891b2']

// ==================== Sub-Navigation & Global UI State ====================

const activeSubView = ref('timeseries')
const jobQueueCollapsed = ref(false)
const jobFilter = ref('all')
const isStartingService = ref(false)
const isSubmitting = ref(false)
const formulaRef = ref(null)

const subNavItems = computed(() => [
  {
    key: 'timeseries',
    label: '地块时序长势分析',
    desc: '多期演变曲线与卷帘对比',
    icon: LineChartOutlined,
    badge: projectStore.currentProjectTimeSeries.length
  },
  {
    key: 'spectral',
    label: '光谱指数计算器',
    desc: '单景 / 批量 / 项目数据集',
    icon: FunctionOutlined,
    badge: null
  },
  {
    key: 'agrimodel',
    label: '农情反演与AI模型',
    desc: 'SPAD / LAI / FVC / 云模型',
    icon: ExperimentOutlined,
    badge: null
  },
  {
    key: 'spatial_map',
    label: '地块空间农情分布图',
    desc: 'AMap 地块长势专题染色图',
    icon: HeatMapOutlined,
    badge: null
  }
])

const showRightJobQueue = computed(() =>
  activeSubView.value === 'spectral' || activeSubView.value === 'agrimodel'
)

// ==================== Project-Scoped Fields & Helpers ====================

const projectFields = computed(() => {
  const pid = projectStore.activeProjectId
  if (!pid) return store.fields
  return store.fields.filter(f => !f.projectId || f.projectId === pid)
})

const fieldsNameMap = computed(() => {
  const map = {}
  for (const f of store.fields) {
    map[f.id] = f.name || f.fieldNumber || `地块#${f.id}`
  }
  return map
})

const fieldSelectOptions = computed(() =>
  projectFields.value.map(f => ({
    value: f.id,
    label: `${f.name || f.fieldNumber || `地块#${f.id}`}${f.cropType ? ` (${f.cropType})` : ''}`
  }))
)

function getFieldDisplayName(fieldId) {
  if (!fieldId) return '未绑定地块'
  return fieldsNameMap.value[fieldId] || `地块#${fieldId}`
}

const mergedPresetOptions = computed(() => {
  const out = { ...DEFAULT_PRESETS }
  for (const [k, v] of Object.entries(store.presets || {})) {
    out[k] = { ...(out[k] || {}), ...v }
  }
  return out
})

const mergedAgriModels = computed(() => {
  const out = {}
  for (const [k, v] of Object.entries(DEFAULT_AGRI_MODELS)) {
    out[k] = { ...v, ...(store.agriModels?.[k] || {}) }
  }
  return out
})

// ==================== Shared Input & Field Binding State ====================

const todayStr = () => new Date().toISOString().slice(0, 10)

const inputConfig = reactive({
  mode: 'dataset', // 'dataset' | 'single' | 'batch'
  datasetId: null,
  tifPath: '',
  tifPaths: [],
  fieldMatchMode: 'auto', // 'auto' | 'manual' | 'none'
  targetFieldId: null,
  observationDate: todayStr(),
  growthStage: '',
  customOutputDir: ''
})

const spectralForm = reactive({
  indexMode: 'preset', // 'preset' | 'custom'
  presetIndex: 'ndvi',
  customIndexName: '',
  customFormula: '',
  colormap: 'RdYlGn',
  outputBasename: ''
})

const agriSubTab = ref('local') // 'local' | 'cloud'
const selectedAgriKey = ref('spad')
const agriColormap = ref('YlGn')

const selectedDataset = computed(() =>
  projectStore.analyzableDatasets.find(d => d.id === inputConfig.datasetId) || null
)

function datasetTypeMeta(type) {
  return DATASET_TYPE_META[type] || { label: type || '数据集', color: 'default' }
}

function getDatasetImageCount(ds) {
  if (!ds) return 0
  return ds.stackedTifCount || ds.captureCount || ds.totalTifFiles || ds.rawCaptureCount || 0
}

function getDatasetGeoLabel(ds) {
  if (!ds) return '未知坐标'
  if (ds.hasGeoReference) return '含 GeoTIFF 地理参考（支持多边形掩膜）'
  if (ds.hasGpsExif) return '含 EXIF GPS 经纬度（支持落入匹配）'
  return '未检测到空间坐标（建议指定目标地块）'
}

function applyDatasetAutoFill(datasetId) {
  const ds = projectStore.analyzableDatasets.find(d => d.id === Number(datasetId))
  if (!ds) return
  if (ds.acquisitionDate) {
    inputConfig.observationDate = ds.acquisitionDate
  }
  if (ds.growthStage) {
    inputConfig.growthStage = ds.growthStage
  }
  if (ds.fieldId) {
    inputConfig.targetFieldId = Number(ds.fieldId)
  }
}

function handleDatasetSelectChange(datasetId) {
  applyDatasetAutoFill(datasetId)
}

function extractDateFromFilename(filePath) {
  if (!filePath) return null
  const name = getBasename(filePath)
  const m = name.match(/(20\d{2})[-_]?([01]\d)[-_]?([0-3]\d)/)
  if (!m) return null
  return `${m[1]}-${m[2]}-${m[3]}`
}

function computeDefaultOutputDir(metricKey) {
  if (inputConfig.customOutputDir) return inputConfig.customOutputDir
  const safeDate = (inputConfig.observationDate || todayStr()).replace(/[^0-9-]/g, '')
  const safeKey = String(metricKey || 'ndvi').toLowerCase().replace(/[^a-z0-9_]/g, '')
  const folderName = `${safeDate}_${safeKey}`

  if (projectStore.projectDirs?.analysisDir) {
    const base = projectStore.projectDirs.analysisDir
    const sep = base.includes('\\') ? '\\' : '/'
    return `${base.replace(/[\\/]+$/, '')}${sep}${folderName}`
  }

  // Fallback alongside selected dataset or TIF if user has no active project
  let refPath = ''
  if (inputConfig.mode === 'dataset' && selectedDataset.value) {
    refPath = selectedDataset.value.directoryPath || selectedDataset.value.targetPath || ''
  } else if (inputConfig.mode === 'single' && inputConfig.tifPath) {
    refPath = inputConfig.tifPath
  } else if (inputConfig.mode === 'batch' && inputConfig.tifPaths.length > 0) {
    refPath = inputConfig.tifPaths[0]
  }

  if (refPath) {
    const sep = refPath.includes('\\') ? '\\' : '/'
    const dir = /\.(tif|tiff)$/i.test(refPath)
      ? refPath.replace(/[\\/][^\\/]+$/, '')
      : refPath.replace(/[\\/]+$/, '')
    return `${dir}${sep}analysis_${folderName}`
  }

  return ''
}

const effectiveSpectralOutputDir = computed(() => {
  const key = spectralForm.indexMode === 'preset' ? spectralForm.presetIndex : 'custom'
  return computeDefaultOutputDir(key)
})

const effectiveAgriOutputDir = computed(() => computeDefaultOutputDir(selectedAgriKey.value))

function handlePickPreset(key, info) {
  spectralForm.presetIndex = key
  if (info?.colormap) {
    spectralForm.colormap = info.colormap
  }
}

function handleSelectLocalAgriModel(key, modelMeta) {
  selectedAgriKey.value = key
  if (modelMeta?.colormap) {
    agriColormap.value = modelMeta.colormap
  }
}

function insertFormula(text) {
  const textarea =
    formulaRef.value?.$el?.querySelector?.('textarea') ||
    formulaRef.value?.resizableTextArea?.textArea
  if (!textarea) {
    spectralForm.customFormula += text
    return
  }

  const start = textarea.selectionStart ?? spectralForm.customFormula.length
  const end = textarea.selectionEnd ?? start
  const before = spectralForm.customFormula.slice(0, start)
  const after = spectralForm.customFormula.slice(end)

  const parenMatch = text.match(/^(.+)\(\)$/)
  let cursorPos
  if (parenMatch) {
    spectralForm.customFormula = before + text + after
    cursorPos = start + text.length - 1
  } else {
    spectralForm.customFormula = before + text + after
    cursorPos = start + text.length
  }

  requestAnimationFrame(() => {
    textarea.focus()
    textarea.setSelectionRange(cursorPos, cursorPos)
  })
}

async function handleSelectSingleTif() {
  const r = await window.electronAPI?.analysis?.selectTifFile?.()
  if (r?.success && r.filePath) {
    inputConfig.tifPath = r.filePath
    const guessedDate = extractDateFromFilename(r.filePath)
    if (guessedDate) inputConfig.observationDate = guessedDate
  }
}

async function handleSelectBatchTifs() {
  const r = await window.electronAPI?.analysis?.selectTifFiles?.()
  if (r?.success && Array.isArray(r.filePaths) && r.filePaths.length > 0) {
    inputConfig.tifPaths = r.filePaths
    const guessedDate = extractDateFromFilename(r.filePaths[0])
    if (guessedDate) inputConfig.observationDate = guessedDate
  }
}

async function handleSelectCustomOutputDir() {
  const r = await window.electronAPI?.analysis?.selectOutputDirectory?.()
  if (r?.success && r.directory) {
    inputConfig.customOutputDir = r.directory
  }
}

// ==================== Unified Submit Handler (Spectral & AgriModel) ====================

async function handleSubmitAnalysis(analysisMode = 'spectral') {
  // 1. Validate Input Source
  let tifPath = undefined
  let tifPaths = undefined
  let inputDirectory = undefined
  let datasetId = null

  if (inputConfig.mode === 'dataset') {
    if (!selectedDataset.value) {
      return message.warning('请先选择一个项目数据集，或切换为单张/多张 TIF 模式')
    }
    datasetId = selectedDataset.value.id
    const target = selectedDataset.value.targetPath || selectedDataset.value.directoryPath || ''
    if (!target) {
      return message.warning('所选数据集路径为空，请先检查数据集目录')
    }
    if (/\.(tif|tiff)$/i.test(target)) {
      tifPath = target
    } else {
      inputDirectory = target
    }
  } else if (inputConfig.mode === 'single') {
    if (!inputConfig.tifPath) {
      return message.warning('请先浏览选择一张 5 波段 TIF 影像文件')
    }
    tifPath = inputConfig.tifPath
  } else {
    if (!inputConfig.tifPaths || inputConfig.tifPaths.length === 0) {
      return message.warning('请先批量选择至少一张 5 波段 TIF 影像文件')
    }
    tifPaths = JSON.parse(JSON.stringify(inputConfig.tifPaths))
    tifPath = tifPaths[0]
  }

  // 2. Validate Index / Model
  let indexType = 'ndvi'
  let indexName = 'NDVI'
  let customFormula = ''
  let colormap = 'RdYlGn'
  let outputDir = ''
  let outputBasename = undefined

  if (analysisMode === 'spectral') {
    if (spectralForm.indexMode === 'preset') {
      indexType = spectralForm.presetIndex
      indexName = mergedPresetOptions.value[indexType]?.name || indexType.toUpperCase()
    } else {
      if (!spectralForm.customFormula.trim()) {
        return message.warning('请输入自定义光谱波段运算公式')
      }
      indexType = 'custom'
      indexName = spectralForm.customIndexName.trim() || 'Custom'
      customFormula = spectralForm.customFormula.trim()
    }
    colormap = spectralForm.colormap
    outputDir = effectiveSpectralOutputDir.value
    outputBasename = spectralForm.outputBasename.trim() || undefined
  } else {
    indexType = selectedAgriKey.value
    indexName = mergedAgriModels.value[indexType]?.shortTag || indexType.toUpperCase()
    colormap = agriColormap.value
    outputDir = effectiveAgriOutputDir.value
  }

  if (!outputDir) {
    return message.warning('请先选择成果输出目录')
  }

  // 3. Validate Field Binding
  if (inputConfig.fieldMatchMode === 'manual' && !inputConfig.targetFieldId) {
    return message.warning('「指定目标地块」模式下请选择要归属的目标地块')
  }

  const plainFields =
    inputConfig.fieldMatchMode === 'none'
      ? []
      : JSON.parse(
          JSON.stringify(
            projectFields.value.map(f => ({
              id: f.id,
              name: f.name || f.fieldNumber || `地块#${f.id}`,
              fieldNumber: f.fieldNumber || '',
              coordinates: f.coordinates || []
            }))
          )
        )

  isSubmitting.value = true
  try {
    const res = await store.submitJob({
      projectId: projectStore.activeProjectId,
      datasetId,
      tifPath,
      tifPaths,
      inputDirectory,
      analysisMode,
      indexType,
      indexName,
      customFormula,
      colormap,
      outputDir,
      outputBasename,
      fields: plainFields,
      fieldMatchMode: inputConfig.fieldMatchMode,
      targetFieldId: inputConfig.fieldMatchMode === 'none' ? null : (inputConfig.targetFieldId ?? null),
      observationDate: inputConfig.observationDate || todayStr(),
      growthStage: inputConfig.growthStage || ''
    })

    if (res?.success) {
      message.success(`已提交「${indexName}」分析任务，完成后将自动更新结果队列`)
      jobQueueCollapsed.value = false
      startPolling()
    } else {
      message.error(`提交任务失败：${res?.error || '未知错误'}`)
    }
  } catch (err) {
    message.error(`提交任务异常：${err.message || err}`)
  } finally {
    isSubmitting.value = false
  }
}

// ==================== Cloud AI Catalog Helpers ====================

const modelSearch = ref('')
const modelTypeFilter = ref('')
let modelsLoadedOnce = false

function switchToCloudModels() {
  agriSubTab.value = 'cloud'
  if (!modelsLoadedOnce && store.models.length === 0) {
    modelsLoadedOnce = true
    store.loadModels()
  }
}

const filteredModels = computed(() => {
  let list = store.models || []
  if (modelTypeFilter.value) {
    list = list.filter(m => m.modelType === modelTypeFilter.value)
  }
  if (modelSearch.value.trim()) {
    const kw = modelSearch.value.trim().toLowerCase()
    list = list.filter(
      m =>
        String(m.modelName || '').toLowerCase().includes(kw) ||
        String(m.modelDescription || '').toLowerCase().includes(kw)
    )
  }
  return list
})

function modelTypeColor(type) {
  return { classic: 'blue', 'DL Model': 'purple', detection: 'orange' }[type] || 'default'
}

function parseFormats(str) {
  if (!str) return ['TIF']
  return String(str).split(/[,/]/).map(s => s.trim()).filter(Boolean)
}

function mapCloudModelToLocalPipeline(cloudModel) {
  const text = `${cloudModel?.modelName || ''} ${cloudModel?.modelDescription || ''}`.toLowerCase()
  let targetKey = 'vigor_zone'
  if (text.includes('叶绿素') || text.includes('spad') || text.includes('chlorophyll')) {
    targetKey = 'spad'
  } else if (text.includes('叶面积') || text.includes('lai') || text.includes('生物量')) {
    targetKey = 'lai'
  } else if (text.includes('覆盖度') || text.includes('fvc') || text.includes('出苗') || text.includes('苗情')) {
    targetKey = 'fvc'
  } else if (text.includes('氮') || text.includes('营养') || text.includes('nni') || text.includes('追肥')) {
    targetKey = 'nni'
  }

  handleSelectLocalAgriModel(targetKey, mergedAgriModels.value[targetKey])
  agriSubTab.value = 'local'
  message.success(`已为您映射至本地可执行模型：「${mergedAgriModels.value[targetKey]?.name}」`)
}

// ==================== Job Queue, Polling & Enriched Report Modal ====================

let pollTimer = null

function startPolling() {
  if (pollTimer) return
  pollTimer = setInterval(async () => {
    for (const job of store.pendingJobs) {
      if (job.job_id) {
        await store.pollJobStatus(job.job_id)
      }
    }
  }, 1800)
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

watch(
  () => store.pendingJobs.length,
  n => (n > 0 ? startPolling() : stopPolling())
)

const projectScopedJobs = computed(() => {
  const pid = projectStore.activeProjectId
  if (!pid) return store.sortedJobs
  return store.sortedJobs.filter(j => !j.project_id || j.project_id === pid)
})

const jobFilterTabs = computed(() => {
  const all = projectScopedJobs.value
  return [
    { key: 'all', label: '全部', count: all.length },
    { key: 'running', label: '进行中', count: all.filter(j => j.status === 'pending' || j.status === 'running').length },
    { key: 'completed', label: '已完成', count: all.filter(j => j.status === 'completed').length }
  ]
})

const filteredQueueJobs = computed(() => {
  const all = projectScopedJobs.value
  if (jobFilter.value === 'running') {
    return all.filter(j => j.status === 'pending' || j.status === 'running')
  }
  if (jobFilter.value === 'completed') {
    return all.filter(j => j.status === 'completed')
  }
  return all
})

function getJobBatchCount(job) {
  return job?.result?.batch_count || job?.result?.processed_count || job?.result?.item_count || job?.tif_paths?.length || 1
}

function getJobArchivedFieldCount(job) {
  if (!job) return 0
  const fromResult = job.result?.field_results?.filter(fr => fr.field_id)?.length || 0
  if (fromResult > 0) return fromResult
  if (job.job_id) {
    const inDb = projectStore.currentProjectTimeSeries.filter(r => r.analysisJobId === job.job_id).length
    if (inDb > 0) return inDb
  }
  return 0
}

function jumpToJobTimeSeries(job) {
  const firstFieldId =
    job.result?.field_results?.[0]?.field_id ||
    projectStore.currentProjectTimeSeries.find(r => r.analysisJobId === job.job_id)?.fieldId
  if (firstFieldId) {
    tsPrimaryFieldId.value = Number(firstFieldId)
  }
  const idx = job.result?.index_type || job.index_type
  if (idx) tsSelectedIndex.value = String(idx).toLowerCase()
  activeSubView.value = 'timeseries'
}

// Report Modal State
const reportModalVisible = ref(false)
const reportJob = ref(null)
const reportScopeKey = ref('global')
const reportSelectedFieldResult = ref(null)
const reportPngUrl = ref('')
const reportPngLoading = ref(false)
const reportPngError = ref('')

const bindJobForm = reactive({
  fieldId: null,
  observationDate: todayStr(),
  growthStage: '',
  notes: ''
})
const bindingJobLoading = ref(false)

const activeReportStats = computed(() => {
  if (reportScopeKey.value !== 'global' && reportSelectedFieldResult.value?.stats) {
    return reportSelectedFieldResult.value.stats
  }
  return reportJob.value?.result?.stats || null
})

const activeReportHistogram = computed(() => {
  if (reportScopeKey.value !== 'global' && reportSelectedFieldResult.value?.histogram) {
    return reportSelectedFieldResult.value.histogram
  }
  return reportJob.value?.result?.histogram || null
})

const activeReportPngPath = computed(() => {
  if (reportScopeKey.value !== 'global' && reportSelectedFieldResult.value?.png_path) {
    return reportSelectedFieldResult.value.png_path
  }
  return reportJob.value?.result?.png_path || null
})

const activeReportTifPath = computed(() => {
  if (reportScopeKey.value !== 'global' && reportSelectedFieldResult.value?.tif_path) {
    return reportSelectedFieldResult.value.tif_path
  }
  return reportJob.value?.result?.tif_path || null
})

async function loadReportPreviewPng(pngPath) {
  reportPngUrl.value = ''
  reportPngError.value = ''
  if (!pngPath) return
  reportPngLoading.value = true
  try {
    const r = await window.electronAPI?.analysis?.readFileAsBase64?.(pngPath)
    if (r?.success && r.data) {
      reportPngUrl.value = `data:${r.mimeType || 'image/png'};base64,${r.data}`
    } else {
      reportPngError.value = r?.error || '预览图文件不存在'
    }
  } catch (e) {
    reportPngError.value = e.message
  } finally {
    reportPngLoading.value = false
  }
}

function selectReportScope(scopeKey, fieldRes = null) {
  reportScopeKey.value = scopeKey
  reportSelectedFieldResult.value = fieldRes
  loadReportPreviewPng(fieldRes?.png_path || reportJob.value?.result?.png_path)
}

function openJobReportModal(job) {
  reportJob.value = job
  reportScopeKey.value = 'global'
  reportSelectedFieldResult.value = null

  bindJobForm.fieldId = job.field_id || projectFields.value[0]?.id || null
  bindJobForm.observationDate =
    job.observation_date ||
    (job.created_at ? String(job.created_at).slice(0, 10) : todayStr())
  bindJobForm.growthStage = job.growth_stage || ''
  bindJobForm.notes = ''

  reportModalVisible.value = true
  loadReportPreviewPng(job.result?.png_path)
}

async function handleManualBindJobToTimeSeries() {
  if (!reportJob.value?.result) return
  if (!bindJobForm.fieldId) {
    return message.warning('请先选择要绑定归档的目标地块')
  }
  if (!bindJobForm.observationDate) {
    return message.warning('请选择观测日期')
  }

  bindingJobLoading.value = true
  try {
    const job = reportJob.value
    const statsSnap = JSON.parse(JSON.stringify(activeReportStats.value || {}))
    const histSnap = activeReportHistogram.value
      ? JSON.parse(JSON.stringify(activeReportHistogram.value))
      : null

    const res = await projectStore.createTimeSeriesRecord({
      projectId: projectStore.activeProjectId,
      fieldId: Number(bindJobForm.fieldId),
      datasetId: job.dataset_id ?? null,
      analysisJobId: job.job_id || null,
      observationDate: bindJobForm.observationDate,
      growthStage: bindJobForm.growthStage || '',
      metricType: job.result.analysis_mode || job.analysis_mode || 'spectral',
      indexType: String(job.result.index_type || job.index_type || 'ndvi').toLowerCase(),
      indexName: job.result.index_name || job.index_name || 'NDVI',
      unit: job.result.unit || '',
      matchMethod: 'manual',
      sampleCount: getJobBatchCount(job),
      stats: statsSnap,
      histogram: histSnap,
      previewPngPath: activeReportPngPath.value || null,
      resultTifPath: activeReportTifPath.value || null,
      notes: bindJobForm.notes.trim()
    })

    if (res?.success) {
      message.success('已成功归档至地块时序库！正在跳转至时序趋势视图...')
      reportModalVisible.value = false
      tsPrimaryFieldId.value = Number(bindJobForm.fieldId)
      tsSelectedIndex.value = String(job.result.index_type || job.index_type || 'ndvi').toLowerCase()
      activeSubView.value = 'timeseries'
    } else {
      message.error(res?.error || '归档失败')
    }
  } finally {
    bindingJobLoading.value = false
  }
}

async function handleCancelJob(job) {
  if (!job.job_id) return
  const r = await store.cancelJob(job.job_id)
  r?.success ? message.success('已取消任务') : message.error('取消失败')
}

async function handleDeleteJob(job) {
  const r = await store.deleteJob(job.id, job.job_id)
  if (r?.success) message.success('任务记录已移除')
}

async function handleStartService() {
  isStartingService.value = true
  try {
    const ok = await store.startPythonService()
    if (ok) {
      message.success('Python 多光谱算法引擎已启动')
      await store.loadPresets()
    } else {
      message.error('引擎启动失败，请检查环境配置')
    }
  } finally {
    isStartingService.value = false
  }
}

// ==================== SUB-WORKSPACE A: Time-Series Logic ====================

const tsPrimaryFieldId = ref(null)
const tsCompareFieldIds = ref([])
const tsSelectedIndex = ref('ndvi')
const tsMultiMetricOverlay = ref(false)
const tsOverlayIndices = ref(['ndvi', 'ndre'])
const tsShowStdBand = ref(true)
const tsShowStageLabels = ref(true)
const tsTableScope = ref('filtered')

// Lazy Thumbnail Base64 Cache
const thumbDataUrlMap = reactive({})
const thumbLoadingMap = reactive({})

async function ensureThumbLoaded(filePath) {
  if (!filePath || thumbDataUrlMap[filePath] || thumbLoadingMap[filePath]) return
  thumbLoadingMap[filePath] = true
  try {
    const r = await window.electronAPI?.analysis?.readFileAsBase64?.(filePath)
    if (r?.success && r.data) {
      thumbDataUrlMap[filePath] = `data:${r.mimeType || 'image/png'};base64,${r.data}`
    }
  } catch {
    // Ignore missing local file silently
  } finally {
    thumbLoadingMap[filePath] = false
  }
}

const tsFieldOptions = computed(() => {
  const countByField = {}
  for (const r of projectStore.currentProjectTimeSeries) {
    countByField[r.fieldId] = (countByField[r.fieldId] || 0) + 1
  }
  return projectFields.value.map(f => {
    const cnt = countByField[f.id] || 0
    const baseName = f.name || f.fieldNumber || `地块#${f.id}`
    return {
      value: f.id,
      label: cnt > 0 ? `${baseName} (${cnt}期)` : baseName
    }
  })
})

const tsCompareFieldOptions = computed(() =>
  tsFieldOptions.value.filter(opt => opt.value !== tsPrimaryFieldId.value)
)

const STANDARD_METRICS = [
  { value: 'ndvi', label: 'NDVI · 归一化植被指数' },
  { value: 'ndre', label: 'NDRE · 归一化红边指数' },
  { value: 'gndvi', label: 'GNDVI · 绿光植被指数' },
  { value: 'evi', label: 'EVI · 增强植被指数' },
  { value: 'spad', label: 'SPAD · 冠层叶绿素' },
  { value: 'lai', label: 'LAI · 叶面积指数' },
  { value: 'fvc', label: 'FVC · 植被覆盖度' },
  { value: 'nni', label: 'NNI · 氮素营养指数' }
]

const tsAvailableMetricOptions = computed(() => {
  const map = new Map()
  // Put metrics that actually have records in the project at the top with count!
  const counts = {}
  const names = {}
  for (const r of projectStore.currentProjectTimeSeries) {
    const k = String(r.indexType || 'ndvi').toLowerCase()
    counts[k] = (counts[k] || 0) + 1
    if (r.indexName && !names[k]) names[k] = r.indexName
  }

  for (const [k, cnt] of Object.entries(counts)) {
    const stdMatch = STANDARD_METRICS.find(m => m.value === k)
    const baseLabel = stdMatch ? stdMatch.label : `${names[k] || k.toUpperCase()}`
    map.set(k, { value: k, label: `${baseLabel} (${cnt})` })
  }

  for (const m of STANDARD_METRICS) {
    if (!map.has(m.value)) {
      map.set(m.value, { value: m.value, label: m.label })
    }
  }
  return [...map.values()]
})

const activeMetricLabel = computed(() => {
  const k = String(tsSelectedIndex.value || 'ndvi').toLowerCase()
  return DEFAULT_PRESETS[k]?.name || DEFAULT_AGRI_MODELS[k]?.shortTag || k.toUpperCase()
})

// Auto-pick best default primary field & metric when time-series records load
function syncDefaultTimeSeriesSelection() {
  const records = projectStore.currentProjectTimeSeries
  const validFieldIds = new Set(projectFields.value.map(f => f.id))

  if (!tsPrimaryFieldId.value || !validFieldIds.has(tsPrimaryFieldId.value)) {
    const firstWithData = records.find(r => validFieldIds.has(Number(r.fieldId)))
    if (firstWithData) {
      tsPrimaryFieldId.value = Number(firstWithData.fieldId)
    } else if (projectFields.value.length > 0) {
      tsPrimaryFieldId.value = projectFields.value[0].id
    } else if (records.length > 0) {
      tsPrimaryFieldId.value = Number(records[0].fieldId)
    }
  }

  // Ensure selected metric has data if current selection has 0 records for primary field
  if (tsPrimaryFieldId.value && records.length > 0) {
    const fieldRecs = records.filter(r => Number(r.fieldId) === Number(tsPrimaryFieldId.value))
    if (fieldRecs.length > 0) {
      const hasCurrentMetric = fieldRecs.some(
        r => String(r.indexType || '').toLowerCase() === String(tsSelectedIndex.value || '').toLowerCase()
      )
      if (!hasCurrentMetric) {
        tsSelectedIndex.value = String(fieldRecs[fieldRecs.length - 1].indexType || 'ndvi').toLowerCase()
      }
    }
  }
}

watch(
  () => [projectStore.currentProjectTimeSeries.length, projectFields.value.length],
  () => syncDefaultTimeSeriesSelection(),
  { immediate: true }
)

function recordToChartPoint(rec) {
  return {
    id: rec.id,
    date: rec.observationDate,
    growthStage: rec.growthStage || '',
    mean: rec.stats?.mean,
    std: rec.stats?.std,
    min: rec.stats?.min,
    max: rec.stats?.max,
    median: rec.stats?.median,
    p10: rec.stats?.p10,
    p90: rec.stats?.p90,
    vegetationRatio: rec.stats?.vegetation_ratio,
    cv: rec.stats?.cv,
    matchMethod: rec.matchMethod,
    record: rec
  }
}

const chartSeriesList = computed(() => {
  const all = projectStore.currentProjectTimeSeries
  if (!tsPrimaryFieldId.value) return []

  if (tsMultiMetricOverlay.value) {
    const metrics = tsOverlayIndices.value.length > 0 ? tsOverlayIndices.value : [tsSelectedIndex.value]
    return metrics.map((mKey, idx) => {
      const recs = all.filter(
        r =>
          Number(r.fieldId) === Number(tsPrimaryFieldId.value) &&
          String(r.indexType || '').toLowerCase() === String(mKey).toLowerCase()
      )
      const label =
        recs[0]?.indexName ||
        DEFAULT_PRESETS[mKey]?.name ||
        DEFAULT_AGRI_MODELS[mKey]?.shortTag ||
        String(mKey).toUpperCase()
      return {
        id: `metric_${mKey}`,
        name: `${getFieldDisplayName(tsPrimaryFieldId.value)} · ${label}`,
        color: SERIES_PALETTE[idx % SERIES_PALETTE.length],
        unit: recs[0]?.unit || '',
        points: recs.map(recordToChartPoint)
      }
    })
  }

  const fieldIds = [tsPrimaryFieldId.value, ...(tsCompareFieldIds.value || [])]
  return fieldIds.map((fid, idx) => {
    const recs = all.filter(
      r =>
        Number(r.fieldId) === Number(fid) &&
        String(r.indexType || '').toLowerCase() === String(tsSelectedIndex.value || '').toLowerCase()
    )
    return {
      id: `field_${fid}`,
      name: `${getFieldDisplayName(fid)} (${activeMetricLabel.value})`,
      color: SERIES_PALETTE[idx % SERIES_PALETTE.length],
      unit: recs[0]?.unit || '',
      points: recs.map(recordToChartPoint)
    }
  })
})

const primaryFieldChronoRecords = computed(() => {
  const all = projectStore.currentProjectTimeSeries
  if (!tsPrimaryFieldId.value) return []
  return all
    .filter(r => {
      if (Number(r.fieldId) !== Number(tsPrimaryFieldId.value)) return false
      if (tsMultiMetricOverlay.value) {
        return tsOverlayIndices.value.includes(String(r.indexType || '').toLowerCase())
      }
      return String(r.indexType || '').toLowerCase() === String(tsSelectedIndex.value || '').toLowerCase()
    })
    .sort((a, b) => String(a.observationDate || '').localeCompare(String(b.observationDate || '')))
})

// Lazy-load thumbnails whenever visible timeline changes
watch(
  primaryFieldChronoRecords,
  recs => {
    if (activeSubView.value !== 'timeseries') return
    for (const r of recs.slice(-16)) {
      if (r.previewPngPath) ensureThumbLoaded(r.previewPngPath)
    }
  },
  { immediate: true }
)

watch(activeSubView, view => {
  if (view === 'timeseries') {
    for (const r of primaryFieldChronoRecords.value.slice(-16)) {
      if (r.previewPngPath) ensureThumbLoaded(r.previewPngPath)
    }
  }
})

// 4 KPI Diagnostic Cards Computation
const tsDiagnostics = computed(() => {
  const recs = projectStore.currentProjectTimeSeries
    .filter(
      r =>
        Number(r.fieldId) === Number(tsPrimaryFieldId.value) &&
        String(r.indexType || '').toLowerCase() === String(tsSelectedIndex.value || '').toLowerCase() &&
        hasFinite(r.stats?.mean)
    )
    .sort((a, b) => String(a.observationDate || '').localeCompare(String(b.observationDate || '')))

  if (recs.length === 0) {
    return {
      latestMean: '--',
      unit: '',
      latestDate: '当前地块与指标暂无数据',
      latestStage: '',
      deltaPctText: '--',
      deltaColor: 'var(--agy-text-primary)',
      deltaSubText: '需至少 2 期观测记录计算环比',
      peakMean: '--',
      peakMeta: '暂无峰值记录',
      uniformityText: '--',
      uniformitySub: '变异系数 CV: --'
    }
  }

  const latest = recs[recs.length - 1]
  const prev = recs.length >= 2 ? recs[recs.length - 2] : null

  let deltaPctText = '首期基准'
  let deltaColor = 'var(--agy-text-secondary)'
  let deltaSubText = '累积第 2 期后自动计算涨跌幅'

  if (prev && Math.abs(Number(prev.stats.mean)) > 1e-6) {
    const diff = Number(latest.stats.mean) - Number(prev.stats.mean)
    const pct = (diff / Math.abs(Number(prev.stats.mean))) * 100
    deltaPctText = `${pct >= 0 ? '+' : ''}${pct.toFixed(1)}%`
    deltaColor = pct > 2 ? '#15803d' : pct < -2 ? '#d97706' : 'var(--agy-text-primary)'
    deltaSubText = `较 ${prev.observationDate} (${diff >= 0 ? '+' : ''}${formatNum(diff)})`
  }

  let peakRec = recs[0]
  for (const r of recs) {
    if (Number(r.stats.mean) > Number(peakRec.stats.mean)) peakRec = r
  }

  const unif = formatUniformityFromStats(latest.stats)
  const cvText = hasFinite(latest.stats?.cv)
    ? `CV ${(Number(latest.stats.cv) > 1.5 ? Number(latest.stats.cv) : Number(latest.stats.cv) * 100).toFixed(1)}%`
    : 'CV --'
  const vegText = hasFinite(latest.stats?.vegetation_ratio)
    ? ` · 覆盖度 ${Number(latest.stats.vegetation_ratio).toFixed(1)}%`
    : ''

  return {
    latestMean: formatNum(latest.stats.mean),
    unit: latest.unit || '',
    latestDate: latest.observationDate,
    latestStage: latest.growthStage || '',
    deltaPctText,
    deltaColor,
    deltaSubText,
    peakMean: formatNum(peakRec.stats.mean),
    peakMeta: `${peakRec.observationDate}${peakRec.growthStage ? ` · ${peakRec.growthStage}` : ''}`,
    uniformityText: unif,
    uniformitySub: `${cvText}${vegText}`
  }
})

// Table Columns & Filtered Rows
const tsTableColumns = [
  { title: '观测日期', key: 'observationDate', width: 112 },
  { title: '生育期', key: 'growthStage', width: 115 },
  { title: '所属地块', key: 'field', width: 140 },
  { title: '监测指标', key: 'metric', width: 105 },
  { title: '均值 ± 标准差', key: 'meanStd', width: 155 },
  { title: '分位区间 (P10~P90)', key: 'quantiles', width: 145 },
  { title: '植被覆盖度', key: 'vegRatio', width: 95 },
  { title: '空间匹配方式', key: 'matchMethod', width: 115 },
  { title: '操作', key: 'actions', width: 110, align: 'right' }
]

const tsTableRecords = computed(() => {
  const all = [...projectStore.currentProjectTimeSeries]
  let list = all
  if (tsTableScope.value === 'filtered' && tsPrimaryFieldId.value) {
    const allowedFields = new Set([
      Number(tsPrimaryFieldId.value),
      ...(tsCompareFieldIds.value || []).map(Number)
    ])
    list = all.filter(r => {
      if (!allowedFields.has(Number(r.fieldId))) return false
      if (tsMultiMetricOverlay.value) {
        return tsOverlayIndices.value.includes(String(r.indexType || '').toLowerCase())
      }
      return String(r.indexType || '').toLowerCase() === String(tsSelectedIndex.value || '').toLowerCase()
    })
  }
  return list.sort((a, b) => String(b.observationDate || '').localeCompare(String(a.observationDate || '')))
})

function matchMethodMeta(method) {
  const m = String(method || '').toLowerCase()
  if (m.includes('geotiff') || m.includes('mask')) {
    return { label: 'GeoTIFF掩膜', color: 'green' }
  }
  if (m.includes('exif') || m.includes('gps')) {
    return { label: 'EXIF-GPS', color: 'cyan' }
  }
  if (m === 'auto') {
    return { label: '自动空间匹配', color: 'processing' }
  }
  return { label: '手动归档', color: 'default' }
}

// Timeline Selection & Multi-Date Curtain Modal
const timelineCompareIds = ref([])
const compareModalOpen = ref(false)
const compareLeftRecord = ref(null)
const compareRightRecord = ref(null)

function toggleTimelineComparePick(recId) {
  const idx = timelineCompareIds.value.indexOf(recId)
  if (idx !== -1) {
    timelineCompareIds.value.splice(idx, 1)
    return
  }
  if (timelineCompareIds.value.length >= 2) {
    timelineCompareIds.value.shift()
  }
  timelineCompareIds.value.push(recId)
}

function getCompareSlotLabel(recId) {
  const idx = timelineCompareIds.value.indexOf(recId)
  if (idx === 0) return '对比期 A ✓'
  if (idx === 1) return '对比期 B ✓'
  return '+ 选入对比'
}

function openCompareFromTimelineSelection() {
  const [idA, idB] = timelineCompareIds.value
  const recA = projectStore.currentProjectTimeSeries.find(r => r.id === idA)
  const recB = projectStore.currentProjectTimeSeries.find(r => r.id === idB)
  if (recA && recB) {
    const [first, second] =
      String(recA.observationDate || '').localeCompare(String(recB.observationDate || '')) <= 0
        ? [recA, recB]
        : [recB, recA]
    compareLeftRecord.value = first
    compareRightRecord.value = second
    compareModalOpen.value = true
  }
}

function openCompareModalDefault() {
  if (timelineCompareIds.value.length === 2) {
    return openCompareFromTimelineSelection()
  }
  const candidates =
    primaryFieldChronoRecords.value.length >= 2
      ? primaryFieldChronoRecords.value
      : projectStore.currentProjectTimeSeries
  const withPng = candidates.filter(r => r.previewPngPath)
  const pool = withPng.length >= 2 ? withPng : candidates
  if (pool.length >= 2) {
    compareLeftRecord.value = pool[pool.length - 2]
    compareRightRecord.value = pool[pool.length - 1]
  } else {
    compareLeftRecord.value = pool[0] || null
    compareRightRecord.value = pool[0] || null
  }
  compareModalOpen.value = true
}

// Single Record Preview & Chart Node Click
const recordPreviewVisible = ref(false)
const previewingRecord = ref(null)

function openRecordPreviewModal(rec) {
  if (!rec) return
  previewingRecord.value = rec
  if (rec.previewPngPath) ensureThumbLoaded(rec.previewPngPath)
  recordPreviewVisible.value = true
}

function handleSelectChartPoint(pt) {
  if (pt?.record) {
    openRecordPreviewModal(pt.record)
  }
}

// Manual Create & Edit Time-Series Record Modal
const tsFormModalVisible = ref(false)
const tsFormMode = ref('create')
const tsFormEditingId = ref(null)
const tsFormSaving = ref(false)

const tsForm = reactive({
  fieldId: null,
  observationDate: todayStr(),
  growthStage: '',
  indexType: 'ndvi',
  mean: null,
  std: null,
  min: null,
  max: null,
  vegetationRatio: null,
  notes: ''
})

function openManualRecordModal() {
  tsFormMode.value = 'create'
  tsFormEditingId.value = null
  tsForm.fieldId = tsPrimaryFieldId.value || projectFields.value[0]?.id || null
  tsForm.observationDate = todayStr()
  tsForm.growthStage = ''
  tsForm.indexType = tsSelectedIndex.value || 'ndvi'
  tsForm.mean = null
  tsForm.std = null
  tsForm.min = null
  tsForm.max = null
  tsForm.vegetationRatio = null
  tsForm.notes = ''
  tsFormModalVisible.value = true
}

function openEditRecordModal(rec) {
  tsFormMode.value = 'edit'
  tsFormEditingId.value = rec.id
  tsForm.fieldId = Number(rec.fieldId)
  tsForm.observationDate = rec.observationDate || todayStr()
  tsForm.growthStage = rec.growthStage || ''
  tsForm.indexType = String(rec.indexType || 'ndvi').toLowerCase()
  tsForm.mean = hasFinite(rec.stats?.mean) ? Number(rec.stats.mean) : null
  tsForm.std = hasFinite(rec.stats?.std) ? Number(rec.stats.std) : null
  tsForm.min = hasFinite(rec.stats?.min) ? Number(rec.stats.min) : null
  tsForm.max = hasFinite(rec.stats?.max) ? Number(rec.stats.max) : null
  tsForm.vegetationRatio = hasFinite(rec.stats?.vegetation_ratio) ? Number(rec.stats.vegetation_ratio) : null
  tsForm.notes = rec.notes || ''
  tsFormModalVisible.value = true
}

function handleTsFormIndexChange() {
  // Automatically adjusts unit on save
}

async function handleSaveTsFormModal() {
  if (!tsForm.fieldId) return message.warning('请选择所属地块')
  if (!tsForm.observationDate) return message.warning('请选择观测日期')
  if (!hasFinite(tsForm.mean)) return message.warning('请输入有效的均值 (Mean)')

  const idxKey = String(tsForm.indexType || 'ndvi').toLowerCase()
  const isAgri = Boolean(DEFAULT_AGRI_MODELS[idxKey])
  const indexName =
    DEFAULT_PRESETS[idxKey]?.name ||
    DEFAULT_AGRI_MODELS[idxKey]?.shortTag ||
    idxKey.toUpperCase()
  const unit = DEFAULT_AGRI_MODELS[idxKey]?.unit || ''

  const meanNum = Number(tsForm.mean)
  const stdNum = hasFinite(tsForm.std) ? Number(tsForm.std) : 0
  const cvNum = stdNum > 0 && Math.abs(meanNum) > 1e-6 ? Number((Math.abs(stdNum / meanNum)).toFixed(6)) : null

  tsFormSaving.value = true
  try {
    if (tsFormMode.value === 'create') {
      const statsObj = {
        mean: meanNum,
        std: hasFinite(tsForm.std) ? stdNum : null,
        min: hasFinite(tsForm.min) ? Number(tsForm.min) : meanNum,
        max: hasFinite(tsForm.max) ? Number(tsForm.max) : meanNum,
        median: meanNum,
        cv: cvNum,
        vegetation_ratio: hasFinite(tsForm.vegetationRatio) ? Number(tsForm.vegetationRatio) : null
      }
      const res = await projectStore.createTimeSeriesRecord({
        projectId: projectStore.activeProjectId,
        fieldId: Number(tsForm.fieldId),
        observationDate: tsForm.observationDate,
        growthStage: tsForm.growthStage || '',
        metricType: isAgri ? 'agrimodel' : 'spectral',
        indexType: idxKey,
        indexName,
        unit,
        matchMethod: 'manual',
        sampleCount: 1,
        stats: statsObj,
        notes: tsForm.notes.trim()
      })
      if (res?.success) {
        message.success('期次农情数据已录入')
        tsPrimaryFieldId.value = Number(tsForm.fieldId)
        tsSelectedIndex.value = idxKey
        tsFormModalVisible.value = false
      } else {
        message.error(res?.error || '保存失败')
      }
    } else if (tsFormEditingId.value) {
      const existing = projectStore.currentProjectTimeSeries.find(r => r.id === tsFormEditingId.value)
      const mergedStats = {
        ...(existing?.stats ? JSON.parse(JSON.stringify(existing.stats)) : {}),
        mean: meanNum,
        std: hasFinite(tsForm.std) ? stdNum : null,
        min: hasFinite(tsForm.min) ? Number(tsForm.min) : (existing?.stats?.min ?? meanNum),
        max: hasFinite(tsForm.max) ? Number(tsForm.max) : (existing?.stats?.max ?? meanNum),
        cv: cvNum ?? existing?.stats?.cv ?? null,
        vegetation_ratio: hasFinite(tsForm.vegetationRatio) ? Number(tsForm.vegetationRatio) : null
      }
      const res = await projectStore.updateTimeSeriesRecord(tsFormEditingId.value, {
        fieldId: Number(tsForm.fieldId),
        observationDate: tsForm.observationDate,
        growthStage: tsForm.growthStage || '',
        stats: mergedStats,
        notes: tsForm.notes.trim()
      })
      if (res?.success) {
        message.success('期次记录已更新')
        tsFormModalVisible.value = false
      } else {
        message.error(res?.error || '更新失败')
      }
    }
  } finally {
    tsFormSaving.value = false
  }
}

async function handleDeleteTsRecord(id) {
  const res = await projectStore.deleteTimeSeriesRecord(id)
  if (res?.success) {
    timelineCompareIds.value = timelineCompareIds.value.filter(x => x !== id)
    message.success('已删除该条时序记录')
  }
}

async function handleExportTimeSeriesCsv() {
  const fieldLookup = new Map(store.fields.map(f => [Number(f.id), f]))
  const rows = tsTableRecords.value.map(r => {
    const f = fieldLookup.get(Number(r.fieldId))
    return {
      observationDate: r.observationDate || '',
      fieldNumber: f?.fieldNumber || '',
      fieldName: f?.name || getFieldDisplayName(r.fieldId),
      cropType: f?.cropType || projectStore.activeProject?.cropType || '',
      growthStage: r.growthStage || '',
      indexName: r.indexName || r.indexType?.toUpperCase() || '',
      mean: hasFinite(r.stats?.mean) ? Number(r.stats.mean).toFixed(4) : '',
      std: hasFinite(r.stats?.std) ? Number(r.stats.std).toFixed(4) : '',
      median: hasFinite(r.stats?.median) ? Number(r.stats.median).toFixed(4) : '',
      min: hasFinite(r.stats?.min) ? Number(r.stats.min).toFixed(4) : '',
      max: hasFinite(r.stats?.max) ? Number(r.stats.max).toFixed(4) : '',
      cv: hasFinite(r.stats?.cv) ? Number(r.stats.cv).toFixed(4) : '',
      vegetationRatio: hasFinite(r.stats?.vegetation_ratio) ? Number(r.stats.vegetation_ratio).toFixed(2) : '',
      matchMethod: matchMethodMeta(r.matchMethod).label,
      sampleCount: r.sampleCount || 1,
      notes: r.notes || ''
    }
  })

  const prjCode = projectStore.activeProject?.code || 'RedEdge'
  const defaultFilename = `${prjCode}_地块时序农情报表_${todayStr()}.csv`
  const res = await projectStore.exportTimeSeriesCsv(rows, defaultFilename)
  if (res?.success) {
    message.success(`CSV 时序报表已导出至：${res.filePath}`)
  } else if (res && !res.canceled) {
    message.error(`导出失败：${res.error || '未知错误'}`)
  }
}

// ==================== SUB-WORKSPACE D: Spatial Agronomic Map (AMap) ====================

const spatialMapContainer = ref(null)
const AMapLib = shallowRef(null)
const spatialMap = shallowRef(null)
const spatialSatellite = ref(true)
const spatialIndex = ref('ndvi')
const spatialDateFilter = ref('latest')
const spatialSelectedFieldId = ref(null)

let spatialSatLayer = null
let spatialRoadLayer = null
const spatialPolygons = new Map()
const spatialLabels = []

const AGRONOMIC_RAMP_COLORS = ['#d73027', '#fc8d59', '#fee08b', '#91cf60', '#1a9850']

const activeSpatialScale = computed(() => {
  const k = String(spatialIndex.value || 'ndvi').toLowerCase()
  if (k === 'spad') {
    return {
      title: 'SPAD 叶绿素',
      thresholds: [28, 35, 42, 48],
      stops: [
        { color: '#d73027', range: '< 28.0', label: '显著偏低/缺氮' },
        { color: '#fc8d59', range: '28 ~ 35', label: '叶色偏弱' },
        { color: '#fee08b', range: '35 ~ 42', label: '中等水平' },
        { color: '#91cf60', range: '42 ~ 48', label: '叶绿素良好' },
        { color: '#1a9850', range: '≥ 48.0', label: '浓绿旺盛' }
      ]
    }
  }
  if (k === 'lai') {
    return {
      title: 'LAI 叶面积',
      thresholds: [1.0, 2.0, 3.2, 4.5],
      stops: [
        { color: '#d73027', range: '< 1.0', label: '稀疏苗期/低群体' },
        { color: '#fc8d59', range: '1.0 ~ 2.0', label: '群体偏小' },
        { color: '#fee08b', range: '2.0 ~ 3.2', label: '中等群体' },
        { color: '#91cf60', range: '3.2 ~ 4.5', label: '适宜高产群体' },
        { color: '#1a9850', range: '≥ 4.5', label: '高密度封行' }
      ]
    }
  }
  if (k === 'fvc') {
    return {
      title: 'FVC 覆盖度 (%)',
      thresholds: [25, 45, 65, 80],
      stops: [
        { color: '#d73027', range: '< 25%', label: '低覆盖/裸土为主' },
        { color: '#fc8d59', range: '25% ~ 45%', label: '覆盖偏低' },
        { color: '#fee08b', range: '45% ~ 65%', label: '中等覆盖' },
        { color: '#91cf60', range: '65% ~ 80%', label: '覆盖良好' },
        { color: '#1a9850', range: '≥ 80%', label: '完全封垄覆盖' }
      ]
    }
  }
  if (k === 'vigor_zone') {
    return {
      title: '五级长势分区',
      thresholds: [1.5, 2.5, 3.5, 4.5],
      stops: [
        { color: '#d73027', range: '等级 1', label: '弱苗重点补肥区' },
        { color: '#fc8d59', range: '等级 2', label: '长势偏弱区' },
        { color: '#fee08b', range: '等级 3', label: '长势中等区' },
        { color: '#91cf60', range: '等级 4', label: '长势良好区' },
        { color: '#1a9850', range: '等级 5', label: '高值旺长控旺区' }
      ]
    }
  }
  // Standard 5-stop Vegetation Index Ramp (<0.25, 0.25-0.4, 0.4-0.55, 0.55-0.7, >=0.7)
  return {
    title: k.toUpperCase(),
    thresholds: [0.25, 0.4, 0.55, 0.7],
    stops: [
      { color: '#d73027', range: '< 0.25', label: '低值 / 裸土弱苗' },
      { color: '#fc8d59', range: '0.25 ~ 0.40', label: '长势偏弱' },
      { color: '#fee08b', range: '0.40 ~ 0.55', label: '中等长势' },
      { color: '#91cf60', range: '0.55 ~ 0.70', label: '长势良好' },
      { color: '#1a9850', range: '≥ 0.70', label: '高值旺盛冠层' }
    ]
  }
})

function getSpatialColor(val) {
  if (!hasFinite(val)) return '#94a3b8'
  const v = Number(val)
  const [t0, t1, t2, t3] = activeSpatialScale.value.thresholds
  if (v < t0) return AGRONOMIC_RAMP_COLORS[0]
  if (v < t1) return AGRONOMIC_RAMP_COLORS[1]
  if (v < t2) return AGRONOMIC_RAMP_COLORS[2]
  if (v < t3) return AGRONOMIC_RAMP_COLORS[3]
  return AGRONOMIC_RAMP_COLORS[4]
}

const spatialDateOptions = computed(() => {
  const dates = new Map()
  for (const r of projectStore.currentProjectTimeSeries) {
    if (String(r.indexType || '').toLowerCase() !== String(spatialIndex.value || '').toLowerCase()) continue
    if (r.observationDate) {
      dates.set(r.observationDate, r.growthStage || '')
    }
  }
  const sortedDates = [...dates.entries()].sort((a, b) => b[0].localeCompare(a[0]))
  return [
    { value: 'latest', label: '各块最新观测值（推荐）' },
    ...sortedDates.map(([dt, st]) => ({
      value: dt,
      label: st ? `${dt} · ${st}` : dt
    }))
  ]
})

// Map of fieldId -> active timeSeriesRecord for spatial coloring
const spatialFieldRecordMap = computed(() => {
  const map = new Map()
  const idxKey = String(spatialIndex.value || 'ndvi').toLowerCase()
  const records = projectStore.currentProjectTimeSeries
    .filter(r => String(r.indexType || '').toLowerCase() === idxKey)
    .sort((a, b) => String(a.observationDate || '').localeCompare(String(b.observationDate || '')))

  for (const r of records) {
    if (spatialDateFilter.value === 'latest' || r.observationDate === spatialDateFilter.value) {
      map.set(Number(r.fieldId), r)
    }
  }
  return map
})

const coloredFieldCount = computed(() => {
  let c = 0
  for (const f of projectFields.value) {
    if (spatialFieldRecordMap.value.has(Number(f.id))) c++
  }
  return c
})

const spatialInspectedField = computed(() =>
  projectFields.value.find(f => f.id === spatialSelectedFieldId.value) || null
)

const spatialInspectedRecord = computed(() => {
  if (!spatialSelectedFieldId.value) return null
  return spatialFieldRecordMap.value.get(Number(spatialSelectedFieldId.value)) || null
})

function getFieldTotalRecords(fieldId) {
  return projectStore.currentProjectTimeSeries.filter(r => Number(r.fieldId) === Number(fieldId)).length
}

async function initSpatialMap() {
  if (spatialMap.value || !spatialMapContainer.value) return
  try {
    const AMap = await AMapLoader.load({
      key: window.__AMAP_KEY__ || '',
      version: '2.0',
      plugins: ['AMap.Scale', 'AMap.ToolBar']
    })
    // Guard in case user already switched away while AMap script was loading
    if (activeSubView.value !== 'spatial_map' || !spatialMapContainer.value) return

    AMapLib.value = AMap
    const map = new AMap.Map(spatialMapContainer.value, {
      zoom: 14,
      center: [118.796877, 32.060255],
      viewMode: '2D'
    })
    map.addControl(new AMap.Scale())
    map.addControl(new AMap.ToolBar({ position: { top: '14px', left: '14px' } }))

    spatialSatLayer = new AMap.TileLayer.Satellite()
    spatialRoadLayer = new AMap.TileLayer.RoadNet()
    map.add([spatialSatLayer, spatialRoadLayer])
    if (!spatialSatellite.value) {
      spatialSatLayer.hide()
      spatialRoadLayer.hide()
    }

    spatialMap.value = map
    if (!spatialSelectedFieldId.value && projectFields.value.length > 0) {
      spatialSelectedFieldId.value = projectFields.value[0].id
    }
    renderSpatialPolygons(true)
  } catch (err) {
    console.error('[AnalysisView] Spatial map init failed:', err)
    message.error('高德地图组件加载失败，请检查网络连接')
  }
}

function destroySpatialMap() {
  spatialPolygons.clear()
  spatialLabels.length = 0
  spatialSatLayer = null
  spatialRoadLayer = null
  if (spatialMap.value) {
    try {
      spatialMap.value.destroy()
    } catch {
      // ignore destroy error
    }
    spatialMap.value = null
  }
}

function computePolygonCentroid(coords) {
  if (!coords || coords.length === 0) return [118.796877, 32.060255]
  let sx = 0
  let sy = 0
  for (const c of coords) {
    sx += Number(c[0]) || 0
    sy += Number(c[1]) || 0
  }
  return [sx / coords.length, sy / coords.length]
}

function renderSpatialPolygons(fitView = false) {
  const AMap = AMapLib.value
  const map = spatialMap.value
  if (!AMap || !map) return

  spatialPolygons.forEach(poly => map.remove(poly))
  spatialPolygons.clear()
  for (const lbl of spatialLabels) {
    map.remove(lbl)
  }
  spatialLabels.length = 0

  for (const field of projectFields.value) {
    if (!Array.isArray(field.coordinates) || field.coordinates.length < 3) continue
    const path = field.coordinates.map(c => new AMap.LngLat(c[0], c[1]))
    const rec = spatialFieldRecordMap.value.get(Number(field.id))
    const meanVal = rec?.stats?.mean
    const fill = getSpatialColor(meanVal)
    const isSelected = field.id === spatialSelectedFieldId.value

    const polygon = new AMap.Polygon({
      path,
      fillColor: fill,
      fillOpacity: rec ? 0.68 : 0.35,
      strokeColor: isSelected ? '#ffffff' : '#16241d',
      strokeWeight: isSelected ? 3.2 : 1.8,
      cursor: 'pointer',
      zIndex: isSelected ? 30 : 12
    })

    polygon.on('click', () => {
      spatialSelectedFieldId.value = field.id
      renderSpatialPolygons(false)
    })

    map.add(polygon)
    spatialPolygons.set(field.id, polygon)

    const center = field.center || computePolygonCentroid(field.coordinates)
    const fLabel = field.name || field.fieldNumber || `地块#${field.id}`
    const valStr = hasFinite(meanVal) ? formatNum(meanVal) : '无数据'
    const textMarker = new AMap.Text({
      position: center,
      anchor: 'center',
      text: `${fLabel}\n${valStr}`,
      style: {
        padding: '3px 7px',
        'border-radius': '5px',
        'background-color': 'rgba(18, 34, 26, 0.82)',
        border: isSelected ? '1px solid #95d5b2' : '1px solid rgba(255,255,255,0.2)',
        color: '#ffffff',
        'font-size': '11px',
        'font-weight': '600',
        'text-align': 'center',
        'line-height': '1.35',
        'pointer-events': 'none'
      },
      zIndex: 45
    })
    map.add(textMarker)
    spatialLabels.push(textMarker)
  }

  if (fitView && spatialPolygons.size > 0) {
    map.setFitView([...spatialPolygons.values()], false, [48, 330, 48, 48])
  }
}

function toggleSpatialSatellite() {
  spatialSatellite.value = !spatialSatellite.value
  if (!spatialSatLayer || !spatialRoadLayer) return
  if (spatialSatellite.value) {
    spatialSatLayer.show()
    spatialRoadLayer.show()
  } else {
    spatialSatLayer.hide()
    spatialRoadLayer.hide()
  }
}

function fitSpatialMapBounds() {
  if (spatialMap.value && spatialPolygons.size > 0) {
    spatialMap.value.setFitView([...spatialPolygons.values()], false, [48, 330, 48, 48])
  }
}

function focusFieldOnSpatialMap(fieldId) {
  renderSpatialPolygons(false)
  const poly = spatialPolygons.get(fieldId)
  if (poly && spatialMap.value) {
    spatialMap.value.setFitView([poly], false, [80, 340, 80, 80])
  }
}

function jumpFromSpatialToTimeSeries(fieldId, metricKey = null) {
  tsPrimaryFieldId.value = Number(fieldId)
  tsMultiMetricOverlay.value = false
  tsSelectedIndex.value = String(metricKey || spatialIndex.value || 'ndvi').toLowerCase()
  activeSubView.value = 'timeseries'
}

watch(activeSubView, async (nextView, prevView) => {
  if (prevView === 'spatial_map' && nextView !== 'spatial_map') {
    destroySpatialMap()
  }
  if (nextView === 'spatial_map') {
    await nextTick()
    initSpatialMap()
  }
})

watch(
  () => [spatialIndex.value, spatialDateFilter.value, projectFields.value.length, projectStore.currentProjectTimeSeries.length],
  () => {
    if (activeSubView.value === 'spatial_map' && spatialMap.value) {
      renderSpatialPolygons(false)
    }
  }
)

// ==================== Cross-Module Workflow Intent & Active Project Sync ====================

function applyWorkflowHandoff(intent) {
  if (!intent) return
  if (intent.subView && ['timeseries', 'spectral', 'agrimodel', 'spatial_map'].includes(intent.subView)) {
    activeSubView.value = intent.subView
  }
  if (intent.datasetId !== undefined && intent.datasetId !== null) {
    const dsId = Number(intent.datasetId)
    inputConfig.mode = 'dataset'
    inputConfig.datasetId = dsId
    applyDatasetAutoFill(dsId)
  }
  if (intent.fieldId !== undefined && intent.fieldId !== null) {
    const fid = Number(intent.fieldId)
    tsPrimaryFieldId.value = fid
    spatialSelectedFieldId.value = fid
    inputConfig.targetFieldId = fid
  }
  if (intent.indexType) {
    const idx = String(intent.indexType).toLowerCase()
    tsSelectedIndex.value = idx
    spatialIndex.value = idx
    if (DEFAULT_PRESETS[idx]) {
      spectralForm.indexMode = 'preset'
      spectralForm.presetIndex = idx
    } else if (DEFAULT_AGRI_MODELS[idx]) {
      selectedAgriKey.value = idx
    }
  }
}

watch(
  () => projectStore.workflowIntent,
  newIntent => {
    if (newIntent?.target === 'analysis') {
      const consumed = projectStore.consumeWorkflowIntent('analysis')
      applyWorkflowHandoff(consumed)
    }
  },
  { deep: true }
)

watch(
  () => projectStore.activeProjectId,
  async () => {
    inputConfig.customOutputDir = ''
    await store.loadFields()
    if (projectStore.analyzableDatasets.length > 0) {
      inputConfig.datasetId = projectStore.analyzableDatasets[0].id
      applyDatasetAutoFill(inputConfig.datasetId)
    } else {
      inputConfig.datasetId = null
    }
    syncDefaultTimeSeriesSelection()
  }
)

onMounted(async () => {
  await Promise.all([
    store.checkPythonService(),
    store.loadFields(),
    store.loadJobs(),
    projectStore.loadTimeSeries()
  ])

  if (store.pythonServiceStatus?.isHealthy) {
    store.loadPresets()
  }

  if (store.pendingJobs.length > 0) {
    startPolling()
  }

  // Auto-select latest analyzable dataset if available
  if (!inputConfig.datasetId && projectStore.analyzableDatasets.length > 0) {
    inputConfig.datasetId = projectStore.analyzableDatasets[0].id
    applyDatasetAutoFill(inputConfig.datasetId)
  } else if (projectStore.analyzableDatasets.length === 0) {
    inputConfig.mode = 'single'
  }

  // Check route query params first, then consume workflowIntent
  if (route.query?.subView || route.query?.datasetId || route.query?.fieldId) {
    applyWorkflowHandoff({
      subView: route.query.subView,
      datasetId: route.query.datasetId,
      fieldId: route.query.fieldId,
      indexType: route.query.indexType
    })
  }

  const intent = projectStore.consumeWorkflowIntent('analysis')
  if (intent) {
    applyWorkflowHandoff(intent)
  }

  if (activeSubView.value === 'spatial_map') {
    await nextTick()
    initSpatialMap()
  }
})

onBeforeUnmount(() => {
  stopPolling()
  destroySpatialMap()
})

// ==================== Formatting Utilities ====================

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

function formatUniformityFromStats(stats) {
  if (!stats || !hasFinite(stats.cv)) return '--'
  const cv = Number(stats.cv)
  const ratio = cv > 1.5 ? cv / 100 : cv
  const u = Math.max(0, Math.min(100, (1 - ratio) * 100))
  return `${u.toFixed(1)}%`
}

function formatFieldArea(area) {
  if (!area || area <= 0) return '--'
  const mu = area / 666.6667
  if (mu >= 1) return `${mu.toFixed(2)} 亩`
  return `${area.toFixed(0)} m²`
}

function statusColor(s) {
  return {
    pending: 'default',
    running: 'processing',
    completed: 'success',
    failed: 'error',
    cancelled: 'warning'
  }[s] || 'default'
}

function statusLabel(s) {
  return {
    pending: '排队中',
    running: '计算中',
    completed: '已完成',
    failed: '失败',
    cancelled: '已取消'
  }[s] || s
}

function getBasename(p) {
  if (!p) return ''
  return String(p).replace(/\\/g, '/').replace(/\/+$/, '').split('/').pop() || p
}

function formatShortTime(d) {
  if (!d) return ''
  try {
    const dt = new Date(d)
    return `${String(dt.getMonth() + 1).padStart(2, '0')}-${String(dt.getDate()).padStart(2, '0')} ${dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`
  } catch {
    return ''
  }
}
</script>

<style scoped>
/* ==================== Root Adaptive Flex Layout ==================== */
.analysis-root {
  flex: 1;
  min-height: 0;
  height: 100%;
  display: flex;
  gap: 12px;
  overflow: hidden;
}

.an-surface-card {
  background: var(--agy-surface, #ffffff);
  border: 1px solid var(--agy-border, #e4ebe7);
  border-radius: var(--agy-radius-md, 10px);
  box-shadow: var(--agy-shadow-sm);
}

.an-card-head {
  padding: 11px 16px;
  border-bottom: 1px solid #edf2ef;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.an-card-title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.an-card-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
}

.an-card-hint {
  font-size: 12px;
  color: var(--agy-text-muted, #7b8e84);
}

.an-card-body {
  padding: 14px 16px;
}

/* ==================== 1. Left Sub-Nav Rail (208px) ==================== */
.an-nav-rail {
  width: 208px;
  flex-shrink: 0;
  background: var(--agy-surface, #ffffff);
  border: 1px solid var(--agy-border, #e4ebe7);
  border-radius: var(--agy-radius-md, 10px);
  box-shadow: var(--agy-shadow-sm);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.an-rail-head {
  padding: 14px 14px 12px;
  border-bottom: 1px solid #edf2ef;
  display: flex;
  align-items: center;
  gap: 10px;
}

.an-rail-icon {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: linear-gradient(135deg, #e9f5ee 0%, #d8f3dc 100%);
  color: var(--agy-primary, #2d6a4f);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 17px;
  flex-shrink: 0;
}

.an-rail-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
  line-height: 1.25;
}

.an-rail-sub {
  font-size: 11px;
  color: var(--agy-text-muted, #7b8e84);
  margin-top: 2px;
}

.an-rail-menu {
  flex: 1;
  padding: 10px 8px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  overflow-y: auto;
}

.an-rail-item {
  width: 100%;
  border: 1px solid transparent;
  background: transparent;
  border-radius: 9px;
  padding: 9px 10px;
  display: flex;
  align-items: flex-start;
  gap: 9px;
  text-align: left;
  cursor: pointer;
  transition: all 0.16s ease;
}

.an-rail-item:hover {
  background: var(--agy-surface-subtle, #f8faf9);
  border-color: #e4ebe7;
}

.an-rail-item.active {
  background: linear-gradient(135deg, #edf7f1 0%, #e5f3eb 100%);
  border-color: var(--agy-primary-border, #b7e4c7);
}

.an-rail-item-icon {
  font-size: 15px;
  color: var(--agy-text-secondary, #4a5d53);
  margin-top: 2px;
  flex-shrink: 0;
}

.an-rail-item.active .an-rail-item-icon {
  color: var(--agy-primary, #2d6a4f);
}

.an-rail-item-text {
  flex: 1;
  min-width: 0;
}

.an-rail-item-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--agy-text-primary, #16241d);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
}

.an-rail-item.active .an-rail-item-name {
  color: var(--agy-primary, #2d6a4f);
}

.an-rail-badge {
  font-size: 11px;
  line-height: 17px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--agy-primary, #2d6a4f);
  color: #ffffff;
  font-weight: 600;
}

.an-rail-item-desc {
  font-size: 11px;
  color: var(--agy-text-muted, #7b8e84);
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.an-rail-running {
  margin: 0 8px 8px;
  padding: 7px 10px;
  border-radius: 8px;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  color: #1d4ed8;
  font-size: 11.5px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 7px;
  cursor: pointer;
}

.an-pulse-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.2);
}

.an-rail-foot {
  padding: 10px 12px 12px;
  border-top: 1px solid #edf2ef;
  background: var(--agy-surface-subtle, #f8faf9);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.an-rail-stat-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--agy-text-muted, #7b8e84);
}

.an-rail-stat-row strong {
  color: var(--agy-text-primary, #16241d);
}

.an-rail-link-btn {
  margin-top: 4px;
  width: 100%;
  padding: 7px 10px;
  border-radius: 7px;
  border: 1px solid var(--agy-primary-border, #b7e4c7);
  background: #ffffff;
  color: var(--agy-primary, #2d6a4f);
  font-size: 12px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.an-rail-link-btn:hover {
  background: #e9f5ee;
}

/* ==================== 2. Center Pane ==================== */
.an-center-pane {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow: hidden;
}

.an-engine-alert {
  border-radius: 8px;
  flex-shrink: 0;
}

.an-workspace-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-right: 2px;
}

.an-workspace-fixed {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow: hidden;
}

.an-form-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-bottom: 12px;
}

/* ==================== Time-Series Workspace Styles ==================== */
.ts-toolbar-card {
  padding: 12px 16px;
}

.ts-filter-row {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 12px;
}

.ts-filter-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ts-filter-label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--agy-text-secondary, #4a5d53);
}

.ts-label-with-toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.ts-inline-switch {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--agy-text-secondary, #4a5d53);
  cursor: pointer;
  user-select: none;
}

.ts-toolbar-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.stat-unit {
  font-size: 13px;
  font-weight: 500;
  color: var(--agy-text-muted, #7b8e84);
}

.mini-tag {
  margin: 0;
  font-size: 11px;
  line-height: 18px;
}

/* Onboarding Empty Card */
.ts-onboarding-card {
  padding: 30px 32px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.ts-onboard-badge {
  padding: 3px 12px;
  border-radius: 999px;
  background: #e9f5ee;
  color: #2d6a4f;
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 10px;
}

.ts-onboard-title {
  font-size: 19px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
  margin: 0 0 8px;
}

.ts-onboard-desc {
  max-width: 640px;
  font-size: 13px;
  color: var(--agy-text-secondary, #4a5d53);
  line-height: 1.65;
  margin-bottom: 22px;
}

.ts-steps-grid {
  width: 100%;
  max-width: 820px;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
  margin-bottom: 24px;
  text-align: left;
}

.ts-step-box {
  padding: 16px;
  border-radius: 10px;
  background: var(--agy-surface-subtle, #f8faf9);
  border: 1px solid var(--agy-border, #e4ebe7);
}

.ts-step-num {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--agy-primary, #2d6a4f);
  color: #ffffff;
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 8px;
}

.ts-step-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
  margin-bottom: 4px;
}

.ts-step-text {
  font-size: 12px;
  color: var(--agy-text-muted, #7b8e84);
  line-height: 1.55;
}

.ts-onboard-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;
}

/* Chart Card & Legend */
.ts-chart-body {
  padding: 10px 14px 12px;
}

.ts-legend-pills {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-left: 8px;
}

.ts-series-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--agy-text-secondary, #4a5d53);
  background: #f4f8f5;
  padding: 2px 9px;
  border-radius: 999px;
}

.ts-series-pill i {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

/* Temporal Thumbnail Timeline */
.cmp-picked-hint {
  font-size: 12px;
  font-weight: 600;
  color: var(--agy-primary, #2d6a4f);
}

.ts-timeline-strip {
  display: flex;
  gap: 12px;
  overflow-x: auto;
  padding: 12px 16px 14px;
}

.ts-thumb-card {
  width: 196px;
  flex-shrink: 0;
  border: 1px solid var(--agy-border, #e4ebe7);
  border-radius: 9px;
  overflow: hidden;
  background: #ffffff;
  transition: all 0.16s ease;
}

.ts-thumb-card:hover {
  border-color: var(--agy-primary-border, #b7e4c7);
  box-shadow: var(--agy-shadow-sm);
}

.ts-thumb-card.is-picked {
  border-color: var(--agy-primary, #2d6a4f);
  box-shadow: 0 0 0 2px rgba(45, 106, 79, 0.16);
}

.ts-thumb-top {
  padding: 6px 9px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
  background: var(--agy-surface-subtle, #f8faf9);
  border-bottom: 1px solid #edf2ef;
}

.ts-thumb-date {
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.ts-thumb-stage {
  font-size: 10.5px;
  color: #2d6a4f;
  background: #e9f5ee;
  padding: 0 6px;
  border-radius: 999px;
}

.ts-thumb-img-wrap {
  position: relative;
  height: 108px;
  background: #14211b;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  overflow: hidden;
}

.ts-thumb-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.ts-thumb-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  color: rgba(255, 255, 255, 0.65);
  font-size: 11px;
}

.ts-thumb-metric-badge {
  position: absolute;
  left: 6px;
  bottom: 6px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(16, 28, 22, 0.78);
  color: #d8f3dc;
  font-size: 10.5px;
  font-weight: 600;
}

.ts-thumb-foot {
  padding: 7px 9px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.ts-thumb-val {
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
}

.ts-thumb-val small {
  color: var(--agy-text-muted, #7b8e84);
  margin-left: 2px;
  font-size: 11px;
}

.ts-pick-cmp-btn {
  border: 1px solid var(--agy-border-strong, #cfdbd4);
  background: #ffffff;
  color: var(--agy-text-secondary, #4a5d53);
  border-radius: 5px;
  padding: 2px 7px;
  font-size: 11px;
  cursor: pointer;
  transition: all 0.14s ease;
}

.ts-pick-cmp-btn:hover {
  border-color: var(--agy-primary, #2d6a4f);
  color: var(--agy-primary, #2d6a4f);
}

.ts-pick-cmp-btn.active {
  background: var(--agy-primary, #2d6a4f);
  border-color: var(--agy-primary, #2d6a4f);
  color: #ffffff;
  font-weight: 600;
}

.ts-table-card {
  padding-bottom: 6px;
}

/* ==================== Spectral & AgriModel Forms ==================== */
.ds-empty-banner {
  padding: 12px 14px;
  border-radius: 8px;
  background: #f8faf9;
  border: 1px dashed var(--agy-border-strong, #cfdbd4);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.ds-opt-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ds-opt-name {
  font-weight: 600;
  color: var(--agy-text-primary, #16241d);
}

.ds-opt-meta {
  margin-left: auto;
  font-size: 12px;
  color: var(--agy-text-muted, #7b8e84);
}

.ds-meta-strip {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.ds-meta-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 6px;
  background: var(--agy-surface-subtle, #f8faf9);
  border: 1px solid var(--agy-border, #e4ebe7);
  font-size: 12px;
  color: var(--agy-text-secondary, #4a5d53);
}

.ds-meta-pill.geo-ok {
  background: #effaf4;
  border-color: #b7e4c7;
  color: #1f5c41;
}

.ds-meta-pill.geo-warn {
  background: #fffbeb;
  border-color: #fde68a;
  color: #b45309;
}

.an-field-tip {
  margin-top: 6px;
  font-size: 12px;
  color: var(--agy-text-muted, #7b8e84);
}

.addon-btn {
  padding: 0 4px;
  height: auto;
}

.batch-picker-bar {
  display: flex;
  align-items: center;
  gap: 12px;
}

.batch-count-label {
  font-size: 12.5px;
  color: var(--agy-text-secondary, #4a5d53);
}

.batch-file-chips {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.batch-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: 6px;
  background: #f4f7f5;
  border: 1px solid #dfe8e3;
  font-size: 11.5px;
  color: var(--agy-text-secondary, #4a5d53);
}

.batch-chip.more {
  background: #e9f5ee;
  color: #2d6a4f;
  font-weight: 600;
}

.chip-rm {
  font-size: 10px;
  cursor: pointer;
  color: #94a39b;
}

.chip-rm:hover {
  color: #dc2626;
}

/* 11 Presets Grid */
.preset-cards-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(215px, 1fr));
  gap: 8px;
}

.preset-idx-card {
  padding: 9px 11px;
  border-radius: 8px;
  border: 1px solid var(--agy-border, #e4ebe7);
  background: var(--agy-surface-subtle, #f8faf9);
  cursor: pointer;
  transition: all 0.15s ease;
}

.preset-idx-card:hover {
  border-color: var(--agy-primary-border, #b7e4c7);
  background: #ffffff;
}

.preset-idx-card.active {
  border-color: var(--agy-primary, #2d6a4f);
  background: #effaf4;
  box-shadow: 0 0 0 1px rgba(45, 106, 79, 0.18);
}

.preset-idx-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 4px;
}

.preset-idx-code {
  font-weight: 700;
  font-size: 13.5px;
  color: var(--agy-primary, #2d6a4f);
}

.preset-idx-cn {
  font-size: 11.5px;
  color: var(--agy-text-secondary, #4a5d53);
}

.preset-idx-formula {
  display: block;
  font-size: 11px;
  color: var(--agy-text-muted, #7b8e84);
  font-family: 'SFMono-Regular', Consolas, monospace;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* Custom Calculator */
.custom-name-row {
  margin-bottom: 8px;
}

.calc-panel {
  border: 1px solid var(--agy-border, #e4ebe7);
  border-radius: 8px;
  overflow: hidden;
  background: #f9fbfa;
}

.calc-display {
  position: relative;
  background: #ffffff;
  border-bottom: 1px solid #edf2ef;
}

.calc-display .formula-input {
  font-family: 'SFMono-Regular', Consolas, monospace;
  font-size: 13.5px;
  border: none;
  border-radius: 0;
  padding-right: 30px;
}

.calc-display .formula-input:focus {
  box-shadow: none;
}

.calc-clear-btn {
  position: absolute;
  right: 4px;
  top: 4px;
  color: #94a39b;
}

.calc-section {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-bottom: 1px dashed #e9efec;
}

.calc-section:last-child {
  border-bottom: none;
}

.calc-section-label {
  width: 34px;
  font-size: 11px;
  font-weight: 600;
  color: #889b91;
  text-align: right;
  flex-shrink: 0;
}

.calc-btn-group {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.calc-btn {
  height: 27px;
  font-size: 12px;
  border-radius: 6px;
}

.band-btn {
  border-left: 3px solid var(--band-color);
  font-weight: 600;
}

.band-wave {
  font-size: 10px;
  color: #94a39b;
  margin-left: 3px;
  font-weight: 400;
}

.op-btn {
  min-width: 34px;
  font-weight: 700;
}

.fn-btn {
  font-family: 'SFMono-Regular', Consolas, monospace;
}

/* Colormap Swatch Bar */
.colormap-bar {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #edf2ef;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.colormap-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--agy-text-secondary, #4a5d53);
}

.colormap-swatches {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.cm-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 7px;
  border: 1px solid var(--agy-border, #e4ebe7);
  background: #ffffff;
  font-size: 12px;
  color: var(--agy-text-secondary, #4a5d53);
  cursor: pointer;
  transition: all 0.14s ease;
}

.cm-pill.active {
  border-color: var(--agy-primary, #2d6a4f);
  background: #effaf4;
  color: var(--agy-primary, #2d6a4f);
  font-weight: 600;
}

.cm-ramp {
  width: 28px;
  height: 10px;
  border-radius: 3px;
  border: 1px solid rgba(0, 0, 0, 0.12);
}

/* Field Binding Controls */
.match-mode-banner {
  padding: 9px 12px;
  border-radius: 8px;
  background: #effaf4;
  border: 1px solid #c3e8d2;
  font-size: 12px;
  color: #1f5c41;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  line-height: 1.55;
}

.compact-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.compact-field label {
  font-size: 12px;
  font-weight: 600;
  color: var(--agy-text-secondary, #4a5d53);
}

.field-label-flex {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.reset-dir-link {
  font-size: 11.5px;
  color: var(--agy-primary, #2d6a4f);
  cursor: pointer;
}

.agy-date-input {
  height: 32px;
  width: 100%;
  padding: 0 10px;
  border-radius: 8px;
  border: 1px solid #d9d9d9;
  background: #ffffff;
  color: var(--agy-text-primary, #16241d);
  font-size: 13px;
  font-family: inherit;
  outline: none;
  transition: border-color 0.16s ease;
}

.agy-date-input:hover,
.agy-date-input:focus {
  border-color: var(--agy-primary, #2d6a4f);
}

.an-submit-btn {
  height: 44px;
  font-weight: 600;
  font-size: 14.5px;
  border-radius: 9px;
}

/* ==================== AgriModel Workspace ==================== */
.agri-mode-bar {
  padding: 10px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.agri-mode-hint {
  font-size: 12px;
  color: var(--agy-text-muted, #7b8e84);
}

.agri-models-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 10px;
}

.agri-model-card {
  padding: 13px 14px;
  border-radius: 10px;
  border: 1px solid var(--agy-border, #e4ebe7);
  background: #ffffff;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 6px;
  transition: all 0.16s ease;
}

.agri-model-card:hover {
  border-color: var(--agy-primary-border, #b7e4c7);
  transform: translateY(-1px);
}

.agri-model-card.active {
  border-color: var(--agy-primary, #2d6a4f);
  background: linear-gradient(180deg, #f3fbf6 0%, #ffffff 100%);
  box-shadow: 0 0 0 2px rgba(45, 106, 79, 0.15);
}

.agri-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.agri-card-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
}

.agri-card-unit {
  font-size: 11px;
  color: var(--agy-text-muted, #7b8e84);
}

.agri-card-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
}

.agri-card-desc {
  font-size: 12px;
  color: var(--agy-text-secondary, #4a5d53);
  line-height: 1.55;
  flex: 1;
}

.agri-card-formula code {
  display: block;
  font-size: 11px;
  padding: 3px 7px;
  border-radius: 5px;
  background: #f4f8f5;
  color: #2d6a4f;
  font-family: 'SFMono-Regular', Consolas, monospace;
}

/* Cloud Catalog */
.cloud-catalog-wrap {
  flex: 1;
  min-height: 0;
  display: flex;
  overflow: hidden;
}

.cloud-list-col {
  width: 310px;
  flex-shrink: 0;
  border-right: 1px solid #edf2ef;
  display: flex;
  flex-direction: column;
}

.cloud-list-head {
  padding: 12px;
  border-bottom: 1px solid #edf2ef;
}

.cloud-count {
  font-size: 11.5px;
  color: var(--agy-text-muted, #7b8e84);
  margin-top: 6px;
}

.cloud-list-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.cloud-item-card {
  padding: 10px 11px;
  border-radius: 8px;
  border: 1px solid #edf2ef;
  background: #fafcfb;
  cursor: pointer;
  transition: all 0.15s ease;
}

.cloud-item-card:hover {
  border-color: var(--agy-primary-border, #b7e4c7);
}

.cloud-item-card.active {
  border-color: var(--agy-primary, #2d6a4f);
  background: #effaf4;
}

.cloud-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 4px;
}

.cloud-item-name {
  font-weight: 600;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cloud-item-desc {
  font-size: 11.5px;
  color: var(--agy-text-muted, #7b8e84);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  margin-bottom: 6px;
}

.cloud-item-meta {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: #8fa197;
}

.cloud-detail-col {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
  padding: 20px 24px;
}

.cloud-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 44px 16px;
  color: var(--agy-text-muted, #7b8e84);
  font-size: 12.5px;
  text-align: center;
}

.cloud-empty.full {
  height: 100%;
}

.cloud-detail-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.cloud-detail-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.cloud-detail-title-row h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
}

.cloud-detail-sub {
  font-size: 12.5px;
  color: var(--agy-text-muted, #7b8e84);
  margin-top: 4px;
}

.cloud-desc-box {
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--agy-surface-subtle, #f8faf9);
  border: 1px solid var(--agy-border, #e4ebe7);
}

.box-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--agy-text-secondary, #4a5d53);
  margin-bottom: 6px;
}

.cloud-desc-box p {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
}

.cloud-spec-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.spec-item {
  padding: 11px 14px;
  border-radius: 8px;
  border: 1px solid #edf2ef;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.spec-item > span {
  font-size: 11.5px;
  color: var(--agy-text-muted, #7b8e84);
}

.spec-num {
  font-size: 18px;
  color: var(--agy-primary, #2d6a4f);
}

/* ==================== Spatial Agronomic Map ==================== */
.spatial-toolbar {
  padding: 10px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.spatial-toolbar-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.spatial-ctrl-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--agy-text-secondary, #4a5d53);
}

.spatial-stage-wrap {
  position: relative;
  flex: 1;
  min-height: 0;
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid var(--agy-border, #e4ebe7);
  background: #e9efec;
}

.spatial-map-canvas {
  width: 100%;
  height: 100%;
}

.spatial-empty-overlay {
  position: absolute;
  top: 50%;
  left: 42%;
  transform: translate(-50%, -50%);
  z-index: 60;
  background: rgba(255, 255, 255, 0.95);
  padding: 20px 26px;
  border-radius: 12px;
  box-shadow: var(--agy-shadow-md);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  text-align: center;
}

/* Bottom-Left Legend */
.spatial-legend-card {
  position: absolute;
  left: 14px;
  bottom: 14px;
  z-index: 55;
  width: 236px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(8px);
  border: 1px solid var(--agy-border, #e4ebe7);
  border-radius: 10px;
  padding: 10px 12px;
  box-shadow: var(--agy-shadow-md);
}

.legend-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 700;
  margin-bottom: 7px;
  padding-bottom: 5px;
  border-bottom: 1px solid #edf2ef;
}

.legend-count {
  font-size: 11px;
  font-weight: 500;
  color: var(--agy-text-muted, #7b8e84);
}

.legend-stops {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.legend-row {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 11.5px;
}

.legend-swatch {
  width: 14px;
  height: 10px;
  border-radius: 3px;
  flex-shrink: 0;
}

.legend-range {
  width: 72px;
  font-size: 11px;
  color: var(--agy-text-primary, #16241d);
  flex-shrink: 0;
}

.legend-desc {
  color: var(--agy-text-secondary, #4a5d53);
  font-size: 11px;
}

/* Floating Right Inspector */
.spatial-inspector-card {
  position: absolute;
  top: 14px;
  right: 14px;
  z-index: 55;
  width: 306px;
  max-height: calc(100% - 28px);
  overflow-y: auto;
  background: rgba(255, 255, 255, 0.96);
  backdrop-filter: blur(10px);
  border: 1px solid var(--agy-border, #e4ebe7);
  border-radius: 11px;
  padding: 12px 14px;
  box-shadow: var(--agy-shadow-md);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.inspector-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 8px;
  border-bottom: 1px solid #edf2ef;
}

.inspector-name-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 14px;
}

.inspector-area {
  font-size: 12px;
  font-weight: 600;
  color: var(--agy-primary, #2d6a4f);
}

.inspector-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 5px;
}

.inspector-kpi-box {
  padding: 10px 12px;
  border-radius: 8px;
  background: #f6f9f7;
  border: 1px solid #e3ece7;
  border-left: 4px solid #2d6a4f;
}

.inspector-kpi-top {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--agy-text-muted, #7b8e84);
}

.inspector-kpi-val {
  font-size: 20px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
  margin: 3px 0;
}

.inspector-kpi-val small {
  font-size: 12px;
  font-weight: 500;
  color: var(--agy-text-muted, #7b8e84);
  margin-left: 3px;
}

.inspector-kpi-sub {
  font-size: 11.5px;
  color: var(--agy-text-secondary, #4a5d53);
}

.inspector-sub-label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--agy-text-secondary, #4a5d53);
  margin-bottom: 4px;
}

.inspector-no-data,
.inspector-empty {
  padding: 18px 10px;
  text-align: center;
  font-size: 12px;
  color: var(--agy-text-muted, #7b8e84);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.inspector-foot {
  padding-top: 8px;
  border-top: 1px solid #edf2ef;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

/* ==================== 3. Right Job Queue Rail (330px) ==================== */
.an-queue-rail {
  width: 330px;
  flex-shrink: 0;
  background: var(--agy-surface, #ffffff);
  border: 1px solid var(--agy-border, #e4ebe7);
  border-radius: var(--agy-radius-md, 10px);
  box-shadow: var(--agy-shadow-sm);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: width 0.2s ease;
}

.an-queue-rail.collapsed {
  width: 42px;
}

.an-queue-strip {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-top: 16px;
  gap: 12px;
  cursor: pointer;
}

.an-queue-strip:hover {
  background: #f4f8f5;
}

.an-strip-text {
  writing-mode: vertical-lr;
  font-size: 12px;
  color: var(--agy-text-secondary, #4a5d53);
  letter-spacing: 2px;
}

.an-queue-head {
  padding: 11px 12px;
  border-bottom: 1px solid #edf2ef;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.an-queue-title {
  font-size: 14px;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 6px;
}

.an-queue-tabs {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 4px;
  padding: 6px 8px;
  background: #f5f8f6;
  border-bottom: 1px solid #edf2ef;
}

.an-qtab {
  border: none;
  background: transparent;
  padding: 4px 6px;
  border-radius: 6px;
  font-size: 11.5px;
  color: var(--agy-text-secondary, #4a5d53);
  cursor: pointer;
}

.an-qtab.active {
  background: #ffffff;
  color: var(--agy-primary, #2d6a4f);
  font-weight: 600;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
}

.an-queue-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.an-queue-empty {
  padding: 48px 12px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  color: var(--agy-text-muted, #7b8e84);
  font-size: 12.5px;
}

.an-job-card {
  padding: 10px 11px 8px;
  border-radius: 8px;
  border: 1px solid #e8efeb;
  background: #fafcfb;
  border-left: 3px solid #cbd5e1;
}

.an-job-card.st-running {
  border-left-color: #2563eb;
  background: #f5f9ff;
}

.an-job-card.st-completed {
  border-left-color: #2d6a4f;
}

.an-job-card.st-failed {
  border-left-color: #dc2626;
  background: #fff5f5;
}

.an-job-top {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 5px;
}

.an-job-idx {
  font-weight: 700;
  font-size: 13px;
  color: var(--agy-text-primary, #16241d);
}

.an-batch-pill {
  margin-left: auto;
  font-size: 10.5px;
  padding: 0 6px;
  border-radius: 999px;
  background: #e9f5ee;
  color: #2d6a4f;
  font-weight: 600;
}

.an-job-file {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--agy-text-muted, #7b8e84);
}

.an-job-file > span:first-of-type {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.an-job-time {
  flex-shrink: 0;
  font-size: 11px;
}

.an-job-archived {
  margin-top: 6px;
  padding: 3px 8px;
  border-radius: 5px;
  background: #effaf4;
  border: 1px solid #c3e8d2;
  color: #1f5c41;
  font-size: 11px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
}

.an-job-archived:hover {
  background: #e0f5ea;
}

.an-job-err {
  margin-top: 6px;
  padding: 4px 8px;
  font-size: 11px;
}

.an-job-actions {
  margin-top: 6px;
  padding-top: 5px;
  border-top: 1px solid #edf2ef;
  display: flex;
  align-items: center;
  gap: 2px;
}

.report-btn {
  padding: 0 4px;
  font-size: 12px;
  font-weight: 600;
}

/* ==================== Report & Preview Modals ==================== */
.rep-modal-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.rep-scope-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.rep-scope-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--agy-text-secondary, #4a5d53);
}

.rep-main-grid {
  display: grid;
  grid-template-columns: 1.05fr 1fr;
  gap: 14px;
}

.rep-img-col {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rep-img-stage {
  height: 310px;
  border-radius: 9px;
  background: #131f19;
  border: 1px solid var(--agy-border, #e4ebe7);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.rep-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.rep-img-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  color: rgba(255, 255, 255, 0.7);
  font-size: 12px;
}

.rep-file-btns {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.rep-stats-col {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.rep-hist-card {
  padding: 10px 12px;
  border-radius: 9px;
  border: 1px solid var(--agy-border, #e4ebe7);
  background: #ffffff;
}

.rep-sec-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--agy-text-primary, #16241d);
  margin-bottom: 8px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.rep-metrics-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.rep-m-cell {
  padding: 8px 11px;
  border-radius: 8px;
  background: var(--agy-surface-subtle, #f8faf9);
  border: 1px solid #e6eeea;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.rep-m-cell span {
  font-size: 11px;
  color: var(--agy-text-muted, #7b8e84);
}

.rep-m-cell strong {
  font-size: 13.5px;
  color: var(--agy-text-primary, #16241d);
  font-variant-numeric: tabular-nums;
}

.rep-m-cell small {
  font-size: 11px;
  font-weight: 500;
  color: #2d6a4f;
  margin-left: 4px;
}

.rep-zonal-box {
  padding: 11px 14px;
  border-radius: 9px;
  background: #f6faf7;
  border: 1px solid #d5e8dc;
}

.rep-zonal-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.rep-zonal-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 6px 10px;
  border-radius: 6px;
  background: #ffffff;
  border: 1px solid #e6efe9;
  font-size: 12.5px;
}

.rep-bind-card {
  padding: 12px 14px;
  border-radius: 9px;
  background: linear-gradient(180deg, #f8fbf9 0%, #f1f7f3 100%);
  border: 1px solid var(--agy-primary-border, #b7e4c7);
}

.rep-bind-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.rec-prev-img-box {
  height: 340px;
  border-radius: 9px;
  background: #131f19;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.rec-prev-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.rec-notes-line {
  margin-top: 10px;
  padding: 8px 12px;
  border-radius: 7px;
  background: #f8faf9;
  font-size: 12.5px;
  color: var(--agy-text-secondary, #4a5d53);
}

.rec-prev-foot {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}

/* Shared Typography Helpers */
.num-mono {
  font-variant-numeric: tabular-nums;
}

.font-600 {
  font-weight: 600;
}

.text-muted {
  color: var(--agy-text-muted, #7b8e84);
}
</style>
