<template>
  <a-card title="项目" :loading="loading.list">
    <a-space style="margin-bottom: 12px" wrap>
      <a-button type="primary" @click="openCreate">新增项目</a-button>
      <a-button @click="load">刷新</a-button>
      <a-tag>总数：{{ items.length }}</a-tag>
      <a-typography-text type="secondary">{{ projectsPath }}</a-typography-text>
    </a-space>

    <a-table :columns="columns" :data-source="items" rowKey="id" size="middle" :pagination="{ pageSize: 20 }">
      <template #bodyCell="{ column, record }">
        <template v-if="column.key === 'repoPath'">
          <a-typography-text code>{{ record.repo_path || record.repoPath || "-" }}</a-typography-text>
        </template>
        <template v-else-if="column.key === 'actions'">
          <a-space>
            <a-button size="small" type="primary" @click="openProject(record.id)">打开</a-button>
            <a-button size="small" @click="openEdit(record)">编辑</a-button>
            <a-popconfirm title="确认删除该项目？" @confirm="remove(record.id)">
              <a-button size="small" danger>删除</a-button>
            </a-popconfirm>
          </a-space>
        </template>
      </template>
    </a-table>

    <a-alert v-if="error" type="error" show-icon :message="error" style="margin-top: 12px" />
  </a-card>

  <a-drawer v-model:open="drawer.open" :title="drawer.mode === 'create' ? '新增项目' : '编辑项目'" width="760" destroyOnClose>
    <a-form layout="vertical">
      <a-form-item label="ID（不要 UUID）">
        <a-input v-model:value="form.id" :disabled="drawer.mode !== 'create'" placeholder="例如：project-a" />
      </a-form-item>
      <a-form-item label="Name">
        <a-input v-model:value="form.name" placeholder="例如：Project A" />
      </a-form-item>
      <a-form-item label="Repo Path">
        <a-input v-model:value="form.repo_path" placeholder="例如：. / ../repo / /abs/path" />
      </a-form-item>

      <a-divider style="margin: 12px 0" />

      <a-form-item label="Jenkins Jobs（多个）">
        <a-select v-model:value="form.jenkins_jobs" mode="tags" style="width: 100%" placeholder="例如：folder/job-a" />
      </a-form-item>

      <a-form-item label="Sonar Project IDs（多个）">
        <a-select v-model:value="form.sonar_project_ids" mode="tags" style="width: 100%" placeholder="例如：proj-a" />
      </a-form-item>

      <a-form-item label="Nexus 二进制包命名规则（每行一条 pattern）">
        <a-textarea v-model:value="form.nexus_patterns_text" :autoSize="{ minRows: 4, maxRows: 10 }" placeholder="例如：com.example:*&#10;@scope/*" />
      </a-form-item>
      <a-form-item label="Nexus 规则备注">
        <a-textarea v-model:value="form.nexus_notes" :autoSize="{ minRows: 2, maxRows: 6 }" placeholder="可选" />
      </a-form-item>

      <a-space>
        <a-button type="primary" @click="save" :loading="loading.save">保存</a-button>
        <a-button @click="drawer.open = false">取消</a-button>
      </a-space>
    </a-form>
  </a-drawer>
</template>

<script setup>
import { onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { apiGetJson, apiPostJson } from "../api";

const props = defineProps({
  refreshSeq: { type: Number, default: 0 }
});

const router = useRouter();
const loading = reactive({ list: false, save: false });
const error = ref("");
const projectsPath = ref("");
const items = ref([]);

const drawer = reactive({ open: false, mode: "create" });
const form = reactive({
  id: "",
  name: "",
  repo_path: ".",
  jenkins_jobs: [],
  sonar_project_ids: [],
  nexus_patterns_text: "",
  nexus_notes: ""
});

const columns = [
  { title: "ID", dataIndex: "id", key: "id", width: 160 },
  { title: "名称", dataIndex: "name", key: "name", width: 240 },
  { title: "仓库", dataIndex: "repo_path", key: "repoPath" },
  { title: "操作", key: "actions", width: 240 }
];

function openProject(id) {
  router.push({ name: "project", params: { projectId: id } });
}

function resetForm() {
  form.id = "";
  form.name = "";
  form.repo_path = ".";
  form.jenkins_jobs = [];
  form.sonar_project_ids = [];
  form.nexus_patterns_text = "";
  form.nexus_notes = "";
}

function openCreate() {
  drawer.mode = "create";
  drawer.open = true;
  resetForm();
}

function openEdit(rec) {
  drawer.mode = "edit";
  drawer.open = true;
  form.id = String(rec?.id || "");
  form.name = String(rec?.name || "");
  form.repo_path = String(rec?.repo_path || rec?.repoPath || ".");
  form.jenkins_jobs = Array.isArray(rec?.jenkins_jobs) ? rec.jenkins_jobs : [];
  form.sonar_project_ids = Array.isArray(rec?.sonar_project_ids) ? rec.sonar_project_ids : [];
  const rules = rec?.nexus_naming_rules && typeof rec.nexus_naming_rules === "object" ? rec.nexus_naming_rules : {};
  const patterns = Array.isArray(rules?.patterns) ? rules.patterns : [];
  form.nexus_patterns_text = patterns.join("\n");
  form.nexus_notes = String(rules?.notes || "");
}

async function load() {
  loading.list = true;
  error.value = "";
  try {
    const data = await apiGetJson("/api/projects/raw");
    projectsPath.value = String(data?.projectsPath || "");
    items.value = Array.isArray(data?.projects) ? data.projects : [];
  } catch (e) {
    error.value = e?.message || String(e);
    items.value = [];
  } finally {
    loading.list = false;
  }
}

async function save() {
  loading.save = true;
  error.value = "";
  try {
    const patterns = String(form.nexus_patterns_text || "")
      .split("\n")
      .map((s) => String(s).trim())
      .filter((s) => s);
    const nexus_naming_rules = {};
    if (patterns.length) nexus_naming_rules.patterns = patterns;
    if (String(form.nexus_notes || "").trim()) nexus_naming_rules.notes = String(form.nexus_notes || "").trim();

    const payload = {
      id: String(form.id || "").trim(),
      name: String(form.name || "").trim(),
      repo_path: String(form.repo_path || ".").trim(),
      jenkins_jobs: Array.isArray(form.jenkins_jobs) ? form.jenkins_jobs : [],
      sonar_project_ids: Array.isArray(form.sonar_project_ids) ? form.sonar_project_ids : [],
      nexus_naming_rules: nexus_naming_rules
    };
    await apiPostJson("/api/projects", payload);
    drawer.open = false;
    await load();
    window.dispatchEvent(new Event("devops-projects-changed"));
  } catch (e) {
    error.value = e?.message || String(e);
  } finally {
    loading.save = false;
  }
}

async function remove(id) {
  loading.save = true;
  error.value = "";
  try {
    const url = new URL("/api/projects/" + encodeURIComponent(String(id)), window.location.origin);
    const resp = await fetch(url.toString(), { method: "DELETE" });
    if (!resp.ok) {
      const text = await resp.text();
      throw new Error(text || `HTTP ${resp.status}`);
    }
    await load();
    window.dispatchEvent(new Event("devops-projects-changed"));
  } catch (e) {
    error.value = e?.message || String(e);
  } finally {
    loading.save = false;
  }
}

watch(
  () => drawer.open,
  (open) => {
    if (!open) resetForm();
  }
);

watch(
  () => props.refreshSeq,
  () => load()
);

function onProjectsChanged() {
  load();
}

onMounted(() => {
  load();
  window.addEventListener("devops-projects-changed", onProjectsChanged);
});

onBeforeUnmount(() => {
  window.removeEventListener("devops-projects-changed", onProjectsChanged);
});
</script>
