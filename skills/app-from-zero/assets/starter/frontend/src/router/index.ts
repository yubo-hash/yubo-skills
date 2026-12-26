import { createRouter, createWebHashHistory } from 'vue-router';
import { auth } from '../stores/auth';
import LoginView from '../views/LoginView.vue';
import TicketsView from '../views/TicketsView.vue';

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: '/tickets' },
    { path: '/login', component: LoginView },
    { path: '/tickets', component: TicketsView, meta: { requiresAuth: true } },
  ],
});

// 没登录就踢回登录页。真正的安全还得靠后端校验，前端这一层只是体验。
router.beforeEach((to) => {
  if (to.meta.requiresAuth && !auth.token) {
    return { path: '/login', query: { redirect: to.fullPath } };
  }
  return true;
});

export default router;
