<template>
  <div class="page">
    <header class="bar">
      <span class="title">报修单</span>
      <div class="right">
        <span class="who">{{ auth.username }}</span>
        <el-button size="small" @click="logout">退出</el-button>
      </div>
    </header>

    <el-card>
      <div class="actions">
        <el-button type="primary" @click="openCreate">新增报修单</el-button>
        <el-button @click="load" :loading="loading">刷新</el-button>
      </div>

      <el-table :data="tickets" v-loading="loading" empty-text="还没有数据，点「新增报修单」试试">
        <el-table-column prop="id" label="编号" width="80" />
        <el-table-column prop="title" label="标题" min-width="160" />
        <el-table-column prop="location" label="位置" min-width="140" />
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)">{{ statusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="{ row }">
            <el-button v-if="row.status === 'open'" size="small" @click="close(row)">标记完成</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" title="新增报修单" width="min(520px, 92vw)">
      <el-form :model="form" label-position="top">
        <el-form-item label="标题">
          <el-input v-model="form.title" placeholder="例如：3 号楼电梯故障" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="位置">
          <el-input v-model="form.location" placeholder="例如：3 号楼 1 层" maxlength="200" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" maxlength="2000" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { isAxiosError } from 'axios';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { createTicket, fetchTickets, updateTicketStatus, type Ticket } from '../api/tickets';
import { auth } from '../stores/auth';

const router = useRouter();
const tickets = ref<Ticket[]>([]);
const loading = ref(false);
const saving = ref(false);
const dialogVisible = ref(false);
const form = reactive({ title: '', location: '', description: '' });

const STATUS_TEXT: Record<string, string> = {
  open: '待处理',
  done: '已完成',
};

function statusText(status: string) {
  return STATUS_TEXT[status] ?? status;
}

function statusType(status: string): 'warning' | 'success' | 'info' {
  if (status === 'open') return 'warning';
  if (status === 'done') return 'success';
  return 'info';
}

async function load() {
  loading.value = true;
  try {
    tickets.value = await fetchTickets();
  } catch (error) {
    if (!isAxiosError(error)) ElMessage.error('报修单没加载出来，请点「刷新」。');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  form.title = '';
  form.location = '';
  form.description = '';
  dialogVisible.value = true;
}

async function save() {
  if (saving.value || !dialogVisible.value) return;
  if (form.title.trim().length < 2) {
    ElMessage.warning('标题至少 2 个字');
    return;
  }
  saving.value = true;
  try {
    await createTicket({ title: form.title.trim(), location: form.location.trim(), description: form.description.trim() });
    ElMessage.success('已保存');
    dialogVisible.value = false;
    await load();
  } catch (error) {
    if (!isAxiosError(error)) ElMessage.error('保存没有完成，请先刷新列表确认。');
  } finally {
    saving.value = false;
  }
}

async function close(row: Ticket) {
  try {
    await updateTicketStatus(row.id, 'done');
    ElMessage.success('已标记完成');
    await load();
  } catch (error) {
    if (!isAxiosError(error)) ElMessage.error('状态没有更新，请刷新后重试。');
  }
}

function logout() {
  auth.clear();
  router.push('/login');
}

onMounted(load);
</script>

<style scoped>
.page {
  max-width: 960px;
  margin: 0 auto;
  padding: 16px;
}
.bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 0 16px;
}
.title {
  font-size: 20px;
  font-weight: 600;
}
.right {
  display: flex;
  align-items: center;
  gap: 10px;
}
.who {
  color: #606266;
  font-size: 14px;
}
.actions {
  margin-bottom: 12px;
  display: flex;
  gap: 8px;
}
</style>
