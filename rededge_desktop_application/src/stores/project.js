import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const GROWTH_STAGE_OPTIONS = [
  { value: '播种出苗期', label: '播种出苗期' },
  { value: '苗期', label: '苗期' },
  { value: '分蘖/返青期', label: '分蘖 / 返青期' },
  { value: '拔节期', label: '拔节期' },
  { value: '孕穗/现蕾期', label: '孕穗 / 现蕾期' },
  { value: '抽穗扬花期', label: '抽穗扬花期' },
  { value: '灌浆结实期', label: '灌浆结实期' },
  { value: '成熟收获期', label: '成熟收获期' }
]

export const DATASET_TYPE_META = {
  raw: { label: '原始影像集', color: 'blue', badge: '#2563eb' },
  calibrated: { label: '辐射定标集', color: 'cyan', badge: '#0891b2' },
  aligned: { label: '配准成果集', color: 'green', badge: '#2d6a4f' },
  orthomosaic: { label: '正射影像图', color: 'purple', badge: '#7c3aed' }
}

export const useProjectStore = defineStore('project', () => {
  const projects = ref([])
  const activeProject = ref(null)
  const projectDirs = ref(null)
  const defaultWorkspaceRoot = ref('')
  const loading = ref(false)

  const datasets = ref([])
  const datasetsLoading = ref(false)

  const timeSeriesRecords = ref([])
  const timeSeriesLoading = ref(false)

  // Cross-module organic handoff intent
  const workflowIntent = ref(null)

  const activeProjectId = computed(() => activeProject.value?.id ?? null)

  // Datasets scoped to active project (or unassigned global datasets if desired)
  const currentProjectDatasets = computed(() => {
    if (!activeProjectId.value) return datasets.value
    return datasets.value.filter(
      d => d.projectId === activeProjectId.value || d.projectId === null
    )
  })

  const rawDatasets = computed(() =>
    currentProjectDatasets.value.filter(d => d.type === 'raw')
  )

  const calibratedDatasets = computed(() =>
    currentProjectDatasets.value.filter(d => d.type === 'calibrated')
  )

  const processedDatasets = computed(() =>
    currentProjectDatasets.value.filter(d =>
      ['calibrated', 'aligned', 'orthomosaic'].includes(d.type)
    )
  )

  const analyzableDatasets = computed(() =>
    currentProjectDatasets.value.filter(d =>
      ['aligned', 'orthomosaic', 'calibrated', 'raw'].includes(d.type)
    )
  )

  const currentProjectTimeSeries = computed(() => {
    if (!activeProjectId.value) return timeSeriesRecords.value
    return timeSeriesRecords.value.filter(
      r => !r.projectId || r.projectId === activeProjectId.value
    )
  })

  // Initialize project workspace & datasets on app boot
  async function initialize() {
    loading.value = true
    try {
      const rootRes = await window.electronAPI?.project?.getDefaultWorkspaceRoot?.()
      if (rootRes?.success) {
        defaultWorkspaceRoot.value = rootRes.directory
      }
      await loadProjects()
      await Promise.all([loadDatasets(), loadTimeSeries()])
    } catch (e) {
      console.error('[ProjectStore] Initialize error:', e)
    } finally {
      loading.value = false
    }
  }

  async function loadProjects() {
    const allRes = await window.electronAPI?.project?.getAll?.()
    if (allRes?.success) {
      projects.value = allRes.projects || []
    }
    const activeRes = await window.electronAPI?.project?.getActive?.()
    if (activeRes?.success) {
      activeProject.value = activeRes.project || null
      projectDirs.value = activeRes.dirs || null
    }
  }

  async function setActiveProject(id) {
    const res = await window.electronAPI?.project?.setActive?.(id)
    if (res?.success) {
      activeProject.value = res.project || null
      projectDirs.value = res.dirs || null
      await Promise.all([loadDatasets(), loadTimeSeries()])
    }
    return res
  }

  async function createProject(payload) {
    const res = await window.electronAPI?.project?.create?.(payload)
    if (res?.success) {
      await loadProjects()
      await Promise.all([loadDatasets(), loadTimeSeries()])
    }
    return res
  }

  async function updateProject(id, updates) {
    const res = await window.electronAPI?.project?.update?.(id, updates)
    if (res?.success) {
      await loadProjects()
    }
    return res
  }

  async function deleteProject(id) {
    const res = await window.electronAPI?.project?.delete?.(id)
    if (res?.success) {
      await loadProjects()
      await loadDatasets()
    }
    return res
  }

  async function ensureProjectDirs(id = null) {
    const res = await window.electronAPI?.project?.ensureDirs?.(id ?? activeProjectId.value)
    if (res?.success && (!id || id === activeProjectId.value)) {
      projectDirs.value = res.dirs
    }
    return res
  }

  // Datasets
  async function loadDatasets(filters = {}) {
    datasetsLoading.value = true
    try {
      const res = await window.electronAPI?.dataset?.getAll?.(filters)
      if (res?.success) {
        datasets.value = (res.datasets || []).sort(
          (a, b) => new Date(b.createdAt) - new Date(a.createdAt)
        )
      }
    } catch (e) {
      console.error('[ProjectStore] loadDatasets failed:', e)
    } finally {
      datasetsLoading.value = false
    }
  }

  async function scanPath(targetPath) {
    return await window.electronAPI?.dataset?.scanPath?.(targetPath)
  }

  async function createDataset(payload) {
    const merged = {
      projectId: payload.projectId !== undefined ? payload.projectId : activeProjectId.value,
      ...payload
    }
    const res = await window.electronAPI?.dataset?.create?.(merged)
    if (res?.success) {
      await loadDatasets()
    }
    return res
  }

  async function rescanDataset(id) {
    const res = await window.electronAPI?.dataset?.rescan?.(id)
    if (res?.success) {
      await loadDatasets()
    }
    return res
  }

  async function updateDataset(id, updates) {
    const res = await window.electronAPI?.dataset?.update?.(id, updates)
    if (res?.success) {
      const idx = datasets.value.findIndex(d => d.id === id)
      if (idx !== -1) datasets.value[idx] = res.dataset
    }
    return res
  }

  async function deleteDataset(id) {
    const res = await window.electronAPI?.dataset?.delete?.(id)
    if (res?.success) {
      datasets.value = datasets.value.filter(d => d.id !== id)
    }
    return res
  }

  // Time-series records
  async function loadTimeSeries(filters = {}) {
    timeSeriesLoading.value = true
    try {
      const res = await window.electronAPI?.timeseries?.getAll?.(filters)
      if (res?.success) {
        timeSeriesRecords.value = res.records || []
      }
    } catch (e) {
      console.error('[ProjectStore] loadTimeSeries failed:', e)
    } finally {
      timeSeriesLoading.value = false
    }
  }

  async function createTimeSeriesRecord(record) {
    const res = await window.electronAPI?.timeseries?.create?.({
      projectId: record.projectId !== undefined ? record.projectId : activeProjectId.value,
      ...record
    })
    if (res?.success) {
      await loadTimeSeries()
    }
    return res
  }

  async function updateTimeSeriesRecord(id, updates) {
    const res = await window.electronAPI?.timeseries?.update?.(id, updates)
    if (res?.success) {
      await loadTimeSeries()
    }
    return res
  }

  async function deleteTimeSeriesRecord(id) {
    const res = await window.electronAPI?.timeseries?.delete?.(id)
    if (res?.success) {
      timeSeriesRecords.value = timeSeriesRecords.value.filter(r => r.id !== id)
    }
    return res
  }

  async function exportTimeSeriesCsv(rows, defaultFilename) {
    return await window.electronAPI?.timeseries?.exportCsv?.({ rows, defaultFilename })
  }

  // Workflow cross-module handoff helpers
  function setWorkflowIntent(intent) {
    workflowIntent.value = intent ? { ...intent, _ts: Date.now() } : null
  }

  function consumeWorkflowIntent(expectedTarget = null) {
    if (!workflowIntent.value) return null
    if (expectedTarget && workflowIntent.value.target !== expectedTarget) return null
    const snapshot = { ...workflowIntent.value }
    workflowIntent.value = null
    return snapshot
  }

  return {
    projects,
    activeProject,
    activeProjectId,
    projectDirs,
    defaultWorkspaceRoot,
    loading,
    datasets,
    datasetsLoading,
    currentProjectDatasets,
    rawDatasets,
    calibratedDatasets,
    processedDatasets,
    analyzableDatasets,
    timeSeriesRecords,
    timeSeriesLoading,
    currentProjectTimeSeries,
    workflowIntent,
    initialize,
    loadProjects,
    setActiveProject,
    createProject,
    updateProject,
    deleteProject,
    ensureProjectDirs,
    loadDatasets,
    scanPath,
    createDataset,
    rescanDataset,
    updateDataset,
    deleteDataset,
    loadTimeSeries,
    createTimeSeriesRecord,
    updateTimeSeriesRecord,
    deleteTimeSeriesRecord,
    exportTimeSeriesCsv,
    setWorkflowIntent,
    consumeWorkflowIntent
  }
})
