<template>
  <a-row :gutter="[16, 16]">
    <a-col :xs="24" :xl="10">
      <a-card title="Jenkins 最近构建" :loading="loading">
        <a-descriptions :column="1" size="small" bordered>
          <a-descriptions-item label="状态">
            <template v-if="data?.configured">
              <a-tag :color="tagColor">{{ statusLabel }}</a-tag>
            </template>
            <template v-else>
              <a-typography-text type="secondary">{{ data?.reason || "-" }}</a-typography-text>
            </template>
          </a-descriptions-item>
          <a-descriptions-item label="构建地址">
            <template v-if="data?.buildUrl">
              <a :href="data.buildUrl" target="_blank" rel="noreferrer">{{ data.buildUrl }}</a>
            </template>
            <template v-else>-</template>
          </a-descriptions-item>
          <a-descriptions-item label="结果">{{ resultLabel }}</a-descriptions-item>
          <a-descriptions-item label="构建中">{{ buildingText }}</a-descriptions-item>
          <a-descriptions-item label="时间">{{ ts }}</a-descriptions-item>
          <a-descriptions-item label="耗时(ms)">{{ data?.duration ?? "-" }}</a-descriptions-item>
        </a-descriptions>
        <a-alert v-if="error" type="error" show-icon :message="error" style="margin-top: 12px" />
      </a-card>
    </a-col>

    <a-col :xs="24" :xl="14">
      <a-card title="集成频率与成功率（近 14 天）" :loading="loadingHistory">
        <div ref="dailyEl" style="width: 100%; height: 160px" />
        <a-space wrap size="small" style="margin-top: 8px">
          <a-tag>总次数：{{ dailyAgg.total }}</a-tag>
          <a-tag color="green">成功：{{ dailyAgg.success }}</a-tag>
          <a-tag color="red">失败：{{ dailyAgg.failure }}</a-tag>
          <a-tag color="blue">成功率：{{ dailyAgg.rate }}</a-tag>
        </a-space>
        <a-alert v-if="historyError" type="error" show-icon :message="historyError" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>

  <a-row :gutter="[16, 16]" style="margin-top: 16px">
    <a-col :xs="24">
      <a-card title="AI 解读" :loading="loadingAi">
        <a-space style="margin-bottom: 12px" wrap>
          <a-button type="primary" @click="loadAi" :loading="loadingAi">AI 解读</a-button>
        </a-space>
        <MarkdownContent :content="aiText" />
        <a-alert v-if="aiError" type="error" show-icon :message="aiError" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { apiGetJson } from "../api";
import MarkdownContent from "../components/MarkdownContent.vue";

const props = defineProps({
  projectId: { type: String, required: true },
  refreshSeq: { type: Number, default: 0 }
});

const loading = ref(false);
const error = ref("");
const data = ref(null);
const loadingHistory = ref(false);
const historyError = ref("");
const historyItems = ref([]);
const loadingAi = ref(false);
const aiError = ref("");
const aiText = ref("");
const dailyEl = ref(null);
let dailyChart = null;
let dailyRo = null;

function formatUnix(value) {
  if (!value) return "-";
  const d = new Date(Number(value));
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString();
}

const ts = computed(() => formatUnix(data.value?.timestamp));

const statusCode = computed(() => {
  if (!data.value?.configured) return "";
  if (data.value?.building) return "BUILDING";
  return String(data.value?.result || "").toUpperCase();
});

const tagColor = computed(() => {
  const s = statusCode.value;
  if (s === "SUCCESS") return "green";
  if (s === "FAILURE") return "red";
  if (s === "UNSTABLE") return "orange";
  if (s === "ABORTED") return "default";
  if (s === "BUILDING") return "blue";
  if (s === "TIMEOUT") return "orange";
  return "default";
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

const statusLabel = computed(() => {
  const code = statusCode.value;
  if (!code) return "-";
  const zh = resultCodeToZh(code);
  return zh ? `${zh}（${code}）` : code;
});

const resultLabel = computed(() => {
  const code = String(data.value?.result || "").toUpperCase();
  if (!code) return "-";
  const zh = resultCodeToZh(code);
  return zh ? `${zh}（${code}）` : code;
});

const buildingText = computed(() => (data.value?.configured ? (data.value?.building ? "是" : "否") : "-"));

function isoDateFromTs(tsSeconds) {
  const ts = Number(tsSeconds || 0);
  if (!ts) return "";
  const d = new Date(ts * 1000);
  if (Number.isNaN(d.getTime())) return "";
  return d.toISOString().slice(0, 10);
}

const daily = computed(() => {
  const days = 14;
  const today = new Date();
  const buckets = {};
  for (let i = 0; i < days; i += 1) {
    const d = new Date(today);
    d.setDate(today.getDate() - (days - 1 - i));
    const key = d.toISOString().slice(0, 10);
    buckets[key] = { date: key, total: 0, success: 0, failure: 0 };
  }
  for (const it of historyItems.value || []) {
    const dkey = isoDateFromTs(it?.ts);
    if (!dkey || !buckets[dkey]) continue;
    const j = it?.jenkins || {};
    const building = Boolean(j?.building);
    const r = String(j?.result || "").toUpperCase();
    if (!building && !r) continue;
    buckets[dkey].total += 1;
    if (building) {
      buckets[dkey].failure += 0;
    } else if (r === "SUCCESS") {
      buckets[dkey].success += 1;
    } else {
      buckets[dkey].failure += 1;
    }
  }
  return Object.keys(buckets)
    .sort()
    .map((k) => buckets[k]);
});

const dailyAgg = computed(() => {
  let total = 0;
  let success = 0;
  let failure = 0;
  for (const it of daily.value) {
    total += Number(it.total || 0);
    success += Number(it.success || 0);
    failure += Number(it.failure || 0);
  }
  const rate = total ? Math.round((success / total) * 100) + "%" : "-";
  return { total, success, failure, rate };
});

const dailyMax = computed(() => Math.max(1, ...daily.value.map((x) => Number(x.total || 0))));
const barW = computed(() => 320 / Math.max(1, daily.value.length));
const yScale = computed(() => 96 / dailyMax.value);
const dailyStart = computed(() => (daily.value.length ? String(daily.value[0]?.date || "") : ""));
const dailyEnd = computed(() => (daily.value.length ? String(daily.value[daily.value.length - 1]?.date || "") : ""));

function ensureECharts() {
  return window.echarts || null;
}

function initChart(el, existing) {
  const echarts = ensureECharts();
  if (!echarts || !el) return null;
  return existing || echarts.init(el, null, { renderer: "canvas" });
}

function renderDailyChart() {
  nextTick(() => {
    if (!dailyEl.value) return;
    dailyChart = initChart(dailyEl.value, dailyChart);
    if (!dailyChart) return;
    const rows = daily.value || [];
    dailyChart.setOption(
      {
        backgroundColor: "transparent",
        grid: { left: 40, right: 16, top: 18, bottom: 28 },
        tooltip: { trigger: "axis" },
        legend: { data: ["成功", "失败"], textStyle: { color: "rgba(0,0,0,0.65)" } },
        xAxis: { type: "category", data: rows.map((r) => r.date), axisLabel: { color: "rgba(0,0,0,0.55)", fontSize: 10 } },
        yAxis: { type: "value", axisLabel: { color: "rgba(0,0,0,0.55)" }, splitLine: { lineStyle: { color: "rgba(0,0,0,0.08)" } } },
        series: [
          { name: "成功", type: "bar", stack: "t", data: rows.map((r) => r.success), itemStyle: { color: "#52c41a" } },
          { name: "失败", type: "bar", stack: "t", data: rows.map((r) => r.failure), itemStyle: { color: "#f5222d" } }
        ]
      },
      true
    );
    if (!dailyRo) {
      dailyRo = new ResizeObserver(() => dailyChart && dailyChart.resize());
      dailyRo.observe(dailyEl.value);
    }
  });
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    data.value = await apiGetJson("/api/jenkins/lastBuild", { projectId: props.projectId });
  } catch (e) {
    error.value = e?.message || String(e);
    data.value = null;
  } finally {
    loading.value = false;
  }
}

async function loadHistory() {
  loadingHistory.value = true;
  historyError.value = "";
  try {
    const data = await apiGetJson("/api/history/push-scan", { projectId: props.projectId, query: { limit: 200 } });
    historyItems.value = Array.isArray(data?.items) ? data.items : [];
  } catch (e) {
    historyError.value = e?.message || String(e);
    historyItems.value = [];
  } finally {
    loadingHistory.value = false;
  }
}

watch(daily, () => renderDailyChart(), { deep: true });

async function loadAi() {
  loadingAi.value = true;
  aiError.value = "";
  try {
    const data = await apiGetJson("/api/ai/jenkins/summary", { projectId: props.projectId });
    if (data?.enabled) aiText.value = String(data?.text || "");
    else aiText.value = String(data?.reason || "AI 未启用");
  } catch (e) {
    aiError.value = e?.message || String(e);
    aiText.value = "";
  } finally {
    loadingAi.value = false;
  }
}

watch(
  () => props.projectId,
  () => {
    load();
    loadHistory();
  }
);

watch(
  () => props.refreshSeq,
  () => {
    load();
    loadHistory();
  }
);

onMounted(() => {
  load();
  loadHistory();
});

onBeforeUnmount(() => {
  if (dailyRo) dailyRo.disconnect();
  dailyChart && dailyChart.dispose();
  dailyChart = null;
});
</script>
