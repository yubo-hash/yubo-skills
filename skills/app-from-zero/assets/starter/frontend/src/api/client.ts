import axios from 'axios';
import { ElMessage } from 'element-plus';
import { auth } from '../stores/auth';

export const client = axios.create({
  baseURL: '/api',
  timeout: 15000,
});

// 每个请求都带上登录令牌
client.interceptors.request.use((config) => {
  if (auth.token) {
    config.headers.Authorization = 'Bearer ' + auth.token;
  }
  return config;
});

// 登录过期时清掉本地状态并回登录页
client.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const message = error?.response?.data?.message;
    if (status === 401) {
      auth.clear();
      if (!location.hash.startsWith('#/login')) {
        location.hash = '#/login';
      }
      ElMessage.warning(message ?? '请先登录');
    } else if (status === 403) {
      ElMessage.error(message ?? '没有权限做这个操作');
    } else if (status >= 500) {
      ElMessage.error('服务器出错了，请把错误发给技术支持');
    } else if (message) {
      ElMessage.error(Array.isArray(message) ? message.join('，') : message);
    } else {
      ElMessage.error('暂时连不上服务，请确认启动窗口还开着，再试一次。');
    }
    return Promise.reject(error);
  },
);
