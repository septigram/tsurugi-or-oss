import { createRouter, createWebHistory } from 'vue-router'
import MainLayout from '@/layouts/MainLayout.vue'
import SessionListPage from '@/pages/SessionListPage.vue'
import SessionDetailPage from '@/pages/SessionDetailPage.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      component: MainLayout,
      children: [
        { path: '', name: 'sessions', component: SessionListPage },
        { path: 'sessions/:id', name: 'session-detail', component: SessionDetailPage, props: true },
      ],
    },
  ],
})

export default router
