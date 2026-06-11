<template>
  <a-row :gutter="[16, 16]">
    <a-col :xs="24">
      <a-card title="扫描历史" :loading="loading">
        <div v-if="daily.length" ref="dailyEl" style="width: 100%; height: 140px" />

        <a-space style="margin-bottom: 12px">
          <a-button @click="load">刷新</a-button>
          <a-tag>总数：{{ items.length }}</a-tag>
          <a-tag color="green">成功：{{ successCount }}</a-tag>
          <a-tag color="red">失败：{{ failureCount }}</a-tag>
          <a-tag color="blue">构建中：{{ buildingCount }}</a-tag>
        </a-space>
        <a-table
          :columns="columns"
          :data-source="items"
          :row-key="(r) => String(r.ts) + ':' + String(r.jenkins?.job || '')"
          size="middle"
          :pagination="{ pageSize: 20 }"
        >
          <template #bodyCell="{ column, record }">
            <template v-if="column.key === 'ts'">
              <a-typography-text>{{ formatUnix(record.ts) }}</a-typography-text>
            </template>
            <template v-else-if="column.key === 'job'">
              <a-typography-text>{{ record.jenkins?.job || "-" }}</a-typography-text>
            </template>
            <template v-else-if="column.key === 'jenkinsResult'">
              <a-tag :color="jenkinsResultColor(record.jenkins?.result, record.jenkins?.building)">
                {{ jenkinsResultLabel(record.jenkins?.result, record.jenkins?.building) }}
              </a-tag>
            </template>
            <template v-else-if="column.key === 'sonarGate'">
              <a-tag :color="sonarGateColor(record.sonar?.qualityGate)">{{ sonarGateLabel(record.sonar?.qualityGate) }}</a-tag>
            </template>
            <template v-else-if="column.key === 'buildUrl'">
              <template v-if="record.jenkins?.buildUrl">
                <a :href="record.jenkins.buildUrl" target="_blank" rel="noreferrer">打开</a>
              </template>
              <template v-else>-</template>
            </template>
          </template>
        </a-table>
        <a-alert v-if="error" type="error" show-icon :message="error" style="margin-top: 12px" />
      </a-card>
    </a-col>
  </a-row>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { apiGetJson } from "../api";

const props = defineProps({
  projectId: { type: String, required: true },
  refreshSeq: { type: Number, default: 0 }
});

const loading = ref(false);
const error = ref("");
const items = ref([]);
const dailyEl = ref(null);
let dailyChart = null;
let dailyRo = null;

const columns = [
  { title: "时间", dataIndex: "ts", key: "ts", width: 220 },
  { title: "任务", dataIndex: ["jenkins", "job"], key: "job", width: 260 },
  { title: "Jenkins", dataIndex: ["jenkins", "result"], key: "jenkinsResult", width: 140 },
  { title: "Sonar", dataIndex: ["sonar", "qualityGate"], key: "sonarGate", width: 120 },
  { title: "构建", dataIndex: ["jenkins", "buildUrl"], key: "buildUrl", width: 100 }
];

function formatUnix(value) {
  if (!value) return "";
  const d = new Date(Number(value) * 1000);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString();
}

function sonarGateColor(v) {
  if (v === "OK") return "green";
  if (v === "ERROR") return "red";
  return "default";
}

function resultCodeToZh(code) {
  if (code === "SUCCESS") return "成功";
  if (code === "FAILURE") return "失败";
  if (code === "UNSTABLE") return "不稳定";
  if (code === "ABORTED") return "已中止";
  if (code === "BUILDING") return "构建中";
  if (code === "TIMEOUT") return "超时";
  return "";
}

function jenkinsResultColor(result, building) {
  const v = building ? "BUILDING" : String(result || "").toUpperCase();
  if (v === "SUCCESS") return "green";
  if (v === "FAILURE") return "red";
  if (v === "UNSTABLE") return "orange";
  if (v === "ABORTED") return "default";
  if (v === "BUILDING") return "blue";
  if (v === "TIMEOUT") return "orange";
  return "default";
}

function jenkinsResultLabel(result, building) {
  const code = building ? "BUILDING" : String(result || "").toUpperCase();
  if (!code) return "-";
  const zh = resultCodeToZh(code);
  return zh ? `${zh}（${code}）` : code;
}

function sonarGateLabel(code) {
  if (code === "OK") return "通过（OK）";
  if (code === "ERROR") return "未通过（ERROR）";
  if (!code) return "-";
  return String(code);
}

const successCount = computed(() => items.value.filter((x) => x?.jenkins?.result === "SUCCESS").length);
const failureCount = computed(() => items.value.filter((x) => x?.jenkins?.result === "FAILURE").length);
const buildingCount = computed(() => items.value.filter((x) => x?.jenkins?.building).length);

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
  for (const it of items.value || []) {
    const key = isoDateFromTs(it?.ts);
    if (!key || !buckets[key]) continue;
    const j = it?.jenkins || {};
    const building = Boolean(j?.building);
    const r = String(j?.result || "").toUpperCase();
    if (!building && !r) continue;
    buckets[key].total += 1;
    if (building) {
      buckets[key].failure += 0;
    } else if (r === "SUCCESS") {
      buckets[key].success += 1;
    } else {
      buckets[key].failure += 1;
    }
  }
  return Object.keys(buckets)
    .sort()
    .map((k) => buckets[k]);
});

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
    const x = rows.map((r) => r.date);
    const success = rows.map((r) => Number(r.success || 0));
    const failure = rows.map((r) => Number(r.failure || 0));
    dailyChart.setOption(
      {
        backgroundColor: "transparent",
        grid: { left: 36, right: 16, top: 18, bottom: 28 },
        tooltip: { trigger: "axis" },
        legend: { data: ["成功", "失败"], textStyle: { color: "rgba(0,0,0,0.65)" } },
        xAxis: { type: "category", data: x, axisLabel: { color: "rgba(0,0,0,0.55)", fontSize: 10 } },
        yAxis: { type: "value", axisLabel: { color: "rgba(0,0,0,0.55)" }, splitLine: { lineStyle: { color: "rgba(0,0,0,0.08)" } } },
        series: [
          { name: "成功", type: "bar", stack: "t", data: success, itemStyle: { color: "#52c41a" } },
          { name: "失败", type: "bar", stack: "t", data: failure, itemStyle: { color: "#f5222d" } }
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
    const data = await apiGetJson("/api/history/push-scan", { projectId: props.projectId, query: { limit: 200 } });
    items.value = Array.isArray(data?.items) ? data.items : [];
  } catch (e) {
    error.value = e?.message || String(e);
    items.value = [];
  } finally {
    loading.value = false;
  }
}

watch(daily, () => renderDailyChart(), { deep: true });

watch(
  () => props.projectId,
  () => load()
);

watch(
  () => props.refreshSeq,
  () => load()
);

onMounted(load);

onBeforeUnmount(() => {
  if (dailyRo) dailyRo.disconnect();
  dailyChart && dailyChart.dispose();
  dailyChart = null;
});
</script>
