<template>
  <div class="tech">
    <div class="hero">
      <div class="heroTop">
        <a-space size="middle" align="center">
          <div class="badge">
            <span class="dot" />
            <span class="badgeText">实时</span>
          </div>
          <a-typography-title :level="3" style="margin: 0; color: rgba(255, 255, 255, 0.92)">
            项目 {{ config?.projectName || projectId }}
          </a-typography-title>
          <a-tag v-if="providers.jenkins" :color="providerColor(providers.jenkins)">Jenkins：{{ providerLabel(providers.jenkins) }}</a-tag>
          <a-tag v-if="providers.sonar" :color="providerColor(providers.sonar)">Sonar：{{ providerLabel(providers.sonar) }}</a-tag>
          <a-tag v-if="providers.gitlab" :color="providerColor(providers.gitlab)">GitLab：{{ providerLabel(providers.gitlab) }}</a-tag>
        </a-space>

        <a-space>
          <a-button size="small" :loading="loading.all" @click="refresh">刷新</a-button>
          <a-popconfirm title="确认执行扫描？" @confirm="runPushScan">
            <a-button size="small" type="primary" :loading="loading.action">扫描</a-button>
          </a-popconfirm>
        </a-space>
      </div>

      <a-typography-text type="secondary" style="color: rgba(255, 255, 255, 0.65)">
        仓库：{{ config?.repoRoot || "-" }} · 配置：{{ config?.configPath || "-" }}
      </a-typography-text>

      <a-alert
        v-if="errors.all"
        type="error"
        show-icon
        :message="errors.all"
        style="margin-top: 12px"
      />
    </div>

    <a-row :gutter="[16, 16]">
      <a-col :xs="24" :md="12" :xl="6">
        <a-card class="glass" :bordered="false" :loading="loading.gitlab">
          <template #title>GitLab</template>
          <a-space direction="vertical" style="width: 100%" size="small">
            <a-statistic title="版本" :value="gitlabVersionText || '-'" />
            <a-typography-text style="color: rgba(255, 255, 255, 0.78)">
              {{ gitlabRevisionText || "-" }}
            </a-typography-text>
          </a-space>
        </a-card>
      </a-col>

      <a-col :xs="24" :md="12" :xl="6">
        <a-card class="glass" :bordered="false" :loading="loading.jenkins">
          <template #title>Jenkins</template>
          <a-space direction="vertical" style="width: 100%" size="small">
            <a-space align="center">
              <a-tag :color="jenkinsColor(jenkins)">{{ jenkinsLabel(jenkins) }}</a-tag>
              <a-typography-text style="color: rgba(255, 255, 255, 0.65)">最近构建</a-typography-text>
            </a-space>
            <a-statistic title="耗时(ms)" :value="jenkins?.duration ?? 0" />
            <a-typography-link v-if="jenkins?.buildUrl" :href="jenkins.buildUrl" target="_blank">
              打开构建
            </a-typography-link>
          </a-space>
        </a-card>
      </a-col>

      <a-col :xs="24" :md="12" :xl="6">
        <a-card class="glass" :bordered="false" :loading="loading.sonar">
          <template #title>Sonar</template>
          <a-space direction="vertical" style="width: 100%" size="small">
            <a-space align="center">
              <a-tag :color="sonarGateColor(sonar?.qualityGate)">{{ sonarGateText(sonar?.qualityGate) }}</a-tag>
              <a-typography-text style="color: rgba(255, 255, 255, 0.65)">质量门禁</a-typography-text>
            </a-space>
            <a-statistic title="缺陷" :value="metricValue('bugs')" />
            <a-statistic title="漏洞" :value="metricValue('vulnerabilities')" />
            <a-statistic title="测试覆盖率(%)" :value="metricValue('coverage')" />
          </a-space>
        </a-card>
      </a-col>

      <a-col :xs="24" :md="12" :xl="6">
        <a-card class="glass" :bordered="false" :loading="loading.history">
          <template #title>扫描</template>
          <a-space direction="vertical" style="width: 100%" size="small">
            <a-space align="center">
              <a-tag :color="runColor(lastRun?.jenkins?.result, lastRun?.jenkins?.building)">
                {{ resultLabel(lastRun?.jenkins?.result, lastRun?.jenkins?.building) }}
              </a-tag>
              <a-typography-text style="color: rgba(255, 255, 255, 0.65)">最近运行</a-typography-text>
            </a-space>
            <a-statistic title="时间" :value="lastRunTime || '-'" />
            <a-typography-text style="color: rgba(255, 255, 255, 0.65)">
              任务：{{ lastRun?.jenkins?.job || "-" }}
            </a-typography-text>
          </a-space>
        </a-card>
      </a-col>
    </a-row>

    <a-row :gutter="[16, 16]" style="margin-top: 16px">
      <a-col :xs="24" :xl="12">
        <a-card class="glass" :bordered="false" :loading="loading.history">
          <template #title>扫描趋势（近 7 次）</template>
          <div v-if="scanRecent.length" ref="scanTrendEl" style="width: 100%; height: 140px" />
          <a-typography-text v-else type="secondary">暂无扫描记录</a-typography-text>
        </a-card>
      </a-col>

      <a-col :xs="24" :xl="12">
        <a-card class="glass" :bordered="false" :loading="loading.sonar">
          <template #title>质量概览（当前）</template>
          <div ref="qualityEl" style="width: 100%; height: 140px" />
        </a-card>
      </a-col>
    </a-row>

    <a-row :gutter="[16, 16]" style="margin-top: 16px">
      <a-col :xs="24">
        <a-card class="glass" :bordered="false" :loading="loading.action">
          <template #title>最近操作输出</template>
          <pre class="pre">{{ lastActionText }}</pre>
          <a-alert v-if="errors.action" type="error" show-icon :message="errors.action" style="margin-top: 12px" />
        </a-card>
      </a-col>
    </a-row>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { apiGetJson, apiPostJson } from "../api";

const props = defineProps({
  projectId: { type: String, required: true },
  refreshSeq: { type: Number, default: 0 }
});

const loading = reactive({ all: false, action: false, gitlab: false, jenkins: false, sonar: false, history: false });
const errors = reactive({ all: "", action: "" });

const config = ref(null);
const gitlab = ref(null);
const jenkins = ref(null);
const sonar = ref(null);
const history = ref(null);
const lastAction = ref(null);
const scanTrendEl = ref(null);
const qualityEl = ref(null);
let scanTrendChart = null;
let qualityChart = null;
let scanTrendRo = null;
let qualityRo = null;

const providers = computed(() => config.value?.providers || {});

const gitlabVersionText = computed(() => String(gitlab.value?.gitlab?.data?.version || ""));
const gitlabRevisionText = computed(() => String(gitlab.value?.gitlab?.data?.revision || ""));

const lastRun = computed(() => (Array.isArray(history.value?.items) ? history.value.items[0] : null));
const scanRecent = computed(() => {
  const items = Array.isArray(history.value?.items) ? history.value.items : [];
  return items.slice(0, 7).slice().reverse();
});
const lastRunTime = computed(() => {
  const ts = Number(lastRun.value?.ts || 0);
  if (!ts) return "";
  try {
    return new Date(ts * 1000).toLocaleString();
  } catch {
    return String(ts);
  }
});

const lastActionText = computed(() => {
  if (!lastAction.value) return "";
  try {
    return JSON.stringify(lastAction.value, null, 2);
  } catch {
    return String(lastAction.value);
  }
});

function providerColor(v) {
  if (v === "real") return "green";
  if (v === "mock") return "cyan";
  if (v === "local") return "blue";
  if (v === "disabled") return "default";
  return "default";
}

function providerLabel(v) {
  if (v === "real") return "真实";
  if (v === "mock") return "模拟";
  if (v === "local") return "本地";
  if (v === "disabled") return "禁用";
  if (v === "auto") return "自动";
  return String(v || "-");
}

function sonarGateColor(v) {
  if (v === "OK") return "green";
  if (v === "ERROR") return "red";
  return "default";
}

function sonarGateText(v) {
  if (v === "OK") return "通过（OK）";
  if (v === "ERROR") return "未通过（ERROR）";
  if (!v) return "-";
  return String(v);
}

function jenkinsColor(v) {
  if (!v?.configured) return "default";
  if (v?.building) return "processing";
  if (v?.result === "SUCCESS") return "green";
  if (v?.result === "FAILURE") return "red";
  return "default";
}

function jenkinsLabel(v) {
  if (!v?.configured) return "未配置";
  if (v?.building) return "构建中";
  if (v?.result === "SUCCESS") return "成功";
  if (v?.result === "FAILURE") return "失败";
  if (v?.result === "UNSTABLE") return "不稳定";
  if (v?.result === "ABORTED") return "已中止";
  if (v?.result === "TIMEOUT") return "超时";
  return v?.result || "-";
}

function runColor(result, building) {
  if (building) return "blue";
  const v = String(result || "").toUpperCase();
  if (v === "SUCCESS") return "green";
  if (v === "FAILURE") return "red";
  if (v === "TIMEOUT") return "orange";
  return "default";
}

function resultLabel(result, building) {
  if (building) return "构建中（BUILDING）";
  const v = String(result || "").toUpperCase();
  if (!v) return "-";
  if (v === "SUCCESS") return "成功（SUCCESS）";
  if (v === "FAILURE") return "失败（FAILURE）";
  if (v === "UNSTABLE") return "不稳定（UNSTABLE）";
  if (v === "ABORTED") return "已中止（ABORTED）";
  if (v === "TIMEOUT") return "超时（TIMEOUT）";
  return v;
}

function metricValue(key) {
  const v = sonar.value?.metrics?.[key];
  if (v === undefined || v === null || v === "") return 0;
  const num = Number(v);
  return Number.isNaN(num) ? String(v) : num;
}

function ensureECharts() {
  return window.echarts || null;
}

function initChart(el, existing) {
  const echarts = ensureECharts();
  if (!echarts || !el) return null;
  const chart = existing || echarts.init(el, null, { renderer: "canvas" });
  return chart;
}

function scanTrendOption() {
  const rows = scanRecent.value || [];
  const x = rows.map((it) => {
    const ts = Number(it?.ts || 0);
    return ts ? new Date(ts * 1000).toLocaleString() : "-";
  });
  const data = rows.map((it) => {
    const j = it?.jenkins || {};
    const building = Boolean(j?.building);
    const r = String(j?.result || "").toUpperCase();
    let color = "rgba(255,255,255,0.25)";
    if (building) color = "#1677ff";
    else if (r === "SUCCESS") color = "#52c41a";
    else if (r) color = "#f5222d";
    return { value: 1, itemStyle: { color } };
  });
  return {
    backgroundColor: "transparent",
    grid: { left: 8, right: 8, top: 18, bottom: 28, containLabel: true },
    xAxis: { type: "category", data: x, axisLabel: { color: "rgba(255,255,255,0.65)", fontSize: 10 }, axisLine: { lineStyle: { color: "rgba(255,255,255,0.22)" } } },
    yAxis: { type: "value", min: 0, max: 1, axisLabel: { show: false }, axisTick: { show: false }, splitLine: { show: false }, axisLine: { show: false } },
    tooltip: {
      trigger: "axis",
      formatter: (params) => {
        const idx = params?.[0]?.dataIndex ?? 0;
        const it = rows[idx] || {};
        const ts = Number(it?.ts || 0);
        const t = ts ? new Date(ts * 1000).toLocaleString() : "-";
        const j = it?.jenkins || {};
        const r = resultLabel(j?.result, j?.building);
        return `${t}<br/>${r}`;
      }
    },
    series: [{ type: "bar", data, barWidth: "60%" }]
  };
}

function qualityOption() {
  const bugs = Number(metricValue("bugs") || 0) || 0;
  const vulns = Number(metricValue("vulnerabilities") || 0) || 0;
  const smells = Number(metricValue("code_smells") || 0) || 0;
  const coverage = Number(metricValue("coverage") || 0) || 0;
  return {
    backgroundColor: "transparent",
    grid: { left: 10, right: 120, top: 16, bottom: 26, containLabel: true },
    xAxis: {
      type: "category",
      data: ["缺陷", "漏洞", "异味"],
      axisLabel: { color: "rgba(255,255,255,0.65)" },
      axisLine: { lineStyle: { color: "rgba(255,255,255,0.22)" } }
    },
    yAxis: {
      type: "value",
      axisLabel: { color: "rgba(255,255,255,0.55)" },
      splitLine: { lineStyle: { color: "rgba(255,255,255,0.12)" } }
    },
    tooltip: { trigger: "item" },
    series: [
      { type: "bar", data: [bugs, vulns, smells], itemStyle: { color: "#faad14" } },
      {
        type: "gauge",
        center: ["86%", "50%"],
        radius: "50%",
        min: 0,
        max: 100,
        startAngle: 210,
        endAngle: -30,
        progress: { show: true, width: 10 },
        axisLine: { lineStyle: { width: 10, color: [[1, "rgba(24,144,255,0.35)"]] } },
        axisTick: { show: false },
        splitLine: { show: false },
        axisLabel: { show: false },
        pointer: { show: false },
        anchor: { show: false },
        title: { show: true, color: "rgba(255,255,255,0.65)", fontSize: 10, offsetCenter: [0, "60%"] },
        detail: { valueAnimation: true, formatter: "{value}%", color: "rgba(255,255,255,0.9)", fontSize: 14, offsetCenter: [0, "25%"] },
        data: [{ value: Number.isFinite(coverage) ? Number(coverage.toFixed(1)) : 0, name: "覆盖率" }]
      }
    ]
  };
}

function renderCharts() {
  nextTick(() => {
    if (scanTrendEl.value) {
      scanTrendChart = initChart(scanTrendEl.value, scanTrendChart);
      if (scanTrendChart) scanTrendChart.setOption(scanTrendOption(), true);
      if (!scanTrendRo && scanTrendEl.value) {
        scanTrendRo = new ResizeObserver(() => scanTrendChart && scanTrendChart.resize());
        scanTrendRo.observe(scanTrendEl.value);
      }
    }
    if (qualityEl.value) {
      qualityChart = initChart(qualityEl.value, qualityChart);
      if (qualityChart) qualityChart.setOption(qualityOption(), true);
      if (!qualityRo && qualityEl.value) {
        qualityRo = new ResizeObserver(() => qualityChart && qualityChart.resize());
        qualityRo.observe(qualityEl.value);
      }
    }
  });
}

async function loadConfig() {
  config.value = await apiGetJson("/api/config", { projectId: props.projectId });
}

async function loadGitlab() {
  gitlab.value = await apiGetJson(`/api/projects/${encodeURIComponent(props.projectId)}/gitlab/version`);
}

async function loadJenkins() {
  jenkins.value = await apiGetJson("/api/jenkins/lastBuild", { projectId: props.projectId });
}

async function loadSonar() {
  sonar.value = await apiGetJson("/api/sonar/summary", { projectId: props.projectId });
}

async function loadHistory() {
  history.value = await apiGetJson("/api/history/push-scan", { projectId: props.projectId, query: { limit: 5 } });
}

async function refresh() {
  loading.all = true;
  errors.all = "";
  try {
    await Promise.all([loadConfig(), loadGitlab(), loadJenkins(), loadSonar(), loadHistory()]);
  } catch (e) {
    errors.all = e?.message || String(e);
  } finally {
    loading.all = false;
  }
}

async function runPushScan() {
  loading.action = true;
  errors.action = "";
  try {
    lastAction.value = await apiPostJson("/api/actions/push-scan", {}, { projectId: props.projectId });
    await refresh();
  } catch (e) {
    errors.action = e?.message || String(e);
  } finally {
    loading.action = false;
  }
}

watch(
  () => props.projectId,
  () => refresh()
);

watch(
  () => props.refreshSeq,
  () => refresh()
);

onMounted(refresh);

watch([scanRecent, sonar], () => renderCharts(), { deep: true });

onBeforeUnmount(() => {
  if (scanTrendRo) scanTrendRo.disconnect();
  if (qualityRo) qualityRo.disconnect();
  scanTrendChart && scanTrendChart.dispose();
  qualityChart && qualityChart.dispose();
  scanTrendChart = null;
  qualityChart = null;
});
</script>

<style scoped>
.tech {
  min-height: calc(100vh - 112px);
  padding: 16px;
  border-radius: 12px;
  background:
    radial-gradient(1200px 600px at 10% 0%, rgba(0, 255, 224, 0.16), transparent 55%),
    radial-gradient(900px 520px at 90% 10%, rgba(24, 144, 255, 0.16), transparent 60%),
    radial-gradient(900px 520px at 40% 100%, rgba(124, 58, 237, 0.14), transparent 60%),
    linear-gradient(180deg, #070b14 0%, #0b1020 100%);
  position: relative;
  overflow: hidden;
}

.tech::before {
  content: "";
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
  background-size: 36px 36px;
  mask-image: radial-gradient(circle at 30% 20%, rgba(0, 0, 0, 0.9), transparent 60%);
  pointer-events: none;
}

.hero {
  position: relative;
  padding: 14px 14px 12px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(10, 14, 28, 0.55);
  backdrop-filter: blur(10px);
  margin-bottom: 16px;
}

.heroTop {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}

.badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid rgba(0, 255, 224, 0.35);
  background: rgba(0, 255, 224, 0.06);
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: rgba(0, 255, 224, 0.95);
  box-shadow: 0 0 0 0 rgba(0, 255, 224, 0.7);
  animation: pulse 1.6s infinite;
}

.badgeText {
  font-size: 12px;
  letter-spacing: 0.12em;
  color: rgba(255, 255, 255, 0.82);
}

@keyframes pulse {
  0% {
    box-shadow: 0 0 0 0 rgba(0, 255, 224, 0.55);
  }
  70% {
    box-shadow: 0 0 0 10px rgba(0, 255, 224, 0);
  }
  100% {
    box-shadow: 0 0 0 0 rgba(0, 255, 224, 0);
  }
}

.glass {
  background: rgba(10, 14, 28, 0.55);
  border: 1px solid rgba(255, 255, 255, 0.12);
  box-shadow: 0 18px 50px rgba(0, 0, 0, 0.35);
  backdrop-filter: blur(10px);
}

.glass :deep(.ant-card-head) {
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.glass :deep(.ant-card-head-title) {
  color: rgba(255, 255, 255, 0.88);
}

.glass :deep(.ant-statistic-title) {
  color: rgba(255, 255, 255, 0.58);
}

.glass :deep(.ant-statistic-content) {
  color: rgba(255, 255, 255, 0.92);
}

.table :deep(.ant-table) {
  background: transparent;
  color: rgba(255, 255, 255, 0.85);
}

.table :deep(.ant-table-thead > tr > th) {
  background: rgba(255, 255, 255, 0.04);
  color: rgba(255, 255, 255, 0.75);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.table :deep(.ant-table-tbody > tr > td) {
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  background: transparent;
}

.pre {
  margin: 0;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid rgba(0, 255, 224, 0.16);
  background: rgba(0, 0, 0, 0.25);
  overflow: auto;
  max-height: 380px;
  color: rgba(255, 255, 255, 0.9);
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}
</style>
