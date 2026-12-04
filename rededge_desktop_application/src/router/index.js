import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    redirect: '/workspace'
  },
  {
    path: '/workspace',
    name: 'Workspace',
    component: () => import('../views/WorkspaceView.vue')
  },
  {
    path: '/fields',
    name: 'Fields',
    component: () => import('../views/FieldsView.vue')
  },
  {
    path: '/acquisition',
    name: 'Acquisition',
    component: () => import('../views/AcquisitionView.vue')
  },
  {
    path: '/pipeline',
    name: 'Pipeline',
    component: () => import('../views/PipelineView.vue')
  },
  {
    path: '/analysis',
    name: 'Analysis',
    component: () => import('../views/AnalysisView.vue')
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/SettingsView.vue')
  },
  // Legacy route redirects to unified workflow hubs
  {
    path: '/connect',
    redirect: { path: '/acquisition', query: { tab: 'connect' } }
  },
  {
    path: '/status',
    redirect: { path: '/acquisition', query: { tab: 'telemetry' } }
  },
  {
    path: '/preview',
    redirect: { path: '/acquisition', query: { tab: 'live' } }
  },
  {
    path: '/capture',
    redirect: { path: '/acquisition', query: { tab: 'live' } }
  },
  {
    path: '/files',
    redirect: { path: '/acquisition', query: { tab: 'files' } }
  },
  {
    path: '/calibration',
    redirect: { path: '/pipeline', query: { tab: 'calibration' } }
  },
  {
    path: '/alignment',
    redirect: { path: '/pipeline', query: { tab: 'alignment' } }
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router
