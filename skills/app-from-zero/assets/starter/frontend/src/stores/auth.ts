import { reactive } from 'vue';

const STORAGE_KEY = 'starter.token';

export const auth = reactive({
  token: localStorage.getItem(STORAGE_KEY) ?? '',
  username: localStorage.getItem('starter.username') ?? '',

  set(token: string, username: string) {
    this.token = token;
    this.username = username;
    localStorage.setItem(STORAGE_KEY, token);
    localStorage.setItem('starter.username', username);
  },

  clear() {
    this.token = '';
    this.username = '';
    localStorage.removeItem(STORAGE_KEY);
    localStorage.removeItem('starter.username');
  },
});
