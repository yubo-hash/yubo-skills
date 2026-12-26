<template>
  <div class="wrap">
    <el-card class="card">
      <h1>登录</h1>
      <p class="tip">本地演示账号：demo / demo1234</p>
      <el-form :model="form" label-position="top" @submit.prevent="submit">
        <el-form-item label="账号">
          <el-input v-model="form.username" placeholder="请输入账号" autocomplete="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            autocomplete="current-password"
            show-password
            @keyup.enter="submit"
          />
        </el-form-item>
        <el-button type="primary" :loading="loading" style="width: 100%" @click="submit">
          登录
        </el-button>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue';
import { isAxiosError } from 'axios';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { client } from '../api/client';
import { auth } from '../stores/auth';

const router = useRouter();
const route = useRoute();
const loading = ref(false);
const form = reactive({ username: '', password: '' });

async function submit() {
  if (loading.value) return;
  if (!form.username || !form.password) {
    ElMessage.warning('请把账号和密码都填上');
    return;
  }
  loading.value = true;
  try {
    const { data } = await client.post('/auth/login', {
      username: form.username,
      password: form.password,
    });
    auth.set(data.accessToken, data.user.username);
    ElMessage.success('登录成功');
    const redirect = (route.query.redirect as string) ?? '/tickets';
    router.push(redirect);
  } catch (error) {
    if (!isAxiosError(error)) ElMessage.error('登录没有完成，请刷新页面后再试。');
  } finally {
    loading.value = false;
  }
}
</script>

<style scoped>
.wrap {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}
.card {
  width: 100%;
  max-width: 380px;
}
h1 {
  margin: 0 0 4px;
  font-size: 22px;
}
.tip {
  margin: 0 0 16px;
  color: #909399;
  font-size: 13px;
}
</style>
