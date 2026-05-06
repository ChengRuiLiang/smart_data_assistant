import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/chat' },
    {
      path: '/chat',
      name: 'Chat',
      component: () => import('@/views/ChatView.vue'),
      meta: { title: '智能对话' },
    },
    {
      path: '/registry',
      name: 'Registry',
      component: () => import('@/views/RegistryView.vue'),
      meta: { title: 'API注册管理' },
    },
    {
      path: '/rag',
      name: 'RagSearch',
      component: () => import('@/views/RagSearchView.vue'),
      meta: { title: 'RAG检索测试' },
    },
  ],
})

export default router
