import Store from 'electron-store'
import crypto from 'crypto'
import os from 'os'

const FORCED_ADMIN_SERVER_URL = 'http://rededge.littleking.site/api'
const FORCED_ADMIN_SERVER_ENABLED = 'true'

// Initialize electron-store with schema
const store = new Store({
  defaults: {
    camera_profiles: [],
    app_settings: {
      download_directory: '',
      download_max_concurrent: '1',
      preview_refresh_rate: '0.5',
      status_refresh_rate: '3',
      request_timeout: '30000',
      enable_logging: 'true',
      camera_proxy_enabled: 'false',
      camera_proxy_url: '',
      // 管理服务器设置
      admin_server_url: FORCED_ADMIN_SERVER_URL,
      admin_server_enabled: FORCED_ADMIN_SERVER_ENABLED,
      admin_heartbeat_interval: '300000',
      client_registered: 'false',
      last_heartbeat_at: null,
      // 项目工作空间根目录
      workspace_root_directory: '',
      active_project_id: null
    },
    recent_captures: [],
    download_queue: [],
    capture_jobs: [],
    license_state: {
      id: 1,
      status: 'trial',
      device_fingerprint: '',
      activation_code: '',
      license_type: '',
      offline_mode: false,
      expiry_at: null,
      last_check_at: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString()
    },
    // 辐射定标记录
    calibration_records: [],
    // 配准矩阵记录
    warp_matrices_records: [],
    // 配准矩阵计算任务
    warp_matrix_jobs: [],
    // 配准任务记录
    alignment_jobs: [],
    // 批处理任务记录
    batch_jobs: [],
    // 光谱分析任务记录
    analysis_jobs: [],
    // 地块记录
    field_records: [],
    // 项目管理记录
    projects: [],
    // 数据集记录（原始数据 / 定标数据 / 配准数据 / 正射影像）
    datasets: [],
    // 地块级时序分析记录
    field_timeseries_records: []
  }
})

const FINGERPRINT_SALT = 'rededge-license-salt-v1'

function getPrimaryMacAddress() {
  const nets = os.networkInterfaces()
  for (const name of Object.keys(nets)) {
    for (const net of nets[name]) {
      if (net.family === 'IPv4' && !net.internal && net.mac && net.mac !== '00:00:00:00:00:00') {
        return net.mac
      }
    }
  }
  return '00:00:00:00:00:00'
}

function buildDeviceFingerprint() {
  const osInfo = `${os.platform()}|${os.release()}|${os.arch()}`
  const cpuModel = os.cpus()[0]?.model || 'unknown'
  const machineId = os.hostname() || 'unknown'
  const mac = getPrimaryMacAddress()
  const raw = `${osInfo}|${cpuModel}|${machineId}|${mac}|${FINGERPRINT_SALT}`
  return crypto.createHash('sha256').update(raw).digest('hex')
}

class DatabaseService {
  constructor() {
    this.store = store
  }

  initialize() {
    console.log('[DatabaseService] Initializing electron-store...')

    // Ensure license state has device fingerprint initialized
    const license = this.getLicenseState()
    if (!license.device_fingerprint) {
      const deviceFingerprint = buildDeviceFingerprint()
      this.updateLicenseState({
        device_fingerprint: deviceFingerprint,
        created_at: new Date().toISOString()
      })
      this.updateAdminSettings({
        client_registered: 'false'
      })
    }

    // Enforce management server configuration on startup
    this.updateAdminSettings({
      admin_server_url: FORCED_ADMIN_SERVER_URL,
      admin_server_enabled: FORCED_ADMIN_SERVER_ENABLED
    })

    console.log('[DatabaseService] Database initialized successfully')
  }

  // Helper: Generate auto-increment ID
  _getNextId(arrayKey) {
    const items = this.store.get(arrayKey, [])
    if (items.length === 0) return 1
    return Math.max(...items.map(item => item.id)) + 1
  }

  // Camera Profiles Repository
  getAllProfiles() {
    return this.store.get('camera_profiles', [])
  }

  getActiveProfile() {
    const profiles = this.getAllProfiles()
    return profiles.find(p => p.is_active === 1) || null
  }

  getProfile(id) {
    const profiles = this.getAllProfiles()
    return profiles.find(p => p.id === id) || null
  }

  createProfile(profile) {
    const profiles = this.getAllProfiles()
    const now = new Date().toISOString()
    const id = this._getNextId('camera_profiles')

    const newProfile = {
      id,
      name: profile.name,
      protocol: profile.protocol || 'http',
      host: profile.host,
      port: profile.port,
      path_prefix: profile.path_prefix || '',
      is_active: 0,
      last_ok_at: null,
      consecutive_failures: 0,
      created_at: now,
      updated_at: now
    }

    profiles.push(newProfile)
    this.store.set('camera_profiles', profiles)
    return id
  }

  updateProfile(id, updates) {
    const profiles = this.getAllProfiles()
    const index = profiles.findIndex(p => p.id === id)

    if (index === -1) return

    const now = new Date().toISOString()
    profiles[index] = {
      ...profiles[index],
      ...updates,
      updated_at: now
    }

    this.store.set('camera_profiles', profiles)
  }

  deleteProfile(id) {
    const profiles = this.getAllProfiles()
    const filtered = profiles.filter(p => p.id !== id)
    this.store.set('camera_profiles', filtered)
  }

  setActiveProfile(id) {
    const profiles = this.getAllProfiles()
    const updated = profiles.map(p => ({
      ...p,
      is_active: p.id === id ? 1 : 0
    }))
    this.store.set('camera_profiles', updated)
  }

  // Settings Repository
  getSetting(key) {
    const settings = this.store.get('app_settings', {})
    return settings[key] || null
  }

  setSetting(key, value) {
    const settings = this.store.get('app_settings', {})
    settings[key] = value
    this.store.set('app_settings', settings)
  }

  getAllSettings() {
    return this.store.get('app_settings', {})
  }

  // Admin Server Settings
  getAdminSettings() {
    const settings = this.getAllSettings()
    return {
      admin_server_url: FORCED_ADMIN_SERVER_URL,
      admin_server_enabled: FORCED_ADMIN_SERVER_ENABLED,
      admin_heartbeat_interval: settings.admin_heartbeat_interval || '300000',
      client_registered: settings.client_registered || 'false',
      last_heartbeat_at: settings.last_heartbeat_at || null
    }
  }

  updateAdminSettings(updates) {
    const current = this.getAllSettings()
    const updated = {
      ...current,
      ...updates
    }
    // Force management server settings regardless of stored values
    updated.admin_server_url = FORCED_ADMIN_SERVER_URL
    updated.admin_server_enabled = FORCED_ADMIN_SERVER_ENABLED
    this.store.set('app_settings', updated)
  }

  // Recent Captures Repository
  getRecentCaptures() {
    return this.store.get('recent_captures', [])
  }

  setRecentCaptures(captures) {
    const safeCaptures = Array.isArray(captures) ? captures : []
    this.store.set('recent_captures', safeCaptures)
  }

  // Download Queue Repository
  getAllDownloads() {
    return this.store.get('download_queue', [])
  }

  getPendingDownloads() {
    const downloads = this.getAllDownloads()
    return downloads.filter(d => d.status === 'pending' || d.status === 'downloading')
  }

  getDownload(id) {
    const downloads = this.getAllDownloads()
    return downloads.find(d => d.id === id) || null
  }

  createDownload(download) {
    const downloads = this.getAllDownloads()
    const now = new Date().toISOString()
    const id = this._getNextId('download_queue')

    const newDownload = {
      id,
      camera_profile_id: download.camera_profile_id,
      remote_path: download.remote_path,
      local_path: download.local_path,
      status: download.status || 'pending',
      total_bytes: download.total_bytes || 0,
      downloaded_bytes: download.downloaded_bytes || 0,
      type: download.type || 'file',
      total_files: download.total_files || (download.type === 'folder' ? 0 : 1),
      completed_files: download.completed_files || 0,
      pending_files: download.pending_files || [],
      all_files: download.all_files || [],
      error_message: null,
      created_at: now,
      updated_at: now
    }

    downloads.push(newDownload)
    this.store.set('download_queue', downloads)
    return id
  }

  updateDownload(id, updates) {
    const downloads = this.getAllDownloads()
    const index = downloads.findIndex(d => d.id === id)

    if (index === -1) return

    const now = new Date().toISOString()
    downloads[index] = {
      ...downloads[index],
      ...updates,
      updated_at: now
    }

    this.store.set('download_queue', downloads)
  }

  deleteDownload(id) {
    const downloads = this.getAllDownloads()
    const filtered = downloads.filter(d => d.id !== id)
    this.store.set('download_queue', filtered)
  }

  // Capture Jobs Repository
  createCaptureJob(job) {
    const jobs = this.store.get('capture_jobs', [])
    const now = new Date().toISOString()
    const id = this._getNextId('capture_jobs')

    const newJob = {
      id,
      type: job.type,
      interval_sec: job.interval_sec,
      status: job.status,
      last_capture_id: null,
      created_at: now,
      updated_at: now
    }

    jobs.push(newJob)
    this.store.set('capture_jobs', jobs)
    return id
  }

  updateCaptureJob(id, updates) {
    const jobs = this.store.get('capture_jobs', [])
    const index = jobs.findIndex(j => j.id === id)

    if (index === -1) return

    const now = new Date().toISOString()
    jobs[index] = {
      ...jobs[index],
      ...updates,
      updated_at: now
    }

    this.store.set('capture_jobs', jobs)
  }

  getRecentCaptureJobs(limit = 10) {
    const jobs = this.store.get('capture_jobs', [])
    return jobs.slice(-limit).reverse()
  }

  // License Repository
  getLicenseState() {
    return this.store.get('license_state', {
      id: 1,
      status: 'trial',
      device_fingerprint: '',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString()
    })
  }

  updateLicenseState(updates) {
    const current = this.getLicenseState()
    const now = new Date().toISOString()

    const updated = {
      ...current,
      ...updates,
      id: 1, // Always keep id as 1
      updated_at: now
    }

    this.store.set('license_state', updated)
  }

  // Calibration Records Repository
  getAllCalibrationRecords() {
    return this.store.get('calibration_records', [])
  }

  getCalibrationRecord(id) {
    const records = this.getAllCalibrationRecords()
    return records.find(r => r.id === id) || null
  }

  getActiveCalibrationRecord() {
    const records = this.getAllCalibrationRecords()
    return records.find(r => r.is_active === true) || null
  }

  createCalibrationRecord(record) {
    const records = this.getAllCalibrationRecords()
    const now = new Date().toISOString()
    const id = this._getNextId('calibration_records')

    const newRecord = {
      id,
      serial: record.serial,
      panel_version: record.panel_version,
      min_wavelength: record.min_wavelength,
      min_reflectance: record.min_reflectance,
      max_wavelength: record.max_wavelength,
      max_reflectance: record.max_reflectance,
      band_reflectances: record.band_reflectances || {},
      panel_irradiance: record.panel_irradiance || [],
      is_active: false,
      notes: record.notes || '',
      created_at: now
    }

    records.push(newRecord)
    this.store.set('calibration_records', records)
    return id
  }

  updateCalibrationRecord(id, updates) {
    const records = this.getAllCalibrationRecords()
    const index = records.findIndex(r => r.id === id)

    if (index === -1) return

    records[index] = {
      ...records[index],
      ...updates
    }

    this.store.set('calibration_records', records)
  }

  setActiveCalibrationRecord(id) {
    const records = this.getAllCalibrationRecords()
    const updated = records.map(r => ({
      ...r,
      is_active: r.id === id
    }))
    this.store.set('calibration_records', updated)
  }

  deleteCalibrationRecord(id) {
    const records = this.getAllCalibrationRecords()
    const filtered = records.filter(r => r.id !== id)
    this.store.set('calibration_records', filtered)
  }

  // Warp Matrices Records Repository
  getAllWarpMatricesRecords() {
    return this.store.get('warp_matrices_records', [])
  }

  getWarpMatricesRecord(id) {
    const records = this.getAllWarpMatricesRecords()
    return records.find(r => r.id === id) || null
  }

  getActiveWarpMatricesRecord(cameraSerial = null) {
    const records = this.getAllWarpMatricesRecords()
    if (cameraSerial) {
      return records.find(r => r.camera_serial === cameraSerial && r.is_active === true) || null
    }
    return records.find(r => r.is_active === true) || null
  }

  getWarpMatricesRecordsByCameraSerial(cameraSerial) {
    const records = this.getAllWarpMatricesRecords()
    return records.filter(r => r.camera_serial === cameraSerial)
  }

  createWarpMatricesRecord(record) {
    const records = this.getAllWarpMatricesRecords()
    const now = new Date().toISOString()
    const id = this._getNextId('warp_matrices_records')

    const newRecord = {
      id,
      camera_serial: record.camera_serial,
      camera_model: record.camera_model,
      alignment_method: record.alignment_method,
      reference_band: record.reference_band,
      warp_matrices_path: record.warp_matrices_path,
      source_capture_id: record.source_capture_id || null,
      source_image_path: record.source_image_path || null,
      is_active: false,
      alignment_quality: record.alignment_quality || 0,
      cropped_dimensions: record.cropped_dimensions || null,
      notes: record.notes || '',
      created_at: now,
      updated_at: now
    }

    records.push(newRecord)
    this.store.set('warp_matrices_records', records)
    return id
  }

  updateWarpMatricesRecord(id, updates) {
    const records = this.getAllWarpMatricesRecords()
    const index = records.findIndex(r => r.id === id)

    if (index === -1) return

    const now = new Date().toISOString()
    records[index] = {
      ...records[index],
      ...updates,
      updated_at: now
    }

    this.store.set('warp_matrices_records', records)
  }

  setActiveWarpMatricesRecord(id) {
    const records = this.getAllWarpMatricesRecords()
    const targetRecord = records.find(r => r.id === id)
    if (!targetRecord) return

    // 只取消同一相机的其他记录的激活状态
    const updated = records.map(r => ({
      ...r,
      is_active: r.id === id ? true : (r.camera_serial === targetRecord.camera_serial ? false : r.is_active)
    }))
    this.store.set('warp_matrices_records', updated)
  }

  deleteWarpMatricesRecord(id) {
    const records = this.getAllWarpMatricesRecords()
    const filtered = records.filter(r => r.id !== id)
    this.store.set('warp_matrices_records', filtered)
  }

  // Warp Matrix Jobs Repository
  getAllWarpMatrixJobs() {
    return this.store.get('warp_matrix_jobs', [])
  }

  getWarpMatrixJobByJobId(jobId) {
    const jobs = this.getAllWarpMatrixJobs()
    return jobs.find(j => j.job_id === jobId) || null
  }

  getActiveWarpMatrixJob() {
    const jobs = this.getAllWarpMatrixJobs()
    return jobs.find(j => j.status === 'pending' || j.status === 'running') || null
  }

  createWarpMatrixJob(job) {
    const jobs = this.getAllWarpMatrixJobs()
    const now = new Date().toISOString()
    const id = this._getNextId('warp_matrix_jobs')

    const newJob = {
      id,
      job_id: job.job_id,
      status: job.status || 'pending',
      progress: job.progress || 0,
      message: job.message || 'queued',
      output_path: job.output_path || null,
      image_paths: job.image_paths || [],
      options: job.options || {},
      record_id: null,
      error_message: null,
      started_at: null,
      completed_at: null,
      created_at: now,
      updated_at: now
    }

    jobs.push(newJob)
    this.store.set('warp_matrix_jobs', jobs)
    return id
  }

  updateWarpMatrixJob(jobId, updates) {
    const jobs = this.getAllWarpMatrixJobs()
    const index = jobs.findIndex(j => j.job_id === jobId)

    if (index === -1) return

    const now = new Date().toISOString()
    jobs[index] = {
      ...jobs[index],
      ...updates,
      updated_at: now
    }

    this.store.set('warp_matrix_jobs', jobs)
  }

  deleteWarpMatrixJob(jobId) {
    const jobs = this.getAllWarpMatrixJobs()
    const filtered = jobs.filter(j => j.job_id !== jobId)
    this.store.set('warp_matrix_jobs', filtered)
  }

  // Alignment Jobs Repository
  getAllAlignmentJobs() {
    return this.store.get('alignment_jobs', [])
  }

  getAlignmentJob(id) {
    const jobs = this.getAllAlignmentJobs()
    return jobs.find(j => j.id === id) || null
  }

  createAlignmentJob(job) {
    const jobs = this.getAllAlignmentJobs()
    const now = new Date().toISOString()
    const id = this._getNextId('alignment_jobs')

    const newJob = {
      id,
      job_type: job.job_type, // 'single' | 'batch'
      warp_matrix_id: job.warp_matrix_id,
      input_path: job.input_path,
      output_directory: job.output_directory,
      status: 'pending',
      total_captures: job.total_captures || 1,
      processed_captures: 0,
      options: job.options || {},
      error_message: null,
      started_at: null,
      completed_at: null,
      created_at: now
    }

    jobs.push(newJob)
    this.store.set('alignment_jobs', jobs)
    return id
  }

  updateAlignmentJob(id, updates) {
    const jobs = this.getAllAlignmentJobs()
    const index = jobs.findIndex(j => j.id === id)

    if (index === -1) return

    jobs[index] = {
      ...jobs[index],
      ...updates
    }

    this.store.set('alignment_jobs', jobs)
  }

  getRecentAlignmentJobs(limit = 20) {
    const jobs = this.getAllAlignmentJobs()
    return jobs.slice(-limit).reverse()
  }

  deleteAlignmentJob(id) {
    const jobs = this.getAllAlignmentJobs()
    const filtered = jobs.filter(j => j.id !== id)
    this.store.set('alignment_jobs', filtered)
  }

  // Batch Jobs Repository
  getAllBatchJobs() {
    return this.store.get('batch_jobs', [])
  }

  getBatchJob(id) {
    const jobs = this.getAllBatchJobs()
    return jobs.find(j => j.id === id) || null
  }

  createBatchJob(job) {
    const jobs = this.getAllBatchJobs()
    const now = new Date().toISOString()
    const id = this._getNextId('batch_jobs')

    const newJob = {
      id,
      calibration_id: job.calibration_id,
      input_directory: job.input_directory,
      output_directory: job.output_directory,
      status: 'pending',
      total_captures: job.total_captures || 0,
      processed_captures: 0,
      options: job.options || {},
      error_message: null,
      started_at: null,
      completed_at: null,
      created_at: now
    }

    jobs.push(newJob)
    this.store.set('batch_jobs', jobs)
    return id
  }

  updateBatchJob(id, updates) {
    const jobs = this.getAllBatchJobs()
    const index = jobs.findIndex(j => j.id === id)

    if (index === -1) return

    jobs[index] = {
      ...jobs[index],
      ...updates
    }

    this.store.set('batch_jobs', jobs)
  }

  getRecentBatchJobs(limit = 20) {
    const jobs = this.getAllBatchJobs()
    return jobs.slice(-limit).reverse()
  }

  deleteBatchJob(id) {
    const jobs = this.getAllBatchJobs()
    const filtered = jobs.filter(j => j.id !== id)
    this.store.set('batch_jobs', filtered)
  }

  // Analysis Jobs Repository
  getAllAnalysisJobs() {
    return this.store.get('analysis_jobs', [])
  }

  getAnalysisJob(id) {
    const jobs = this.getAllAnalysisJobs()
    return jobs.find(j => j.id === id) || null
  }

  createAnalysisJob(job) {
    const jobs = this.getAllAnalysisJobs()
    const now = new Date().toISOString()
    const id = this._getNextId('analysis_jobs')

    const newJob = {
      id,
      job_id: job.job_id,
      project_id: job.project_id ?? null,
      dataset_id: job.dataset_id ?? null,
      field_id: job.field_id ?? null,
      field_match_mode: job.field_match_mode || 'auto',
      observation_date: job.observation_date || null,
      growth_stage: job.growth_stage || '',
      analysis_mode: job.analysis_mode || 'spectral',
      tif_path: job.tif_path || '',
      tif_paths: job.tif_paths || [],
      input_directory: job.input_directory || null,
      index_type: job.index_type,
      index_name: job.index_name || job.index_type.toUpperCase(),
      custom_formula: job.custom_formula || null,
      output_dir: job.output_dir,
      output_basename: job.output_basename,
      status: 'pending',
      progress: 0,
      message: '排队等待',
      result: null,
      error_message: null,
      started_at: null,
      completed_at: null,
      created_at: now
    }

    jobs.push(newJob)
    this.store.set('analysis_jobs', jobs)
    return id
  }

  getAnalysisJobByJobId(jobId) {
    const jobs = this.getAllAnalysisJobs()
    return jobs.find(j => j.job_id === jobId) || null
  }

  updateAnalysisJobByJobId(jobId, updates) {
    const jobs = this.getAllAnalysisJobs()
    const index = jobs.findIndex(j => j.job_id === jobId)

    if (index === -1) return null

    jobs[index] = { ...jobs[index], ...updates }
    this.store.set('analysis_jobs', jobs)
    return jobs[index]
  }

  getRecentAnalysisJobs(limit = 50, projectId = null) {
    let jobs = this.getAllAnalysisJobs()
    if (projectId !== null && projectId !== undefined) {
      jobs = jobs.filter(j => !j.project_id || j.project_id === projectId)
    }
    return jobs.slice(-limit).reverse()
  }

  deleteAnalysisJob(id) {
    const jobs = this.getAllAnalysisJobs()
    const filtered = jobs.filter(j => j.id !== id)
    this.store.set('analysis_jobs', filtered)
  }

  // ========== Field Records ==========
  getAllFields(projectId = null) {
    const all = this.store.get('field_records', [])
    if (projectId === null || projectId === undefined) return all
    return all.filter(f => !f.projectId || f.projectId === projectId)
  }

  getField(id) {
    return this.getAllFields().find(f => f.id === id) || null
  }

  createField(field) {
    const id = this._getNextId('field_records')
    const now = new Date().toISOString()
    const newField = {
      id,
      projectId: field.projectId ?? null,
      fieldNumber: field.fieldNumber || '',
      name: field.name || '',
      area: field.area || 0,
      coordinates: field.coordinates || [],
      center: field.center || null,
      cropType: field.cropType || '',
      cropVariety: field.cropVariety || '',
      plantingDate: field.plantingDate || '',
      growthStage: field.growthStage || '',
      soilType: field.soilType || '',
      notes: field.notes || '',
      createdAt: now,
      updatedAt: now
    }
    const fields = this.getAllFields()
    fields.push(newField)
    this.store.set('field_records', fields)
    return newField
  }

  updateField(id, updates) {
    const fields = this.getAllFields()
    const idx = fields.findIndex(f => f.id === id)
    if (idx === -1) return null
    fields[idx] = { ...fields[idx], ...updates, updatedAt: new Date().toISOString() }
    this.store.set('field_records', fields)
    return fields[idx]
  }

  deleteField(id) {
    const fields = this.getAllFields()
    this.store.set('field_records', fields.filter(f => f.id !== id))
    // Also clean up associated time-series records
    const ts = this.getAllTimeSeriesRecords()
    this.store.set('field_timeseries_records', ts.filter(r => r.fieldId !== id))
  }

  // ========== Projects Repository ==========
  getAllProjects() {
    return this.store.get('projects', [])
  }

  getProject(id) {
    return this.getAllProjects().find(p => p.id === Number(id)) || null
  }

  getActiveProjectId() {
    const raw = this.getSetting('active_project_id')
    if (raw === null || raw === undefined || raw === '') return null
    const parsed = Number(raw)
    return Number.isFinite(parsed) ? parsed : null
  }

  getActiveProject() {
    const activeId = this.getActiveProjectId()
    const projects = this.getAllProjects()
    if (activeId) {
      const found = projects.find(p => p.id === activeId)
      if (found) return found
    }
    return projects[0] || null
  }

  setActiveProjectId(id) {
    this.setSetting('active_project_id', id !== null && id !== undefined ? Number(id) : null)
  }

  createProject(project) {
    const projects = this.getAllProjects()
    const id = this._getNextId('projects')
    const now = new Date().toISOString()

    const newProject = {
      id,
      name: project.name || `项目 #${id}`,
      code: project.code || `PRJ_${id}`,
      cropType: project.cropType || '',
      season: project.season || `${new Date().getFullYear()}年度`,
      location: project.location || '',
      workspaceDir: project.workspaceDir || '',
      description: project.description || '',
      status: project.status || 'active',
      defaultCalibrationId: project.defaultCalibrationId ?? null,
      defaultWarpMatrixId: project.defaultWarpMatrixId ?? null,
      createdAt: now,
      updatedAt: now
    }

    projects.push(newProject)
    this.store.set('projects', projects)

    if (!this.getActiveProjectId()) {
      this.setActiveProjectId(id)
    }

    return newProject
  }

  updateProject(id, updates) {
    const projects = this.getAllProjects()
    const idx = projects.findIndex(p => p.id === Number(id))
    if (idx === -1) return null
    projects[idx] = {
      ...projects[idx],
      ...updates,
      id: projects[idx].id,
      updatedAt: new Date().toISOString()
    }
    this.store.set('projects', projects)
    return projects[idx]
  }

  deleteProject(id) {
    const targetId = Number(id)
    const projects = this.getAllProjects().filter(p => p.id !== targetId)
    this.store.set('projects', projects)
    if (this.getActiveProjectId() === targetId) {
      this.setActiveProjectId(projects[0]?.id ?? null)
    }
    // Unbind or remove project-scoped dataset entries (keep disk files intact!)
    const datasets = this.getAllDatasets().filter(d => d.projectId !== targetId)
    this.store.set('datasets', datasets)
  }

  // ========== Datasets Repository (Raw & Processed Data Management) ==========
  getAllDatasets(filters = {}) {
    let list = this.store.get('datasets', [])
    if (filters.projectId !== undefined && filters.projectId !== null) {
      list = list.filter(d => d.projectId === Number(filters.projectId))
    }
    if (filters.type) {
      if (Array.isArray(filters.type)) {
        list = list.filter(d => filters.type.includes(d.type))
      } else {
        list = list.filter(d => d.type === filters.type)
      }
    }
    if (filters.fieldId !== undefined && filters.fieldId !== null) {
      list = list.filter(d => d.fieldId === Number(filters.fieldId))
    }
    return list
  }

  getDataset(id) {
    return this.getAllDatasets().find(d => d.id === Number(id)) || null
  }

  createDataset(ds) {
    const datasets = this.store.get('datasets', [])
    const id = this._getNextId('datasets')
    const now = new Date().toISOString()

    const newDataset = {
      id,
      projectId: ds.projectId !== undefined && ds.projectId !== null ? Number(ds.projectId) : null,
      fieldId: ds.fieldId !== undefined && ds.fieldId !== null ? Number(ds.fieldId) : null,
      name: ds.name || `数据集 #${id}`,
      type: ds.type || 'raw', // 'raw' | 'calibrated' | 'aligned' | 'orthomosaic'
      storageMode: ds.storageMode || 'external', // 'managed' | 'external'
      directoryPath: ds.directoryPath || '',
      targetPath: ds.targetPath || ds.directoryPath || '',
      acquisitionDate: ds.acquisitionDate || now.slice(0, 10),
      growthStage: ds.growthStage || '',
      captureCount: ds.captureCount || 0,
      rawCaptureCount: ds.rawCaptureCount || 0,
      stackedTifCount: ds.stackedTifCount || 0,
      totalTifFiles: ds.totalTifFiles || 0,
      totalBytes: ds.totalBytes || 0,
      hasGeoReference: Boolean(ds.hasGeoReference),
      hasGpsExif: Boolean(ds.hasGpsExif),
      gpsBounds: ds.gpsBounds || null,
      sampleItems: Array.isArray(ds.sampleItems) ? ds.sampleItems.slice(0, 80) : [],
      sourceDatasetId: ds.sourceDatasetId ?? null,
      calibrationId: ds.calibrationId ?? null,
      warpMatrixId: ds.warpMatrixId ?? null,
      notes: ds.notes || '',
      createdAt: now,
      updatedAt: now
    }

    datasets.push(newDataset)
    this.store.set('datasets', datasets)
    return newDataset
  }

  updateDataset(id, updates) {
    const datasets = this.store.get('datasets', [])
    const idx = datasets.findIndex(d => d.id === Number(id))
    if (idx === -1) return null
    datasets[idx] = {
      ...datasets[idx],
      ...updates,
      id: datasets[idx].id,
      updatedAt: new Date().toISOString()
    }
    this.store.set('datasets', datasets)
    return datasets[idx]
  }

  deleteDataset(id) {
    const datasets = this.store.get('datasets', []).filter(d => d.id !== Number(id))
    this.store.set('datasets', datasets)
  }

  // ========== Field Time-Series Records Repository ==========
  getAllTimeSeriesRecords(filters = {}) {
    let list = this.store.get('field_timeseries_records', [])
    if (filters.projectId !== undefined && filters.projectId !== null) {
      list = list.filter(r => !r.projectId || r.projectId === Number(filters.projectId))
    }
    if (filters.fieldId !== undefined && filters.fieldId !== null) {
      if (Array.isArray(filters.fieldId)) {
        const ids = filters.fieldId.map(Number)
        list = list.filter(r => ids.includes(Number(r.fieldId)))
      } else {
        list = list.filter(r => Number(r.fieldId) === Number(filters.fieldId))
      }
    }
    if (filters.indexType) {
      list = list.filter(r => r.indexType === filters.indexType)
    }
    if (filters.metricType) {
      list = list.filter(r => r.metricType === filters.metricType)
    }
    return [...list].sort((a, b) => String(a.observationDate || '').localeCompare(String(b.observationDate || '')))
  }

  getTimeSeriesRecord(id) {
    return this.store.get('field_timeseries_records', []).find(r => r.id === Number(id)) || null
  }

  createTimeSeriesRecord(rec) {
    const records = this.store.get('field_timeseries_records', [])
    const now = new Date().toISOString()

    // Deduplicate if same analysisJobId + fieldId + indexType already persisted
    if (rec.analysisJobId) {
      const existingIdx = records.findIndex(
        r => r.analysisJobId === rec.analysisJobId &&
             Number(r.fieldId) === Number(rec.fieldId) &&
             r.indexType === rec.indexType
      )
      if (existingIdx !== -1) {
        records[existingIdx] = {
          ...records[existingIdx],
          ...rec,
          id: records[existingIdx].id,
          updatedAt: now
        }
        this.store.set('field_timeseries_records', records)
        return records[existingIdx]
      }
    }

    const id = this._getNextId('field_timeseries_records')
    const newRecord = {
      id,
      projectId: rec.projectId !== undefined && rec.projectId !== null ? Number(rec.projectId) : null,
      fieldId: Number(rec.fieldId),
      datasetId: rec.datasetId !== undefined && rec.datasetId !== null ? Number(rec.datasetId) : null,
      analysisJobId: rec.analysisJobId || null,
      observationDate: rec.observationDate || now.slice(0, 10),
      growthStage: rec.growthStage || '',
      metricType: rec.metricType || 'spectral',
      indexType: rec.indexType || 'ndvi',
      indexName: rec.indexName || (rec.indexType || 'NDVI').toUpperCase(),
      unit: rec.unit || '',
      matchMethod: rec.matchMethod || 'manual', // 'geotiff_mask' | 'exif_gps' | 'manual'
      sampleCount: rec.sampleCount || 1,
      stats: rec.stats || {},
      histogram: rec.histogram || null,
      previewPngPath: rec.previewPngPath || null,
      resultTifPath: rec.resultTifPath || null,
      notes: rec.notes || '',
      createdAt: now,
      updatedAt: now
    }

    records.push(newRecord)
    this.store.set('field_timeseries_records', records)
    return newRecord
  }

  updateTimeSeriesRecord(id, updates) {
    const records = this.store.get('field_timeseries_records', [])
    const idx = records.findIndex(r => r.id === Number(id))
    if (idx === -1) return null
    records[idx] = {
      ...records[idx],
      ...updates,
      id: records[idx].id,
      updatedAt: new Date().toISOString()
    }
    this.store.set('field_timeseries_records', records)
    return records[idx]
  }

  deleteTimeSeriesRecord(id) {
    const records = this.store.get('field_timeseries_records', []).filter(r => r.id !== Number(id))
    this.store.set('field_timeseries_records', records)
  }

  close() {
    console.log('[DatabaseService] Closing database (electron-store auto-saves)')
  }
}

export default new DatabaseService()
