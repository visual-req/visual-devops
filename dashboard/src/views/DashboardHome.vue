<template>
  <div class="tech">
    <div class="hero">
      <a-space class="heroRow" align="center" wrap>
        <div class="badge">
          <span class="dot" />
          <span class="badgeText">控制中心</span>
        </div>
        <a-typography-title :level="4" style="margin: 0; color: rgba(255, 255, 255, 0.92)">总览</a-typography-title>
      </a-space>
      <a-typography-text type="secondary" style="color: rgba(255, 255, 255, 0.65)">
        全局视图：DevOps 指标、趋势与风险
      </a-typography-text>
      <div style="margin-top: 10px">
        <a-space wrap>
          <a-button size="small" @click="load" :loading="loading">刷新</a-button>
          <a-switch v-model:checked="ai" />
          <a-typography-text type="secondary" style="color: rgba(255, 255, 255, 0.65)">AI 健康建议</a-typography-text>
        </a-space>
      </div>
    </div>

    <a-alert
      v-if="backendErrorMessage"
      type="error"
      show-icon
      banner
      message="后端服务未连通"
      :description="backendErrorMessage"
      style="margin-bottom: 16px"
    />
    <a-alert
      v-for="item in systemAlerts"
      :key="item.key"
      :type="item.type"
      show-icon
      :message="item.message"
      :description="item.description"
      style="margin-bottom: 12px"
    />

    <a-row :gutter="[12, 12]">
      <a-col :xs="12" :sm="12" :md="6">
        <a-card class="glass mini" :bordered="false">
          <a-statistic title="项目数" :value="overview.count" />
        </a-card>
      </a-col>
      <a-col :xs="12" :sm="12" :md="6">
        <a-card class="glass mini" :bordered="false">
          <a-statistic title="平均健康分" :value="overview.avgHealth === null ? '-' : Number(overview.avgHealth).toFixed(1)" />
        </a-card>
      </a-col>
      <a-col :xs="12" :sm="12" :md="6">
        <a-card class="glass mini" :bordered="false">
          <a-statistic title="扫描成功率" :value="summary.pushScanRate" />
        </a-card>
      </a-col>
      <a-col :xs="12" :sm="12" :md="6">
        <a-card class="glass mini" :bordered="false">
          <a-statistic title="服务在线" :value="`GitLab ${summary.gitlabOk}/${overview.count} · Nexus ${summary.nexusOk}/${overview.count}`" />
        </a-card>
      </a-col>
    </a-row>

    <a-row :gutter="[12, 12]" style="margin-top: 12px">
      <a-col :xs="24" :md="12">
        <a-card class="glass mini" :bordered="false" title="Jenkins 成功（近 14 天）">
          <div ref="jenkinsChartEl" style="width: 100%; height: 160px" />
          <a-space wrap size="small" style="margin-top: 8px">
            <a-tag color="green">成功：{{ jenkinsDailyAgg.success }}</a-tag>
            <a-tag>总计：{{ jenkinsDailyAgg.total }}</a-tag>
            <a-tag color="blue">成功率：{{ jenkinsDailyAgg.rate }}</a-tag>
            <a-typography-text type="secondary">{{ jenkinsDailyLabel }}</a-typography-text>
          </a-space>
          <a-alert v-if="trendsError" type="error" show-icon :message="trendsError" style="margin-top: 12px" />
        </a-card>
      </a-col>
      <a-col :xs="24" :md="12">
        <a-card class="glass mini" :bordered="false" title="Git 提交（近 14 天）">
          <div ref="gitChartEl" style="width: 100%; height: 160px" />
          <a-space wrap size="small" style="margin-top: 8px">
            <a-tag color="blue">提交：{{ gitAgg.total }}</a-tag>
            <a-tag>最近：{{ gitAgg.latestText }}</a-tag>
            <a-tag :color="statusAgg.gitlabOk === overview.count ? 'green' : 'orange'">GitLab 在线：{{ statusAgg.gitlabOk }}/{{ overview.count }}</a-tag>
          </a-space>
        </a-card>
      </a-col>
    </a-row>

    <a-row :gutter="[12, 12]" style="margin-top: 12px">
      <a-col :xs="24" :md="12">
        <a-card class="glass mini" :bordered="false" title="Sonar 风险 Top（Bugs+Vulns+Smells）">
          <div ref="sonarChartEl" style="width: 100%; height: 160px" />
          <a-space wrap size="small" style="margin-top: 8px">
            <a-tag color="green">OK：{{ summary.sonarOk }}/{{ overview.count }}</a-tag>
            <a-tag color="orange">展示：{{ sonarRiskBars.length }}</a-tag>
          </a-space>
        </a-card>
      </a-col>
      <a-col :xs="24" :md="12">
        <a-card class="glass mini" :bordered="false" title="Nexus 制品（近 14 天）">
          <div ref="nexusChartEl" style="width: 100%; height: 160px" />
          <a-space wrap size="small" style="margin-top: 8px">
            <a-tag color="green">制品：{{ nexusAgg.total }}</a-tag>
            <a-tag>最近：{{ nexusAgg.latestText }}</a-tag>
            <a-tag color="blue">频率：{{ nexusAgg.avgPerDayText }}</a-tag>
            <a-tag :color="summary.nexusOk === overview.count ? 'green' : 'orange'">在线：{{ summary.nexusOk }}/{{ overview.count }}</a-tag>
          </a-space>
        </a-card>
      </a-col>
    </a-row>

    <a-row :gutter="[16, 16]" style="margin-top: 16px">
      <a-col :xs="24" :xl="16">
        <a-card class="glass" :bordered="false" :loading="loading">
          <a-tabs>
            <a-tab-pane key="projects" tab="项目概览">
              <a-table
                :columns="columns"
                :data-source="overview.projects"
                rowKey="id"
                size="small"
                :scroll="{ x: 1220 }"
                :pagination="{ pageSize: 10 }"
              >
                <template #bodyCell="{ column, record }">
                  <template v-if="column.key === 'id'">
                    <a-space>
                      <a-tag color="blue">{{ record.id }}</a-tag>
                      <a-typography-text style="color: rgba(255, 255, 255, 0.88)">{{ record.name }}</a-typography-text>
                    </a-space>
                  </template>
                  <template v-else-if="column.key === 'health'">
                    <a-space>
                      <a-tag :color="record.health?.score >= 80 ? 'green' : record.health?.score >= 60 ? 'orange' : 'red'">
                        {{ record.health?.score ?? "-" }}
                      </a-tag>
                      <div v-if="record.healthAi?.enabled" class="health-ai">
                        <MarkdownContent :content="record.healthAi.text" />
                      </div>
                    </a-space>
                  </template>
                  <template v-else-if="column.key === 'lastPushScan'">
                    <a-tag v-if="record.lastPushScan?.status" :color="String(record.lastPushScan.status).toUpperCase() === 'SUCCESS' ? 'green' : 'red'">
                      {{ record.lastPushScan.status }}
                    </a-tag>
                    <a-typography-text v-else type="secondary">-</a-typography-text>
                  </template>
                  <template v-else-if="column.key === 'jenkins'">
                    <a-space>
                      <a-tag v-if="record.jenkins?.result" :color="String(record.jenkins.result).toUpperCase() === 'SUCCESS' ? 'green' : 'red'">
                        {{ record.jenkins.result }}
                      </a-tag>
                      <a-typography-text v-else type="secondary">-</a-typography-text>
                      <a-typography-text type="secondary">#{{ record.jenkins?.number ?? "-" }}</a-typography-text>
                      <a-typography-text v-if="record.jenkins?.totalJobs" type="secondary">
                        {{ record.jenkins.okJobs ?? 0 }}/{{ record.jenkins.totalJobs }}
                      </a-typography-text>
                    </a-space>
                  </template>
                  <template v-else-if="column.key === 'sonar'">
                    <a-space>
                      <a-tag v-if="record.sonar?.qualityGate" :color="String(record.sonar.qualityGate).toUpperCase() === 'OK' ? 'green' : 'red'">
                        {{ record.sonar.qualityGate }}
                      </a-tag>
                      <a-typography-text v-else type="secondary">-</a-typography-text>
                      <a-typography-text v-if="record.sonar?.totalProjects" type="secondary">
                        {{ record.sonar.okProjects ?? 0 }}/{{ record.sonar.totalProjects }}
                      </a-typography-text>
                    </a-space>
                  </template>
                  <template v-else-if="column.key === 'gitlab'">
                    <a-tag :color="record.gitlab?.configured && !record.gitlab?.error ? 'green' : 'red'">
                      {{ record.gitlab?.configured && !record.gitlab?.error ? "在线" : "离线" }}
                    </a-tag>
                  </template>
                  <template v-else-if="column.key === 'nexus'">
                    <a-tag :color="record.nexus?.configured && !record.nexus?.error ? 'green' : 'red'">
                      {{ record.nexus?.configured && !record.nexus?.error ? "在线" : "离线" }}
                    </a-tag>
                  </template>
                  <template v-else-if="column.key === 'actions'">
                    <a-space>
                      <a-button size="small" type="primary" @click="openProject(record.id)">打开</a-button>
                    </a-space>
                  </template>
                </template>
              </a-table>
            </a-tab-pane>
            <a-tab-pane key="trend" tab="趋势">
              <a-row :gutter="[12, 12]">
                <a-col :xs="24" :md="12">
                  <a-card class="glass mini" :bordered="false" title="平台在线情况">
                    <a-space direction="vertical" style="width: 100%">
                      <a-space style="justify-content: space-between; width: 100%">
                        <a-typography-text style="color: rgba(255, 255, 255, 0.85)">GitLab</a-typography-text>
                        <a-typography-text type="secondary">{{ statusAgg.gitlabOk }}/{{ overview.count }}</a-typography-text>
                      </a-space>
                      <a-progress :percent="Math.round(statusAgg.gitlabRate * 100)" size="small" :show-info="false" />
                      <a-space style="justify-content: space-between; width: 100%">
                        <a-typography-text style="color: rgba(255, 255, 255, 0.85)">Nexus</a-typography-text>
                        <a-typography-text type="secondary">{{ summary.nexusOk }}/{{ overview.count }}</a-typography-text>
                      </a-space>
                      <a-progress :percent="Math.round(statusAgg.nexusRate * 100)" size="small" :show-info="false" />
                      <a-space style="justify-content: space-between; width: 100%">
                        <a-typography-text style="color: rgba(255, 255, 255, 0.85)">Sonar</a-typography-text>
                        <a-typography-text type="secondary">{{ summary.sonarOk }}/{{ overview.count }}</a-typography-text>
                      </a-space>
                      <a-progress :percent="Math.round(statusAgg.sonarRate * 100)" size="small" :show-info="false" />
                    </a-space>
                  </a-card>
                </a-col>
                <a-col :xs="24" :md="12">
                  <a-card class="glass mini" :bordered="false" title="构建 & 扫描">
                    <a-space direction="vertical" style="width: 100%">
                      <a-typography-text style="color: rgba(255, 255, 255, 0.65)">扫描：{{ summary.pushScanSuccess }} 成功 / {{ summary.pushScanFailure }} 失败</a-typography-text>
                      <a-typography-text style="color: rgba(255, 255, 255, 0.65)">Jenkins：{{ buildAgg.successJobs }} 成功 / {{ buildAgg.failureJobs }} 失败</a-typography-text>
                      <a-typography-text style="color: rgba(255, 255, 255, 0.65)">累计构建号估算：{{ buildAgg.totalBuildCount }}</a-typography-text>
                    </a-space>
                  </a-card>
                </a-col>
              </a-row>
            </a-tab-pane>
            <a-tab-pane key="quality" tab="质量">
              <a-row :gutter="[12, 12]">
                <a-col :xs="24" :md="6">
                  <a-card class="glass mini" :bordered="false">
                    <a-statistic title="Sonar 通过项目" :value="summary.sonarOk + '/' + overview.count" />
                  </a-card>
                </a-col>
                <a-col :xs="24" :md="6">
                  <a-card class="glass mini" :bordered="false">
                    <a-statistic title="Bugs(汇总)" :value="qualityAgg.bugs" />
                  </a-card>
                </a-col>
                <a-col :xs="24" :md="6">
                  <a-card class="glass mini" :bordered="false">
                    <a-statistic title="漏洞(汇总)" :value="qualityAgg.vulns" />
                  </a-card>
                </a-col>
                <a-col :xs="24" :md="6">
                  <a-card class="glass mini" :bordered="false">
                    <a-statistic title="覆盖率(均值)" :value="qualityAgg.coverage === null ? '-' : qualityAgg.coverage.toFixed(1) + '%'" />
                  </a-card>
                </a-col>
                <a-col :xs="24">
                  <a-card class="glass mini" :bordered="false" title="风险项目（按健康分）">
                    <a-list :data-source="trend.lowHealth" size="small" :locale="{ emptyText: '暂无数据' }">
                      <template #renderItem="{ item }">
                        <a-list-item>
                          <a-space style="justify-content: space-between; width: 100%">
                            <a-typography-text style="color: rgba(255, 255, 255, 0.85)">{{ item.name }}</a-typography-text>
                            <a-tag :color="item.score >= 60 ? 'orange' : 'red'">{{ item.score }}</a-tag>
                          </a-space>
                        </a-list-item>
                      </template>
                    </a-list>
                  </a-card>
                </a-col>
              </a-row>
            </a-tab-pane>
            <a-tab-pane key="artifact" tab="制品">
              <a-card class="glass mini" :bordered="false" title="Nexus 状态">
                <a-list :data-source="trend.nexus" size="small" :locale="{ emptyText: '暂无数据' }">
                  <template #renderItem="{ item }">
                    <a-list-item>
                      <a-space style="justify-content: space-between; width: 100%">
                        <a-typography-text style="color: rgba(255, 255, 255, 0.85)">{{ item.name }}</a-typography-text>
                        <a-tag :color="item.ok ? 'green' : 'red'">{{ item.ok ? '在线' : '离线' }}</a-tag>
                      </a-space>
                    </a-list-item>
                  </template>
                </a-list>
              </a-card>
            </a-tab-pane>
          </a-tabs>
        </a-card>
      </a-col>

      <a-col :xs="24" :xl="8">
        <a-card class="glass" :bordered="false">
          <a-tabs size="small">
            <a-tab-pane key="summary" tab="概览">
              <a-space direction="vertical" style="width: 100%">
                <a-typography-text style="color: rgba(255, 255, 255, 0.65)">平均健康分：{{ overview.avgHealth === null ? "-" : overview.avgHealth.toFixed(1) }}</a-typography-text>
                <a-typography-text style="color: rgba(255, 255, 255, 0.65)">Sonar OK：{{ summary.sonarOk }} / {{ overview.count }}</a-typography-text>
                <a-typography-text style="color: rgba(255, 255, 255, 0.65)">Jenkins SUCCESS：{{ summary.jenkinsOk }} / {{ overview.count }}</a-typography-text>
                <a-typography-text style="color: rgba(255, 255, 255, 0.65)">GitLab 在线：{{ summary.gitlabOk }} / {{ overview.count }}</a-typography-text>
                <a-typography-text style="color: rgba(255, 255, 255, 0.65)">Nexus 在线：{{ summary.nexusOk }} / {{ overview.count }}</a-typography-text>
                <a-typography-text style="color: rgba(255, 255, 255, 0.65)">扫描成功率：{{ summary.pushScanRate }}</a-typography-text>
                <a-divider style="margin: 8px 0" />
                <a-typography-text style="color: rgba(255, 255, 255, 0.65)">近 14 天 Jenkins 成功率：{{ jenkinsDailyAgg.rate }}</a-typography-text>
                <a-typography-text style="color: rgba(255, 255, 255, 0.65)">Sonar 指标汇总：Bugs {{ qualityAgg.bugs }} · 漏洞 {{ qualityAgg.vulns }} · 异味 {{ qualityAgg.smells }}</a-typography-text>
                <a-typography-text style="color: rgba(255, 255, 255, 0.65)">Sonar 覆盖率均值：{{ qualityAgg.coverage === null ? "-" : qualityAgg.coverage.toFixed(1) + "%" }}</a-typography-text>
                <a-typography-text type="secondary">统计口径：总览来自 /api/dashboard/overview；趋势来自 /api/dashboard/trends（近 14 天）。</a-typography-text>
                <a-typography-text type="secondary">提示：provider=auto 时会在 real 与 mock 之间自动切换，在线/离线代表基础接口可达。</a-typography-text>
              </a-space>
            </a-tab-pane>
            <a-tab-pane key="events" tab="动态">
              <a-timeline>
                <a-timeline-item v-for="ev in recentEvents" :key="ev.key" :color="ev.level === 'high' ? 'red' : ev.level === 'medium' ? 'orange' : 'blue'">
                  <a-space direction="vertical" style="width: 100%">
                    <a-typography-text style="color: rgba(255, 255, 255, 0.82)">{{ ev.text }}</a-typography-text>
                    <a-typography-text type="secondary">{{ ev.time }}</a-typography-text>
                  </a-space>
                </a-timeline-item>
              </a-timeline>
            </a-tab-pane>
            <a-tab-pane key="warnings" tab="预警">
              <a-list :data-source="warnings" size="small" :locale="{ emptyText: '暂无预警' }">
                <template #renderItem="{ item }">
                  <a-list-item>
                    <a-tag :color="item.level === 'high' ? 'red' : item.level === 'medium' ? 'orange' : 'blue'">
                      {{ item.level === 'high' ? '高' : item.level === 'medium' ? '中' : '低' }}
                    </a-tag>
                    <a-typography-text style="color: rgba(255, 255, 255, 0.82)">{{ item.text }}</a-typography-text>
                  </a-list-item>
                </template>
              </a-list>
            </a-tab-pane>
          </a-tabs>
        </a-card>
      </a-col>
    </a-row>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { apiGetJson } from "../api";
import MarkdownContent from "../components/MarkdownContent.vue";

defineProps({
  refreshSeq: { type: Number, default: 0 }
});

const router = useRouter();
const loading = ref(false);
const error = ref("");
const ai = ref(false);
const overview = ref({ count: 0, avgHealth: null, projects: [] });
const trends = ref({ pushScanDaily: [], jenkinsDaily: [] });
const trendsError = ref("");
const jenkinsChartEl = ref(null);
const gitChartEl = ref(null);
const sonarChartEl = ref(null);
const nexusChartEl = ref(null);
let jenkinsChart = null;
let gitChart = null;
let sonarChart = null;
let nexusChart = null;
let jenkinsRo = null;
let gitRo = null;
let sonarRo = null;
let nexusRo = null;

function openProject(id) {
  router.push({ name: "project", params: { projectId: id } });
}

const columns = [
  { title: "项目", key: "id", width: 280 },
  { title: "仓库", dataIndex: "repoPath", key: "repoPath" },
  { title: "最近扫描", key: "lastPushScan", width: 140 },
  { title: "Jenkins", key: "jenkins", width: 180 },
  { title: "Sonar", key: "sonar", width: 160 },
  { title: "GitLab", key: "gitlab", width: 140 },
  { title: "Nexus", key: "nexus", width: 140 },
  { title: "健康度", key: "health" },
  { title: "操作", key: "actions", width: 180 }
];

const summary = computed(() => {
  const ps = { total: 0, success: 0, failure: 0 };
  let sonarOk = 0;
  let jenkinsOk = 0;
  let gitlabOk = 0;
  let nexusOk = 0;
  const list = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  for (const p of list) {
    const pushScan = p?.pushScan || {};
    ps.total += Number(pushScan.total || 0);
    ps.success += Number(pushScan.success || 0);
    ps.failure += Number(pushScan.failure || 0);
    if (String(p?.sonar?.qualityGate || "").toUpperCase() === "OK") sonarOk += 1;
    if (String(p?.jenkins?.result || "").toUpperCase() === "SUCCESS") jenkinsOk += 1;
    if (Boolean(p?.gitlab?.configured) && !p?.gitlab?.error) gitlabOk += 1;
    if (Boolean(p?.nexus?.configured) && !p?.nexus?.error) nexusOk += 1;
  }
  const rate = ps.total ? Math.round((ps.success / ps.total) * 100) + "%" : "-";
  return {
    pushScanRate: rate,
    pushScanSuccess: ps.success,
    pushScanFailure: ps.failure,
    sonarOk,
    jenkinsOk,
    gitlabOk,
    nexusOk
  };
});

const statusAgg = computed(() => {
  const total = Math.max(0, Number(overview.value?.count || 0));
  const gitlabOk = Number(summary.value?.gitlabOk || 0);
  const nexusOk = Number(summary.value?.nexusOk || 0);
  const sonarOk = Number(summary.value?.sonarOk || 0);
  const gitlabRate = total ? gitlabOk / total : 0;
  const nexusRate = total ? nexusOk / total : 0;
  const sonarRate = total ? sonarOk / total : 0;
  return {
    total,
    gitlabOk,
    nexusOk,
    sonarOk,
    gitlabRate,
    nexusRate,
    sonarRate,
    gitlabPercent: total ? Math.round(gitlabRate * 100) + "%" : "-",
    nexusPercent: total ? Math.round(nexusRate * 100) + "%" : "-",
    sonarPercent: total ? Math.round(sonarRate * 100) + "%" : "-"
  };
});

const backendErrorMessage = computed(() => {
  const msg = String(error.value || "").trim();
  if (!msg) return "";
  if (msg === "Failed to fetch" || msg.includes("NetworkError")) {
    return "无法连接后端接口，请确认后端服务已启动，并检查浏览器到 /api 的代理是否可用。";
  }
  return msg;
});

function normalizeSystemError(message) {
  const msg = String(message || "").trim();
  if (!msg) return "";
  if (msg.includes("Connection refused")) return "服务未启动或端口不可访问";
  if (msg.includes("404")) return "接口或资源不存在";
  return msg;
}

const systemAlerts = computed(() => {
  const list = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  const out = [];
  const seen = new Set();
  const pushAlert = (key, type, message, description) => {
    const k = `${key}:${message}:${description}`;
    if (!message || seen.has(k)) return;
    seen.add(k);
    out.push({ key: k, type, message, description });
  };
  for (const p of list) {
    const name = String(p?.name || p?.id || "项目");
    const gitlabError = String(p?.gitlab?.error || "").trim();
    if (gitlabError) {
      pushAlert(
        `gitlab:${name}`,
        "warning",
        "GitLab 未连通",
        `${name}：${normalizeSystemError(gitlabError)}${p?.gitlab?.url ? `，地址 ${p.gitlab.url}` : ""}`
      );
    }
    const sonarError = String(p?.sonar?.error || "").trim();
    if (sonarError) {
      pushAlert(
        `sonar:${name}`,
        "warning",
        "Sonar 未连通",
        `${name}：${normalizeSystemError(sonarError)}${p?.sonar?.projectKey ? `，项目 ${p.sonar.projectKey}` : ""}`
      );
    }
    const nexusError = String(p?.nexus?.error || "").trim();
    if (nexusError) {
      pushAlert(
        `nexus:${name}`,
        "warning",
        "Nexus 未连通",
        `${name}：${normalizeSystemError(nexusError)}${p?.nexus?.url ? `，地址 ${p.nexus.url}` : ""}`
      );
    }
    const jobs = Array.isArray(p?.jenkins?.jobs) ? p.jenkins.jobs : [];
    for (const job of jobs) {
      const jobError = String(job?.error || "").trim();
      if (!jobError) continue;
      const jobName = String(job?.job_name || job?.jobName || "").trim() || "未命名 Job";
      if (jobError.includes("404")) {
        pushAlert(`jenkins404:${name}:${jobName}`, "warning", "Jenkins Job 不存在", `${name}：${jobName}`);
      } else {
        pushAlert(`jenkins:${name}:${jobName}`, "warning", "Jenkins 未连通", `${name}：${jobName}，${normalizeSystemError(jobError)}`);
      }
    }
  }
  return out.slice(0, 8);
});

const buildAgg = computed(() => {
  const list = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  let totalBuildCount = 0;
  let successJobs = 0;
  let failureJobs = 0;
  for (const p of list) {
    const j = p?.jenkins || {};
    totalBuildCount += Number(j?.totalBuildCount || 0);
    const jobs = Array.isArray(j?.jobs) ? j.jobs : [];
    for (const it of jobs) {
      const r = String(it?.result || "").toUpperCase();
      if (!r) continue;
      if (r === "SUCCESS") successJobs += 1;
      else if (["FAILURE", "ABORTED", "UNSTABLE", "TIMEOUT"].includes(r)) failureJobs += 1;
    }
  }
  return { totalBuildCount, successJobs, failureJobs };
});

const qualityAgg = computed(() => {
  const list = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  let bugs = 0;
  let vulns = 0;
  let smells = 0;
  let coverageSum = 0;
  let coverageN = 0;
  const num = (v) => {
    const x = Number(String(v ?? "").trim());
    return Number.isFinite(x) ? x : 0;
  };
  for (const p of list) {
    const sonar = p?.sonar || {};
    const projects = Array.isArray(sonar?.projects) ? sonar.projects : [];
    for (const sp of projects) {
      const m = sp?.metrics || {};
      bugs += num(m?.bugs);
      vulns += num(m?.vulnerabilities);
      smells += num(m?.code_smells);
      const cov = num(m?.coverage);
      if (cov) {
        coverageSum += cov;
        coverageN += 1;
      }
    }
  }
  return { bugs, vulns, smells, coverage: coverageN ? coverageSum / coverageN : null };
});

const trend = computed(() => {
  const list = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  const items = list.map((p) => ({
    id: String(p?.id || ""),
    name: String(p?.name || p?.id || ""),
    score: Number(p?.health?.score || 0),
    nexusOk: Boolean(p?.nexus?.configured) && !p?.nexus?.error
  }));
  const lowHealth = items
    .filter((x) => x.score > 0)
    .slice()
    .sort((a, b) => a.score - b.score)
    .slice(0, 6);
  const nexus = items.map((x) => ({ id: x.id, name: x.name, ok: x.nexusOk }));
  return { lowHealth, nexus };
});

const jenkinsDaily = computed(() => (Array.isArray(trends.value?.jenkinsDaily) ? trends.value.jenkinsDaily : []));
const jenkinsDailyAgg = computed(() => {
  const list = jenkinsDaily.value;
  let success = 0;
  let total = 0;
  for (const it of list) {
    success += Number(it?.success || 0);
    total += Number(it?.total || 0);
  }
  const rate = total ? Math.round((success / total) * 100) + "%" : "-";
  return { success, total, rate };
});
const jenkinsDailyLabel = computed(() => {
  const list = jenkinsDaily.value;
  if (!list.length) return "";
  const a = String(list[0]?.date || "");
  const b = String(list[list.length - 1]?.date || "");
  return a && b ? `${a} ~ ${b}` : "";
});
const jenkinsDailyStart = computed(() => {
  const list = jenkinsDaily.value;
  return list.length ? String(list[0]?.date || "") : "";
});
const jenkinsDailyEnd = computed(() => {
  const list = jenkinsDaily.value;
  return list.length ? String(list[list.length - 1]?.date || "") : "";
});
const maxTotal = computed(() => {
  const list = jenkinsDaily.value;
  return Math.max(1, ...list.map((x) => Number(x?.total || 0)));
});
const barW = computed(() => {
  const n = Math.max(1, jenkinsDaily.value.length);
  return 320 / n;
});
const yScale = computed(() => 80 / maxTotal.value);

const sonarRiskBars = computed(() => {
  const list = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  const num = (v) => {
    const x = Number(String(v ?? "").trim());
    return Number.isFinite(x) ? x : 0;
  };
  const items = list
    .map((p) => {
      const sonar = p?.sonar || {};
      const projects = Array.isArray(sonar?.projects) ? sonar.projects : [];
      let sum = 0;
      for (const sp of projects) {
        const m = sp?.metrics || {};
        sum += num(m?.bugs) + num(m?.vulnerabilities) + num(m?.code_smells);
      }
      return { id: String(p?.id || ""), name: String(p?.name || p?.id || ""), value: sum };
    })
    .filter((x) => x.id)
    .sort((a, b) => b.value - a.value)
    .slice(0, 8);
  return items;
});
const sonarRiskMax = computed(() => Math.max(1, ...sonarRiskBars.value.map((x) => Number(x.value || 0))));
const sonarBarW = computed(() => 320 / Math.max(1, sonarRiskBars.value.length));
const sonarYScale = computed(() => 80 / sonarRiskMax.value);

function formatTs(ts) {
  const t = Number(ts || 0);
  if (!t) return "-";
  const d = new Date(t * 1000);
  if (Number.isNaN(d.getTime())) return "-";
  return d.toLocaleString();
}

function mergeDaily(list) {
  const map = {};
  for (const it of list || []) {
    const k = String(it?.date || "");
    if (!k) continue;
    map[k] = (map[k] || 0) + Number(it?.count || 0);
  }
  return Object.keys(map)
    .sort()
    .map((k) => ({ date: k, count: map[k] }));
}

const gitAgg = computed(() => {
  const projects = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  const daily = mergeDaily(projects.flatMap((p) => (Array.isArray(p?.git?.daily) ? p.git.daily : [])));
  const total = daily.reduce((acc, x) => acc + Number(x.count || 0), 0);
  const latestTs = Math.max(
    0,
    ...projects.map((p) => Number(p?.git?.latestTs || 0)).filter((x) => Number.isFinite(x))
  );
  return { total, latestTs, latestText: formatTs(latestTs), daily };
});
const gitDaily = computed(() => {
  const items = gitAgg.value.daily;
  const last14 = items.slice(-14);
  return last14;
});
const gitDailyMax = computed(() => Math.max(1, ...gitDaily.value.map((x) => Number(x.count || 0))));
const gitBarW = computed(() => 320 / Math.max(1, gitDaily.value.length));
const gitYScale = computed(() => 44 / gitDailyMax.value);

const nexusAgg = computed(() => {
  const projects = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  const total = projects.reduce((acc, p) => acc + Number(p?.nexusArtifacts?.total || 0), 0);
  const latestTs = Math.max(
    0,
    ...projects.map((p) => Number(p?.nexusArtifacts?.latestTs || 0)).filter((x) => Number.isFinite(x))
  );
  const daily = mergeDaily(projects.flatMap((p) => (Array.isArray(p?.nexusArtifacts?.daily) ? p.nexusArtifacts.daily : [])));
  const avgPerDay = daily.length ? daily.reduce((acc, x) => acc + Number(x.count || 0), 0) / daily.length : 0;
  return { total, latestTs, latestText: formatTs(latestTs), avgPerDay, avgPerDayText: avgPerDay ? avgPerDay.toFixed(1) + "/天" : "-" , daily };
});
const nexusDaily = computed(() => nexusAgg.value.daily.slice(-14));
const nexusDailyMax = computed(() => Math.max(1, ...nexusDaily.value.map((x) => Number(x.count || 0))));
const nexusBarW = computed(() => 320 / Math.max(1, nexusDaily.value.length));
const nexusYScale = computed(() => 44 / nexusDailyMax.value);

function ensureECharts() {
  return window.echarts || null;
}

function initChart(el, existing) {
  const echarts = ensureECharts();
  if (!echarts || !el) return null;
  return existing || echarts.init(el, null, { renderer: "canvas" });
}

function renderOverviewCharts() {
  nextTick(() => {
    if (jenkinsChartEl.value) {
      jenkinsChart = initChart(jenkinsChartEl.value, jenkinsChart);
      if (jenkinsChart) {
        const rows = jenkinsDaily.value || [];
        jenkinsChart.setOption(
          {
            backgroundColor: "transparent",
            grid: { left: 40, right: 16, top: 18, bottom: 28 },
            tooltip: { trigger: "axis" },
            xAxis: { type: "category", data: rows.map((r) => r.date), axisLabel: { color: "rgba(255,255,255,0.65)", fontSize: 10 } },
            yAxis: { type: "value", axisLabel: { color: "rgba(255,255,255,0.65)" }, splitLine: { lineStyle: { color: "rgba(255,255,255,0.12)" } } },
            series: [{ type: "bar", data: rows.map((r) => r.success), itemStyle: { color: "#52c41a" } }]
          },
          true
        );
      }
      if (!jenkinsRo) {
        jenkinsRo = new ResizeObserver(() => jenkinsChart && jenkinsChart.resize());
        jenkinsRo.observe(jenkinsChartEl.value);
      }
    }

    if (gitChartEl.value) {
      gitChart = initChart(gitChartEl.value, gitChart);
      if (gitChart) {
        const rows = gitDaily.value || [];
        gitChart.setOption(
          {
            backgroundColor: "transparent",
            grid: { left: 40, right: 16, top: 18, bottom: 28 },
            tooltip: { trigger: "axis" },
            xAxis: { type: "category", data: rows.map((r) => r.date), axisLabel: { color: "rgba(255,255,255,0.65)", fontSize: 10 } },
            yAxis: { type: "value", axisLabel: { color: "rgba(255,255,255,0.65)" }, splitLine: { lineStyle: { color: "rgba(255,255,255,0.12)" } } },
            series: [{ type: "bar", data: rows.map((r) => r.count), itemStyle: { color: "#1677ff" } }]
          },
          true
        );
      }
      if (!gitRo) {
        gitRo = new ResizeObserver(() => gitChart && gitChart.resize());
        gitRo.observe(gitChartEl.value);
      }
    }

    if (sonarChartEl.value) {
      sonarChart = initChart(sonarChartEl.value, sonarChart);
      if (sonarChart) {
        const rows = sonarRiskBars.value || [];
        sonarChart.setOption(
          {
            backgroundColor: "transparent",
            grid: { left: 120, right: 16, top: 12, bottom: 12 },
            tooltip: { trigger: "axis" },
            xAxis: { type: "value", axisLabel: { color: "rgba(255,255,255,0.65)" }, splitLine: { lineStyle: { color: "rgba(255,255,255,0.12)" } } },
            yAxis: { type: "category", data: rows.map((r) => r.name), axisLabel: { color: "rgba(255,255,255,0.65)" } },
            series: [{ type: "bar", data: rows.map((r) => r.value), itemStyle: { color: "#faad14" } }]
          },
          true
        );
      }
      if (!sonarRo) {
        sonarRo = new ResizeObserver(() => sonarChart && sonarChart.resize());
        sonarRo.observe(sonarChartEl.value);
      }
    }

    if (nexusChartEl.value) {
      nexusChart = initChart(nexusChartEl.value, nexusChart);
      if (nexusChart) {
        const rows = nexusDaily.value || [];
        nexusChart.setOption(
          {
            backgroundColor: "transparent",
            grid: { left: 40, right: 16, top: 18, bottom: 28 },
            tooltip: { trigger: "axis" },
            xAxis: { type: "category", data: rows.map((r) => r.date), axisLabel: { color: "rgba(255,255,255,0.65)", fontSize: 10 } },
            yAxis: { type: "value", axisLabel: { color: "rgba(255,255,255,0.65)" }, splitLine: { lineStyle: { color: "rgba(255,255,255,0.12)" } } },
            series: [{ type: "bar", data: rows.map((r) => r.count), itemStyle: { color: "#52c41a" } }]
          },
          true
        );
      }
      if (!nexusRo) {
        nexusRo = new ResizeObserver(() => nexusChart && nexusChart.resize());
        nexusRo.observe(nexusChartEl.value);
      }
    }
  });
}

const recentEvents = computed(() => {
  const list = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  const out = [];
  const fmt = (ms) => {
    try {
      return new Date(ms).toLocaleString();
    } catch {
      return "-";
    }
  };
  for (const p of list) {
    const id = String(p?.id || "");
    const name = String(p?.name || id);
    const last = p?.lastPushScan || {};
    if (typeof last?.ts === "number") {
      const ms = last.ts > 10_000_000_000 ? last.ts : last.ts * 1000;
      out.push({
        key: `${id}-pushscan-${ms}`,
        ts: ms,
        level: String(last?.status || "").toUpperCase() === "SUCCESS" ? "low" : "high",
        text: `项目 ${name} 扫描：${String(last?.status || "-")}`,
        time: fmt(ms)
      });
    }
    const jobs = Array.isArray(p?.jenkins?.jobs) ? p.jenkins.jobs : [];
    for (const j of jobs.slice(0, 1)) {
      const ts = Number(j?.timestamp || 0);
      if (ts) {
        out.push({
          key: `${id}-jenkins-${ts}`,
          ts,
          level: String(j?.result || "").toUpperCase() === "SUCCESS" ? "low" : "medium",
          text: `项目 ${name} Jenkins 构建：${String(j?.job_name || "")} #${String(j?.number ?? "-")} ${String(j?.result || "-")}`,
          time: fmt(ts)
        });
      }
    }
  }
  return out
    .filter((x) => Number.isFinite(x.ts))
    .sort((a, b) => b.ts - a.ts)
    .slice(0, 10);
});

const warnings = computed(() => {
  const list = Array.isArray(overview.value?.projects) ? overview.value.projects : [];
  const out = [];
  for (const p of list) {
    const id = String(p?.id || "");
    const health = Number(p?.health?.score ?? 0);
    if (health && health < 60) out.push({ level: "high", text: `项目 ${id} 健康分偏低（${health}）` });
    const qg = String(p?.sonar?.qualityGate || "").toUpperCase();
    if (qg && qg !== "OK") out.push({ level: "high", text: `项目 ${id} Sonar 质量门禁：${qg}` });
    const jr = String(p?.jenkins?.result || "").toUpperCase();
    if (jr && jr !== "SUCCESS") out.push({ level: "medium", text: `项目 ${id} Jenkins 最近构建：${jr}` });
    const last = String(p?.lastPushScan?.status || "").toUpperCase();
    if (last && last !== "SUCCESS") out.push({ level: "medium", text: `项目 ${id} 最近扫描：${last}` });
    if (!Boolean(p?.gitlab?.configured) || p?.gitlab?.error) out.push({ level: "low", text: `项目 ${id} GitLab 未连接` });
  }
  return out.slice(0, 8);
});

async function load() {
  loading.value = true;
  error.value = "";
  trendsError.value = "";
  try {
    const overviewData = await apiGetJson("/api/dashboard/overview", { query: { ai: ai.value ? "1" : "0" } });
    overview.value = {
      count: Number(overviewData?.count || 0),
      avgHealth: overviewData?.avgHealth ?? null,
      projects: Array.isArray(overviewData?.projects) ? overviewData.projects : []
    };
    try {
      const trendsData = await apiGetJson("/api/dashboard/trends", { query: { days: 14 } });
      trends.value = {
        pushScanDaily: Array.isArray(trendsData?.pushScanDaily) ? trendsData.pushScanDaily : [],
        jenkinsDaily: Array.isArray(trendsData?.jenkinsDaily) ? trendsData.jenkinsDaily : []
      };
    } catch (e) {
      trendsError.value = e?.message || String(e);
      trends.value = { pushScanDaily: [], jenkinsDaily: [] };
    }
  } catch (e) {
    error.value = e?.message || String(e);
    overview.value = { count: 0, avgHealth: null, projects: [] };
    trends.value = { pushScanDaily: [], jenkinsDaily: [] };
  } finally {
    loading.value = false;
    renderOverviewCharts();
  }
}

watch(ai, () => load());

onMounted(load);

watch([jenkinsDaily, gitDaily, sonarRiskBars, nexusDaily], () => renderOverviewCharts(), { deep: true });

onBeforeUnmount(() => {
  if (jenkinsRo) jenkinsRo.disconnect();
  if (gitRo) gitRo.disconnect();
  if (sonarRo) sonarRo.disconnect();
  if (nexusRo) nexusRo.disconnect();
  jenkinsChart && jenkinsChart.dispose();
  gitChart && gitChart.dispose();
  sonarChart && sonarChart.dispose();
  nexusChart && nexusChart.dispose();
  jenkinsChart = null;
  gitChart = null;
  sonarChart = null;
  nexusChart = null;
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
}

.hero {
  padding: 14px 14px 12px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(10, 14, 28, 0.55);
  backdrop-filter: blur(10px);
  margin-bottom: 16px;
}

.heroRow {
  margin-bottom: 6px;
}

.health-ai {
  max-width: 420px;
  color: rgba(255, 255, 255, 0.72);
  font-size: 12px;
}

.spark {
  width: 100%;
  height: 88px;
  display: block;
  border-radius: 10px;
  background: rgba(0, 0, 0, 0.18);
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

.mini :deep(.ant-card-body) {
  padding: 10px 12px;
}

.mini :deep(.ant-statistic-title) {
  color: rgba(255, 255, 255, 0.65);
}

.mini :deep(.ant-statistic-content) {
  color: rgba(255, 255, 255, 0.92);
}
</style>
