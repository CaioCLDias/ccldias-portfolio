import { createRouter, createWebHistory, type RouteLocationNormalized, type RouteRecordRaw } from 'vue-router'

import { findResource } from '@/admin/resources'
import { useAuthStore } from '@/stores/auth'
import HomePage from '@/views/HomePage.vue'

declare module 'vue-router' {
  interface RouteMeta {
    /** Admin screens: own layout, and a valid session is required unless `public`. */
    admin?: boolean
    public?: boolean
  }
}

const AdminLayout = () => import('@/admin/AdminLayout.vue')

function resourceProps(route: RouteLocationNormalized) {
  const id = route.params.id
  return {
    resource: findResource(String(route.params.resource)),
    id: typeof id === 'string' ? Number(id) : undefined,
  }
}

const routes: RouteRecordRaw[] = [
  { path: '/', name: 'home', component: HomePage },
  { path: '/about', name: 'about', component: () => import('@/views/AboutPage.vue') },
  { path: '/projects', name: 'projects', component: () => import('@/views/ProjectsPage.vue') },
  {
    path: '/projects/:slug',
    name: 'project',
    component: () => import('@/views/ProjectDetailPage.vue'),
    props: true,
  },
  { path: '/resume', name: 'resume', component: () => import('@/views/ResumePage.vue') },
  {
    path: '/admin/login',
    name: 'admin-login',
    component: () => import('@/admin/views/LoginPage.vue'),
    meta: { admin: true, public: true },
  },
  {
    path: '/admin',
    component: AdminLayout,
    meta: { admin: true },
    children: [
      { path: '', name: 'admin', redirect: { name: 'admin-list', params: { resource: 'profile' } } },
      {
        path: 'questions',
        name: 'admin-questions',
        component: () => import('@/admin/views/ChatQuestionsPage.vue'),
      },
      {
        path: 'deny-terms',
        name: 'admin-deny-terms',
        component: () => import('@/admin/views/DenyTermsPage.vue'),
      },
      {
        path: ':resource',
        name: 'admin-list',
        component: () => import('@/admin/views/ResourceListPage.vue'),
        props: resourceProps,
      },
      {
        path: ':resource/new',
        name: 'admin-new',
        component: () => import('@/admin/views/ResourceEditPage.vue'),
        props: resourceProps,
      },
      {
        path: ':resource/:id(\\d+)',
        name: 'admin-edit',
        component: () => import('@/admin/views/ResourceEditPage.vue'),
        props: resourceProps,
      },
    ],
  },
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundPage.vue') },
]

export function createAppRouter() {
  const router = createRouter({
    history: createWebHistory(),
    routes,
    scrollBehavior: (_to, _from, saved) => saved ?? { top: 0 },
  })

  router.beforeEach(async (to) => {
    if (to.params.resource && !findResource(String(to.params.resource))) {
      return { name: 'not-found', params: { pathMatch: to.path.slice(1).split('/') } }
    }
    if (!to.meta.admin || to.meta.public) return true
    const signedIn = await useAuthStore().ensureSession().catch(() => false)
    return signedIn || { name: 'admin-login', query: { redirect: to.fullPath } }
  })

  return router
}
