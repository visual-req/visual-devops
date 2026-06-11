<template>
  <a-row :gutter="[16, 16]">
    <a-col :xs="24" :xl="14">
      <a-card title="仓库列表" :loading="loading.repos">
        <a-space style="margin-bottom: 12px">
          <a-button type="primary" @click="loadRepos" :loading="loading.repos">刷新</a-button>
          <a-select
            style="width: 240px"
            v-model:value="selectedRepo"
            :options="repoOptions"
            placeholder="选择仓库"
          />
          <a-button @click="loadComponents" :disabled="!selectedRepo" :loading="loading.components">加载组件</a-button>
        </a-space>
        <a-row :gutter="[12, 12]" style="margin-bottom: 12px">
          <a-col :xs="24" :md="8">
            <a-statistic title="关联制品数量" :value="artifactAgg.total" />
          </a-col>
          <a-col :xs="24" :md="8">
            <a-statistic title="最新发布时间" :value="artifactAgg.latestText" />
          </a-col>
          <a-col :xs="24" :md="8">
            <a-statistic title="发布频率" :value="artifactAgg.avgPerDayText" />
          </a-col>
        </a-row>
        <div ref="artifactEl" style="width: 100%; height: 220px" />
        <a-table :columns="repoColumns" :data-source="repos" rowKey="name" size="small" :pagination="false" />
        <a-alert v-if="reposError" type="error" show-icon :message="reposError" style="margin-top: 12px" />
      </a-card>
    </a-col>
    <a-col :xs="24" :xl="10">
      <a-card title="AI 摘要" :loading="loading.ai">
        <a-space style="margin-bottom: 12px">
          <a-button type="primary" @click="loadAi" :loading="loading.ai">AI 解读</a-button>
        </a-space>
        <MarkdownContent :content="aiText" />
        <a-alert v-if="aiError" type="error" show-icon :message="aiError" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>

  <a-row :gutter="[16, 16]" style="margin-top: 16px">
    <a-col :xs="24">
      <a-card title="组件列表" :loading="loading.components">
        <a-table :columns="componentColumns" :data-source="components" rowKey="id" size="small" :pagination="{ pageSize: 20 }" />
        <a-alert v-if="componentsError" type="error" show-icon :message="componentsError" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { apiGetJson, apiPostJson } from "../api";
import MarkdownContent from "../components/MarkdownContent.vue";

const props = defineProps({
  projectId: { type: String, required: true },
  refreshSeq: { type: Number, default: 0 }
});

const loading = reactive({ repos: false, ai: false, components: false });
const repos = ref([]);
const reposError = ref("");
const ai = ref(null);
const aiError = ref("");
const selectedRepo = ref("");
const components = ref([]);
const componentsError = ref("");
const artifactEl = ref(null);
let artifactChart = null;
let artifactRo = null;

const repoColumns = [
  { title: "名称", dataIndex: "name", key: "name", width: 200 },
  { title: "格式", dataIndex: "format", key: "format", width: 120 },
  { title: "类型", dataIndex: "type", key: "type", width: 120 },
  { title: "地址", dataIndex: "url", key: "url" }
];

const repoOptions = computed(() => (repos.value || []).map((r) => ({ value: r.name, label: r.name })));

const componentColumns = [
  { title: "仓库", dataIndex: "repository", key: "repository", width: 160 },
  { title: "组", dataIndex: "group", key: "group", width: 200 },
  { title: "名称", dataIndex: "name", key: "name", width: 180 },
  { title: "版本", dataIndex: "version", key: "version", width: 120 }
];

const aiText = computed(() => {
  if (!ai.value) return "";
  if (ai.value?.enabled) return String(ai.value?.text || "");
  return String(ai.value?.reason || ai.value?.error || "AI 未启用");
});

function ensureECharts() {
  return window.echarts || null;
}

function initChart(el, existing) {
  const echarts = ensureECharts();
  if (!echarts || !el) return null;
  return existing || echarts.init(el, null, { renderer: "canvas" });
}

function parseIsoTs(value) {
  const s = String(value || "").trim();
  if (!s) return 0;
  const t = Date.parse(s);
  if (Number.isNaN(t)) return 0;
  return Math.floor(t / 1000);
}

function formatTs(tsSeconds) {
  const ts = Number(tsSeconds || 0);
  if (!ts) return "-";
  const d = new Date(ts * 1000);
  if (Number.isNaN(d.getTime())) return "-";
  return d.toLocaleString();
}

const artifactDaily = computed(() => {
  const days = 14;
  const today = new Date();
  const buckets = {};
  for (let i = 0; i < days; i += 1) {
    const d = new Date(today);
    d.setDate(today.getDate() - (days - 1 - i));
    const key = d.toISOString().slice(0, 10);
    buckets[key] = { date: key, count: 0 };
  }
  let latestTs = 0;
  for (const it of components.value || []) {
    const ts = parseIsoTs(it?.created) || parseIsoTs(it?.assets?.[0]?.lastModified);
    if (!ts) continue;
    const key = new Date(ts * 1000).toISOString().slice(0, 10);
    if (buckets[key]) buckets[key].count += 1;
    if (ts > latestTs) latestTs = ts;
  }
  return { latestTs, rows: Object.keys(buckets).sort().map((k) => buckets[k]) };
});

const artifactAgg = computed(() => {
  const total = Array.isArray(components.value) ? components.value.length : 0;
  const rows = artifactDaily.value.rows || [];
  const sum = rows.reduce((acc, x) => acc + Number(x.count || 0), 0);
  const avg = rows.length ? sum / rows.length : 0;
  return {
    total,
    latestText: formatTs(artifactDaily.value.latestTs),
    avgPerDayText: avg ? avg.toFixed(1) + "/天" : "-"
  };
});

function renderArtifactChart() {
  nextTick(() => {
    if (!artifactEl.value) return;
    artifactChart = initChart(artifactEl.value, artifactChart);
    if (!artifactChart) return;
    const rows = artifactDaily.value.rows || [];
    const x = rows.map((r) => r.date);
    const y = rows.map((r) => Number(r.count || 0));
    artifactChart.setOption(
      {
        backgroundColor: "transparent",
        grid: { left: 40, right: 16, top: 18, bottom: 28 },
        tooltip: { trigger: "axis" },
        xAxis: { type: "category", data: x, axisLabel: { color: "rgba(0,0,0,0.55)", fontSize: 10 } },
        yAxis: { type: "value", axisLabel: { color: "rgba(0,0,0,0.55)" }, splitLine: { lineStyle: { color: "rgba(0,0,0,0.08)" } } },
        series: [{ type: "bar", data: y, itemStyle: { color: "#1677ff" } }]
      },
      true
    );
    if (!artifactRo) {
      artifactRo = new ResizeObserver(() => artifactChart && artifactChart.resize());
      artifactRo.observe(artifactEl.value);
    }
  });
}

async function loadRepos() {
  loading.repos = true;
  reposError.value = "";
  try {
    const data = await apiGetJson(`/api/projects/${encodeURIComponent(props.projectId)}/nexus/repositories`);
    repos.value = Array.isArray(data?.items) ? data.items : [];
    if (!selectedRepo.value && repos.value.length) selectedRepo.value = String(repos.value[0]?.name || "");
  } catch (e) {
    reposError.value = e?.message || String(e);
    repos.value = [];
  } finally {
    loading.repos = false;
  }
}

async function loadAi() {
  loading.ai = true;
  aiError.value = "";
  try {
    const data = await apiPostJson(`/api/projects/${encodeURIComponent(props.projectId)}/nexus/ai/summary`, {});
    ai.value = data?.ai || null;
  } catch (e) {
    aiError.value = e?.message || String(e);
    ai.value = null;
  } finally {
    loading.ai = false;
  }
}

async function loadComponents() {
  if (!selectedRepo.value) return;
  loading.components = true;
  componentsError.value = "";
  try {
    const data = await apiGetJson(`/api/projects/${encodeURIComponent(props.projectId)}/nexus/components`, {
      query: { repository: selectedRepo.value, pageSize: 200 }
    });
    const items = data?.data?.items;
    components.value = Array.isArray(items) ? items : [];
    renderArtifactChart();
  } catch (e) {
    componentsError.value = e?.message || String(e);
    components.value = [];
  } finally {
    loading.components = false;
  }
}

watch(artifactDaily, () => renderArtifactChart(), { deep: true });

watch(
  () => selectedRepo.value,
  () => {
    components.value = [];
    renderArtifactChart();
  }
);

watch(
  () => props.projectId,
  () => {
    loadRepos();
    ai.value = null;
  }
);

watch(
  () => props.refreshSeq,
  () => {
    loadRepos();
  }
);

onMounted(() => {
  loadRepos();
});

onBeforeUnmount(() => {
  if (artifactRo) artifactRo.disconnect();
  artifactChart && artifactChart.dispose();
  artifactChart = null;
});
</script>

<style scoped>
.pre {
  margin: 0;
  padding: 12px;
  border-radius: 8px;
  border: 1px solid rgba(5, 5, 5, 0.1);
  background: rgba(0, 0, 0, 0.02);
  overflow: auto;
  max-height: 420px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}
</style>
