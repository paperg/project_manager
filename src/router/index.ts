import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue') },
    { path: '/', redirect: '/dashboard' },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: () => import('@/views/DashboardView.vue'),
      meta: { requiresAuth: true }
    },
    {
      path: '/my-tasks',
      name: 'myTasks',
      component: () => import('@/views/MyTasksView.vue'),
      meta: { requiresAuth: true }
    },
    {
      path: '/task-summary',
      name: 'taskSummary',
      component: () => import('@/views/TaskSummaryView.vue'),
      meta: { requiresAuth: true, managerOnly: true }
    },
    {
      path: '/gantt',
      name: 'gantt',
      component: () => import('@/views/GanttView.vue'),
      meta: { requiresAuth: true, managerOnly: true }
    },
    {
      path: '/calendar',
      name: 'calendar',
      component: () => import('@/views/CalendarView.vue'),
      meta: { requiresAuth: true }
    },
    {
      path: '/scores',
      name: 'scores',
      component: () => import('@/views/ScoreSummaryView.vue'),
      meta: { requiresAuth: true, managerOnly: true }
    },
    {
      path: '/users',
      name: 'users',
      component: () => import('@/views/UserManagementView.vue'),
      meta: { requiresAuth: true, adminOnly: true }
    },
    {
      path: '/audit-logs',
      name: 'auditLogs',
      component: () => import('@/views/AuditLogView.vue'),
      meta: { requiresAuth: true, adminOnly: true }
    },
    {
      path: '/completed',
      name: 'completed',
      component: () => import('@/views/CompletedTasksView.vue'),
      meta: { requiresAuth: true, managerOnly: true }
    },
    {
      path: '/team-workload',
      name: 'teamWorkload',
      component: () => import('@/views/TeamWorkloadView.vue'),
      meta: { requiresAuth: true, projectManagerOnly: true }
    },
    {
      path: '/projects',
      name: 'projects',
      component: () => import('@/views/ProjectsView.vue'),
      meta: { requiresAuth: true }
    }
  ]
})

router.beforeEach((to) => {
  const authStore = useAuthStore()
  if (to.meta.requiresAuth && !authStore.isLoggedIn) {
    return '/login'
  }
  if (to.meta.adminOnly && !authStore.isAdmin) {
    return '/dashboard'
  }
  if (to.meta.managerOnly && !authStore.isManagerView) {
    return '/dashboard'
  }
  if (
    to.meta.projectManagerOnly &&
    (!authStore.isProjectManager || authStore.isAdmin)
  ) {
    return authStore.isAdmin ? '/task-summary' : '/my-tasks'
  }
  if (authStore.isAdmin && (to.path === '/gantt' || to.path === '/calendar')) {
    return '/task-summary'
  }
  if (authStore.isAdmin && (to.path === '/dashboard' || to.path === '/my-tasks')) {
    return '/task-summary'
  }
  if (to.path === '/login' && authStore.isLoggedIn) {
    return '/dashboard'
  }
  return true
})

export default router
