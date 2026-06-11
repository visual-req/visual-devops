<template>
  <a-row :gutter="[16, 16]">
    <a-col :xs="24" :xl="10">
      <a-card title="GitLab 基础信息" :loading="loading.version">
        <a-descriptions :column="1" size="small" bordered>
          <a-descriptions-item label="版本">{{ versionText }}</a-descriptions-item>
          <a-descriptions-item label="修订">{{ revisionText }}</a-descriptions-item>
          <a-descriptions-item label="模式">{{ providerText }}</a-descriptions-item>
        </a-descriptions>
        <a-alert v-if="errors.version" type="error" show-icon :message="errors.version" style="margin-top: 12px" />
      </a-card>
    </a-col>

    <a-col :xs="24" :xl="14">
      <a-card title="GitLab 项目" :loading="loading.projects">
        <a-space wrap style="margin-bottom: 12px">
          <a-input v-model:value="search" style="width: 260px" placeholder="按关键字搜索 GitLab 项目" allowClear />
          <a-button type="primary" @click="loadProjects" :loading="loading.projects">搜索</a-button>
          <a-button @click="loadProjects" :loading="loading.projects">刷新</a-button>
          <a-select
            v-model:value="gitlabProjectId"
            style="min-width: 340px"
            :options="projectOptions"
            placeholder="选择一个 GitLab 项目"
            showSearch
            :filterOption="filterProjectOption"
          />
        </a-space>

        <a-descriptions :column="1" size="small" bordered>
          <a-descriptions-item label="选中项目 ID">{{ gitlabProjectId || "-" }}</a-descriptions-item>
          <a-descriptions-item label="选中项目路径">{{ selectedProjectPath || "-" }}</a-descriptions-item>
        </a-descriptions>

        <a-alert v-if="errors.projects" type="error" show-icon :message="errors.projects" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>

  <a-row :gutter="[16, 16]" style="margin-top: 16px">
    <a-col :xs="24" :xl="12">
      <a-card title="分支策略分析" :loading="loading.branches">
        <a-space style="margin-bottom: 12px" wrap>
          <a-button type="primary" @click="loadBranches" :disabled="!gitlabProjectId" :loading="loading.branches">加载分支</a-button>
          <a-tag>分支数：{{ branches.length }}</a-tag>
        </a-space>

        <div v-if="branchPolicyRows.length" ref="branchChartEl" style="width: 100%; height: 200px" />
        <a-table :columns="branchPolicyColumns" :data-source="branchPolicyRows" rowKey="key" size="small" :pagination="false" />
        <a-alert v-if="errors.branches" type="error" show-icon :message="errors.branches" style="margin-top: 12px" />
      </a-card>
    </a-col>

    <a-col :xs="24" :xl="12">
      <a-card title="流水线触发频率（近 14 天）" :loading="loading.pipelines">
        <a-space style="margin-bottom: 12px" wrap>
          <a-button type="primary" @click="loadPipelines" :disabled="!gitlabProjectId" :loading="loading.pipelines">加载流水线</a-button>
          <a-tag>流水线数：{{ pipelines.length }}</a-tag>
        </a-space>

        <div v-if="pipelineDailyRows.length" ref="pipelineChartEl" style="width: 100%; height: 200px" />
        <a-table :columns="pipelineDailyColumns" :data-source="pipelineDailyRows" rowKey="date" size="small" :pagination="false" />
        <a-alert v-if="errors.pipelines" type="error" show-icon :message="errors.pipelines" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>

  <a-row :gutter="[16, 16]" style="margin-top: 16px">
    <a-col :xs="24">
      <a-card title="AI 解读" :loading="loading.ai">
        <a-space wrap style="margin-bottom: 12px">
          <a-button type="primary" @click="loadAi" :disabled="!gitlabProjectId" :loading="loading.ai">AI 解读</a-button>
          <a-typography-text type="secondary">基于分支 / MR / 流水线数据</a-typography-text>
        </a-space>
        <MarkdownContent :content="aiText" />
        <a-alert v-if="errors.ai" type="error" show-icon :message="errors.ai" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>
</template>

<script setup>
import { computed, h, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { apiGetJson } from "../api";
import MarkdownContent from "../components/MarkdownContent.vue";

const props = defineProps({
  projectId: { type: String, required: true },
  refreshSeq: { type: Number, default: 0 }
});

const loading = reactive({ version: false, projects: false, branches: false, pipelines: false, ai: false });
const errors = reactive({ version: "", projects: "", branches: "", pipelines: "", ai: "" });

const version = ref(null);
const search = ref("");
const projects = ref([]);
const branches = ref([]);
const pipelines = ref([]);
const gitlabProjectId = ref("");
const aiText = ref("");
const branchChartEl = ref(null);
const pipelineChartEl = ref(null);
let branchChart = null;
let pipelineChart = null;
let branchRo = null;
let pipelineRo = null;

const storageKey = computed(() => `devops.gitlab.projectId.${props.projectId}`);

const versionText = computed(() => String(version.value?.gitlab?.data?.version || version.value?.gitlab?.data?.gitlab_version || "-"));
const revisionText = computed(() => String(version.value?.gitlab?.data?.revision || version.value?.gitlab?.data?.revision_short || "-"));
const providerText = computed(() => {
  const ok = version.value?.gitlab?.configured;
  if (ok === false) return "未配置";
  return "已配置";
});

const projectOptions = computed(() =>
  (projects.value || []).map((p) => {
    const id = String(p.id ?? "");
    const path = String(p.path_with_namespace || p.name_with_namespace || p.path || p.name || id);
    return { value: id, label: path };
  })
);

function filterProjectOption(input, option) {
  const v = String(input || "").toLowerCase();
  const label = String(option?.label || "").toLowerCase();
  const value = String(option?.value || "").toLowerCase();
  return label.includes(v) || value.includes(v);
}

const selectedProjectPath = computed(() => {
  const id = String(gitlabProjectId.value || "");
  const p = (projects.value || []).find((x) => String(x?.id ?? "") === id);
  return String(p?.path_with_namespace || p?.name_with_namespace || p?.path || p?.name || "");
});

async function loadVersion() {
  loading.version = true;
  errors.version = "";
  try {
    version.value = await apiGetJson(`/api/projects/${encodeURIComponent(props.projectId)}/gitlab/version`);
  } catch (e) {
    errors.version = e?.message || String(e);
    version.value = null;
  } finally {
    loading.version = false;
  }
}

async function loadProjects() {
  loading.projects = true;
  errors.projects = "";
  try {
    const query = {};
    if (String(search.value || "").trim()) query.search = String(search.value || "").trim();
    const data = await apiGetJson(`/api/projects/${encodeURIComponent(props.projectId)}/gitlab/projects`, { query });
    projects.value = Array.isArray(data?.items) ? data.items : [];
  } catch (e) {
    errors.projects = e?.message || String(e);
    projects.value = [];
  } finally {
    loading.projects = false;
  }
}

async function loadBranches() {
  if (!gitlabProjectId.value) return;
  loading.branches = true;
  errors.branches = "";
  try {
    const data = await apiGetJson(`/api/projects/${encodeURIComponent(props.projectId)}/gitlab/branches`, {
      query: { gitlabProjectId: gitlabProjectId.value, per_page: 100, page: 1 }
    });
    branches.value = Array.isArray(data?.items) ? data.items : [];
  } catch (e) {
    errors.branches = e?.message || String(e);
    branches.value = [];
  } finally {
    loading.branches = false;
  }
}

async function loadPipelines() {
  if (!gitlabProjectId.value) return;
  loading.pipelines = true;
  errors.pipelines = "";
  try {
    const data = await apiGetJson(`/api/projects/${encodeURIComponent(props.projectId)}/gitlab/pipelines`, {
      query: { gitlabProjectId: gitlabProjectId.value, per_page: 100, page: 1 }
    });
    pipelines.value = Array.isArray(data?.items) ? data.items : [];
  } catch (e) {
    errors.pipelines = e?.message || String(e);
    pipelines.value = [];
  } finally {
    loading.pipelines = false;
  }
}

async function loadAi() {
  if (!gitlabProjectId.value) return;
  loading.ai = true;
  errors.ai = "";
  try {
    const data = await apiGetJson(`/api/projects/${encodeURIComponent(props.projectId)}/gitlab/ai/summary`, {
      query: { gitlabProjectId: gitlabProjectId.value }
    });
    if (data?.enabled) aiText.value = String(data?.text || "");
    else aiText.value = String(data?.reason || "AI 未启用");
  } catch (e) {
    errors.ai = e?.message || String(e);
    aiText.value = "";
  } finally {
    loading.ai = false;
  }
}

function branchCategory(name) {
  const n = String(name || "");
  const lower = n.toLowerCase();
  if (lower === "main" || lower === "master") return "main";
  if (lower === "develop" || lower === "dev") return "develop";
  if (lower.startsWith("release/")) return "release";
  if (lower.startsWith("feature/") || lower.startsWith("feat/")) return "feature";
  if (lower.startsWith("bugfix/") || lower.startsWith("fix/")) return "bugfix";
  if (lower.startsWith("hotfix/")) return "hotfix";
  return "other";
}

const branchPolicyRows = computed(() => {
  const items = branches.value || [];
  const total = items.length || 0;
  const by = { main: 0, develop: 0, release: 0, feature: 0, bugfix: 0, hotfix: 0, other: 0 };
  for (const b of items) {
    by[branchCategory(b?.name)] += 1;
  }
  const labels = {
    main: "主干(main/master)",
    develop: "开发(develop/dev)",
    release: "发布(release/*)",
    feature: "特性(feature/*)",
    bugfix: "修复(bugfix/*)",
    hotfix: "紧急修复(hotfix/*)",
    other: "其他"
  };
  return Object.keys(by).map((k) => {
    const count = by[k] || 0;
    const percent = total ? Math.round((count / total) * 100) : 0;
    return { key: k, label: labels[k], count, percent };
  });
});

const branchPolicyColumns = [
  { title: "类型", dataIndex: "label", key: "label", width: 220 },
  { title: "数量", dataIndex: "count", key: "count", width: 90 },
  { title: "占比(%)", dataIndex: "percent", key: "percent" }
];

function parseIsoDate(value) {
  const s = String(value || "").trim();
  if (!s) return "";
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return "";
  return d.toISOString().slice(0, 10);
}

const pipelineDailyRows = computed(() => {
  const days = 14;
  const today = new Date();
  const buckets = {};
  for (let i = 0; i < days; i += 1) {
    const d = new Date(today);
    d.setDate(today.getDate() - (days - 1 - i));
    const key = d.toISOString().slice(0, 10);
    buckets[key] = { date: key, count: 0 };
  }
  for (const p of pipelines.value || []) {
    const key = parseIsoDate(p?.created_at);
    if (key && buckets[key]) buckets[key].count += 1;
  }
  return Object.keys(buckets)
    .sort()
    .map((k) => buckets[k]);
});

const pipelineDailyMax = computed(() => Math.max(1, ...pipelineDailyRows.value.map((x) => Number(x.count || 0))));
function ensureECharts() {
  return window.echarts || null;
}

function initChart(el, existing) {
  const echarts = ensureECharts();
  if (!echarts || !el) return null;
  return existing || echarts.init(el, null, { renderer: "canvas" });
}

function renderCharts() {
  nextTick(() => {
    if (branchChartEl.value) {
      branchChart = initChart(branchChartEl.value, branchChart);
      if (branchChart) {
        const rows = branchPolicyRows.value || [];
        branchChart.setOption(
          {
            backgroundColor: "transparent",
            grid: { left: 140, right: 16, top: 12, bottom: 12 },
            tooltip: { trigger: "axis" },
            xAxis: { type: "value", axisLabel: { color: "rgba(0,0,0,0.55)" }, splitLine: { lineStyle: { color: "rgba(0,0,0,0.08)" } } },
            yAxis: { type: "category", data: rows.map((r) => r.label), axisLabel: { color: "rgba(0,0,0,0.65)" } },
            series: [{ type: "bar", data: rows.map((r) => r.count), itemStyle: { color: "#1677ff" } }]
          },
          true
        );
      }
      if (!branchRo) {
        branchRo = new ResizeObserver(() => branchChart && branchChart.resize());
        branchRo.observe(branchChartEl.value);
      }
    }

    if (pipelineChartEl.value) {
      pipelineChart = initChart(pipelineChartEl.value, pipelineChart);
      if (pipelineChart) {
        const rows = pipelineDailyRows.value || [];
        pipelineChart.setOption(
          {
            backgroundColor: "transparent",
            grid: { left: 40, right: 16, top: 18, bottom: 28 },
            tooltip: { trigger: "axis" },
            xAxis: { type: "category", data: rows.map((r) => r.date), axisLabel: { color: "rgba(0,0,0,0.55)", fontSize: 10 } },
            yAxis: { type: "value", axisLabel: { color: "rgba(0,0,0,0.55)" }, splitLine: { lineStyle: { color: "rgba(0,0,0,0.08)" } } },
            series: [{ type: "bar", data: rows.map((r) => r.count), itemStyle: { color: "#52c41a" } }]
          },
          true
        );
      }
      if (!pipelineRo) {
        pipelineRo = new ResizeObserver(() => pipelineChart && pipelineChart.resize());
        pipelineRo.observe(pipelineChartEl.value);
      }
    }
  });
}

const pipelineDailyColumns = [
  { title: "日期", dataIndex: "date", key: "date", width: 120 },
  {
    title: "次数",
    dataIndex: "count",
    key: "count",
    width: 80
  },
  {
    title: "柱状",
    key: "bar",
    customRender: ({ record }) => {
      const v = Number(record?.count || 0);
      const pct = Math.round((v / pipelineDailyMax.value) * 100);
      return h("div", { style: { paddingRight: "12px" } }, [
        h(
          "div",
          {
            style: {
              width: `${pct}%`,
              height: "10px",
              background: "rgba(22, 119, 255, 0.85)",
              borderRadius: "6px"
            }
          },
          ""
        )
      ]);
    }
  }
];

function loadSelectionFromStorage() {
  try {
    const v = localStorage.getItem(storageKey.value) || "";
    gitlabProjectId.value = String(v || "");
  } catch {
    gitlabProjectId.value = "";
  }
}

function saveSelectionToStorage() {
  try {
    localStorage.setItem(storageKey.value, String(gitlabProjectId.value || ""));
  } catch {}
}

watch(
  () => gitlabProjectId.value,
  () => {
    saveSelectionToStorage();
    branches.value = [];
    pipelines.value = [];
    aiText.value = "";
    if (gitlabProjectId.value) {
      loadBranches();
      loadPipelines();
    }
  }
);

watch([branchPolicyRows, pipelineDailyRows], () => renderCharts(), { deep: true });

onBeforeUnmount(() => {
  if (branchRo) branchRo.disconnect();
  if (pipelineRo) pipelineRo.disconnect();
  branchChart && branchChart.dispose();
  pipelineChart && pipelineChart.dispose();
  branchChart = null;
  pipelineChart = null;
});

watch(
  () => props.projectId,
  () => {
    search.value = "";
    projects.value = [];
    branches.value = [];
    pipelines.value = [];
    loadSelectionFromStorage();
    loadVersion();
    loadProjects();
    if (gitlabProjectId.value) {
      loadBranches();
      loadPipelines();
    }
  }
);

watch(
  () => props.refreshSeq,
  () => {
    loadVersion();
    if (gitlabProjectId.value) {
      loadBranches();
      loadPipelines();
    }
  }
);

onMounted(() => {
  loadSelectionFromStorage();
  loadVersion();
  loadProjects();
  if (gitlabProjectId.value) {
    loadBranches();
    loadPipelines();
  }
});
</script>
