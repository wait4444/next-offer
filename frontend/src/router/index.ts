import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'Login',
      component: () => import('../views/LoginView.vue'),
      meta: { guest: true },
    },
    {
      path: '/',
      name: 'Home',
      component: () => import('../views/ChatView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/chat/:sessionId?',
      name: 'Chat',
      component: () => import('../views/ChatView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/dashboard',
      name: 'Dashboard',
      component: () => import('../views/DashboardView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/admin',
      name: 'Admin',
      component: () => import('../views/AdminView.vue'),
      meta: { requiresAuth: true, requiresAdmin: true },
    },
    {
      path: '/settings',
      name: 'Settings',
      component: () => import('../views/SettingsView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/resumes',
      redirect: '/',
    },
  ],
})

router.beforeEach(async (to, _from, next) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth) {
    if (!auth.token) {
      next('/login')
      return
    }
    // 验证 token 有效性（仅在 user 未加载时）
    if (!auth.user) {
      try {
        await auth.fetchMe()
      } catch {
        // fetchMe 失败会自动 logout
      }
      if (!auth.token) {
        next('/login')
        return
      }
    }
    if (to.meta.requiresAdmin && !auth.user?.is_admin) {
      next('/')
      return
    }
    next()
  } else if (to.meta.guest && auth.token) {
    next(auth.user?.is_admin ? '/admin' : '/')
  } else {
    next()
  }
})

export default router
