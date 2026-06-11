<template>
  <a-row :gutter="[16, 16]">
    <a-col :xs="24" :lg="12">
      <a-card title="操作" :loading="loading.action">
        <a-space>
          <a-popconfirm title="确认执行扫描？" @confirm="run">
            <a-button type="primary" :loading="loading.action">扫描</a-button>
          </a-popconfirm>
          <a-button @click="runHistory">刷新历史</a-button>
        </a-space>
        <a-divider style="margin: 12px 0" />
        <a-descriptions :column="1" size="small" bordered>
          <a-descriptions-item label="执行时间">{{ runTime }}</a-descriptions-item>
          <a-descriptions-item label="Jenkins 任务">{{ result?.jenkins?.job || "-" }}</a-descriptions-item>
          <a-descriptions-item label="Jenkins 状态">
            <a-tag :color="jenkinsResultColor(jenkinsResultCode)">{{ jenkinsResultLabel }}</a-tag>
          </a-descriptions-item>
          <a-descriptions-item label="构建地址">
            <template v-if="result?.jenkins?.buildUrl">
              <a :href="result.jenkins.buildUrl" target="_blank" rel="noreferrer">{{ result.jenkins.buildUrl }}</a>
            </template>
            <template v-else>-</template>
          </a-descriptions-item>
          <a-descriptions-item label="Sonar 质量门禁">
            <template v-if="result?.sonar?.configured">
              <a-tag :color="sonarGateColor(result?.sonar?.qualityGate)">{{ sonarGateLabel }}</a-tag>
            </template>
            <template v-else>
              <a-typography-text type="secondary">{{ result?.sonar?.reason || "-" }}</a-typography-text>
            </template>
          </a-descriptions-item>
          <a-descriptions-item label="Sonar 指标">
            <template v-if="sonarMetricTags.length">
              <a-space wrap>
                <a-tag v-for="t in sonarMetricTags" :key="t">{{ t }}</a-tag>
              </a-space>
            </template>
            <template v-else>-</template>
          </a-descriptions-item>
        </a-descriptions>
        <a-collapse v-if="result" style="margin-top: 12px">
          <a-collapse-panel key="raw" header="原始数据">
            <pre class="pre">{{ resultText }}</pre>
          </a-collapse-panel>
        </a-collapse>
        <a-alert v-if="errors.action" type="error" show-icon :message="errors.action" style="margin-top: 12px" />
      </a-card>
    </a-col>

    <a-col :xs="24" :lg="12">
      <a-card title="SonarQube" :loading="loading.sonar">
        <a-descriptions :column="1" size="small" bordered>
          <a-descriptions-item label="状态">
            <template v-if="sonar?.configured">
              <a-tag :color="sonarGateColor(sonar.qualityGate)">{{ sonarGateText(sonar.qualityGate) }}</a-tag>
            </template>
            <template v-else>
              <a-typography-text type="secondary">{{ sonar?.reason || "-" }}</a-typography-text>
            </template>
          </a-descriptions-item>
          <a-descriptions-item label="项目">{{ sonar?.projectKey || "-" }}</a-descriptions-item>
          <a-descriptions-item label="指标">
            <template v-if="sonar?.metrics && Object.keys(sonar.metrics).length">
              <a-space wrap>
                <a-tag v-for="(v, k) in sonar.metrics" :key="k">{{ k }}={{ v }}</a-tag>
              </a-space>
            </template>
            <template v-else>-</template>
          </a-descriptions-item>
        </a-descriptions>
        <a-divider style="margin: 12px 0" />
        <a-space wrap>
          <a-button type="primary" @click="loadSonarAi" :loading="loading.sonarAi">AI 解读</a-button>
        </a-space>
        <div style="margin-top: 8px">
          <MarkdownContent :content="sonarAiText" />
        </div>
        <a-alert v-if="errors.sonarAi" type="error" show-icon :message="errors.sonarAi" style="margin-top: 12px" />
        <a-alert v-if="errors.sonar" type="error" show-icon :message="errors.sonar" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>

  <a-row :gutter="[16, 16]" style="margin-top: 16px">
    <a-col :xs="24" :lg="12">
      <a-card title="测试覆盖率趋势（近 30 次）" :loading="loading.trends">
        <div ref="coverageEl" style="width: 100%; height: 220px" />
        <a-space wrap size="small" style="margin-top: 8px">
          <a-tag color="blue">当前：{{ coverageAgg.lastText }}</a-tag>
          <a-tag :color="coverageAgg.delta >= 0 ? 'green' : 'red'">变化：{{ coverageAgg.deltaText }}</a-tag>
        </a-space>
        <a-alert v-if="errors.trends" type="error" show-icon :message="errors.trends" style="margin-top: 12px" />
      </a-card>
    </a-col>
    <a-col :xs="24" :lg="12">
      <a-card title="扫描问题趋势（缺陷+漏洞+异味）" :loading="loading.trends">
        <div ref="issuesEl" style="width: 100%; height: 220px" />
        <a-space wrap size="small" style="margin-top: 8px">
          <a-tag color="blue">当前：{{ issuesAgg.last }}</a-tag>
          <a-tag :color="issuesAgg.delta <= 0 ? 'green' : 'red'">变化：{{ issuesAgg.deltaText }}</a-tag>
        </a-space>
        <a-alert v-if="errors.trends" type="error" show-icon :message="errors.trends" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>

  <a-row :gutter="[16, 16]" style="margin-top: 16px">
    <a-col :xs="24">
      <HistoryView :project-id="props.projectId" :refresh-seq="props.refreshSeq" />
    </a-col>
  </a-row>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { apiGetJson, apiPostJson } from "../api";
import HistoryView from "./HistoryView.vue";
import MarkdownContent from "../components/MarkdownContent.vue";

const props = defineProps({
  projectId: { type: String, required: true },
  refreshSeq: { type: Number, default: 0 }
});

const loading = reactive({ action: false, sonar: false, sonarAi: false, trends: false });
const errors = reactive({ action: "", sonar: "", sonarAi: "", trends: "" });

const result = ref(null);
const sonar = ref(null);
const sonarAiText = ref("");
const trendItems = ref([]);
const coverageEl = ref(null);
const issuesEl = ref(null);
let coverageChart = null;
let issuesChart = null;
let coverageRo = null;
let issuesRo = null;

const resultText = computed(() => {
  if (!result.value) return "";
  try {
    return JSON.stringify(result.value, null, 2);
  } catch {
    return String(result.value);
  }
});

const runTime = computed(() => {
  const ts = Number(result.value?.ts || 0);
  if (!ts) return "-";
  try {
    return new Date(ts * 1000).toLocaleString();
  } catch {
    return String(ts);
  }
});

function resultCodeToZh(code) {
  if (code === "SUCCESS") return "成功";
  if (code === "FAILURE") return "失败";
  if (code === "UNSTABLE") return "不稳定";
  if (code === "ABORTED") return "已中止";
  if (code === "BUILDING") return "构建中";
  if (code === "TIMEOUT") return "超时";
  return "";
}

const jenkinsResultCode = computed(() => {
  if (result.value?.jenkins?.building) return "BUILDING";
  return String(result.value?.jenkins?.result || "").toUpperCase();
});

const jenkinsResultLabel = computed(() => {
  const code = jenkinsResultCode.value;
  if (!code) return "-";
  const zh = resultCodeToZh(code);
  return zh ? `${zh}（${code}）` : code;
});

function jenkinsResultColor(code) {
  if (code === "SUCCESS") return "green";
  if (code === "FAILURE") return "red";
  if (code === "UNSTABLE") return "orange";
  if (code === "ABORTED") return "default";
  if (code === "BUILDING") return "blue";
  if (code === "TIMEOUT") return "orange";
  return "default";
}

function sonarGateText(code) {
  if (code === "OK") return "通过（OK）";
  if (code === "ERROR") return "未通过（ERROR）";
  if (!code) return "-";
  return String(code);
}

const sonarGateLabel = computed(() => sonarGateText(result.value?.sonar?.qualityGate));

const sonarMetricTags = computed(() => {
  const m = result.value?.sonar?.metrics;
  if (!m || typeof m !== "object") return [];
  const keys = Object.keys(m);
  if (!keys.length) return [];
  return keys.slice(0, 12).map((k) => `${k}=${m[k]}`);
});

function sonarGateColor(v) {
  if (v === "OK") return "green";
  if (v === "ERROR") return "red";
  return "default";
}

async function loadSonar() {
  loading.sonar = true;
  errors.sonar = "";
  try {
    sonar.value = await apiGetJson("/api/sonar/summary", { projectId: props.projectId });
  } catch (e) {
    errors.sonar = e?.message || String(e);
    sonar.value = null;
  } finally {
    loading.sonar = false;
  }
}

async function loadSonarAi() {
  loading.sonarAi = true;
  errors.sonarAi = "";
  try {
    const data = await apiGetJson("/api/ai/sonar/summary", { projectId: props.projectId });
    if (data?.enabled) sonarAiText.value = String(data?.text || "");
    else sonarAiText.value = String(data?.reason || "AI 未启用");
  } catch (e) {
    errors.sonarAi = e?.message || String(e);
    sonarAiText.value = "";
  } finally {
    loading.sonarAi = false;
  }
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

function num(v) {
  const x = Number(String(v ?? "").trim());
  return Number.isFinite(x) ? x : 0;
}

const trendSeries = computed(() => {
  const items = Array.isArray(trendItems.value) ? trendItems.value : [];
  const rows = items
    .map((it) => {
      const ts = Number(it?.ts || 0);
      const m = it?.sonar?.metrics || {};
      const cov = num(m?.coverage);
      const issues = num(m?.bugs) + num(m?.vulnerabilities) + num(m?.code_smells);
      return { ts, cov, issues };
    })
    .filter((x) => x.ts)
    .sort((a, b) => a.ts - b.ts)
    .slice(-30);
  return rows;
});

const coverageAgg = computed(() => {
  const rows = trendSeries.value;
  if (!rows.length) return { last: 0, lastText: "-", delta: 0, deltaText: "-" };
  const first = rows[0].cov;
  const last = rows[rows.length - 1].cov;
  const delta = Number((last - first).toFixed(1));
  return { last, lastText: last ? last.toFixed(1) + "%" : "0%", delta, deltaText: (delta >= 0 ? "+" : "") + delta + "%" };
});

const issuesAgg = computed(() => {
  const rows = trendSeries.value;
  if (!rows.length) return { last: 0, delta: 0, deltaText: "-" };
  const first = rows[0].issues;
  const last = rows[rows.length - 1].issues;
  const delta = last - first;
  return { last, delta, deltaText: (delta >= 0 ? "+" : "") + delta };
});

function renderCharts() {
  nextTick(() => {
    const rows = trendSeries.value;
    const x = rows.map((r) => new Date(r.ts * 1000).toLocaleString());
    const cov = rows.map((r) => Number(r.cov.toFixed(1)));
    const iss = rows.map((r) => r.issues);

    if (coverageEl.value) {
      coverageChart = initChart(coverageEl.value, coverageChart);
      if (coverageChart) {
        coverageChart.setOption(
          {
            backgroundColor: "transparent",
            grid: { left: 40, right: 16, top: 18, bottom: 44 },
            tooltip: { trigger: "axis" },
            xAxis: { type: "category", data: x, axisLabel: { color: "rgba(0,0,0,0.55)", fontSize: 10, rotate: 20 } },
            yAxis: { type: "value", min: 0, max: 100, axisLabel: { formatter: "{value}%", color: "rgba(0,0,0,0.55)" }, splitLine: { lineStyle: { color: "rgba(0,0,0,0.08)" } } },
            series: [{ type: "line", smooth: true, data: cov, symbolSize: 6, itemStyle: { color: "#1677ff" }, lineStyle: { width: 2 } }]
          },
          true
        );
      }
      if (!coverageRo && coverageEl.value) {
        coverageRo = new ResizeObserver(() => coverageChart && coverageChart.resize());
        coverageRo.observe(coverageEl.value);
      }
    }

    if (issuesEl.value) {
      issuesChart = initChart(issuesEl.value, issuesChart);
      if (issuesChart) {
        issuesChart.setOption(
          {
            backgroundColor: "transparent",
            grid: { left: 40, right: 16, top: 18, bottom: 44 },
            tooltip: { trigger: "axis" },
            xAxis: { type: "category", data: x, axisLabel: { color: "rgba(0,0,0,0.55)", fontSize: 10, rotate: 20 } },
            yAxis: { type: "value", axisLabel: { color: "rgba(0,0,0,0.55)" }, splitLine: { lineStyle: { color: "rgba(0,0,0,0.08)" } } },
            series: [{ type: "line", smooth: true, data: iss, symbolSize: 6, itemStyle: { color: "#f5222d" }, lineStyle: { width: 2 } }]
          },
          true
        );
      }
      if (!issuesRo && issuesEl.value) {
        issuesRo = new ResizeObserver(() => issuesChart && issuesChart.resize());
        issuesRo.observe(issuesEl.value);
      }
    }
  });
}

async function loadTrends() {
  loading.trends = true;
  errors.trends = "";
  try {
    const data = await apiGetJson("/api/history/push-scan", { projectId: props.projectId, query: { limit: 120 } });
    trendItems.value = Array.isArray(data?.items) ? data.items : [];
    renderCharts();
  } catch (e) {
    errors.trends = e?.message || String(e);
    trendItems.value = [];
  } finally {
    loading.trends = false;
  }
}

async function run() {
  loading.action = true;
  errors.action = "";
  try {
    result.value = await apiPostJson("/api/actions/push-scan", {}, { projectId: props.projectId });
    await loadSonar();
    await loadSonarAi();
    await loadTrends();
  } catch (e) {
    errors.action = e?.message || String(e);
  } finally {
    loading.action = false;
  }
}

async function runHistory() {
  await loadTrends();
}

watch(
  () => props.projectId,
  () => {
    loadSonar();
    loadTrends();
  }
);

watch(
  () => props.refreshSeq,
  () => {
    loadSonar();
    loadTrends();
  }
);

onMounted(() => {
  loadSonar();
  loadTrends();
});

watch(trendSeries, () => renderCharts(), { deep: true });

onBeforeUnmount(() => {
  if (coverageRo) coverageRo.disconnect();
  if (issuesRo) issuesRo.disconnect();
  coverageChart && coverageChart.dispose();
  issuesChart && issuesChart.dispose();
  coverageChart = null;
  issuesChart = null;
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
