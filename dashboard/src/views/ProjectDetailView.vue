<template>
  <a-card :bordered="false" style="margin-bottom: 16px">
    <a-space wrap align="center" style="justify-content: space-between; width: 100%">
      <a-space wrap align="center">
        <a-typography-title :level="4" style="margin: 0">项目详情</a-typography-title>
        <ProjectSelector v-model="projectId" />
      </a-space>
      <a-space>
        <a-button size="small" @click="router.push({ name: 'config' })">配置</a-button>
      </a-space>
    </a-space>
  </a-card>

  <a-tabs v-model:activeKey="tab" type="card">
    <a-tab-pane key="overview" tab="概览">
      <DashboardView :project-id="projectId" :refresh-seq="refreshSeq" />
    </a-tab-pane>
    <a-tab-pane key="jenkins" tab="Jenkins">
      <JenkinsView :project-id="projectId" :refresh-seq="refreshSeq" />
    </a-tab-pane>
    <a-tab-pane key="scan" tab="Scan">
      <ScanView :project-id="projectId" :refresh-seq="refreshSeq" />
    </a-tab-pane>
    <a-tab-pane key="gitlab" tab="GitLab">
      <GitLabView :project-id="projectId" :refresh-seq="refreshSeq" />
    </a-tab-pane>
    <a-tab-pane key="nexus" tab="Nexus">
      <NexusView :project-id="projectId" :refresh-seq="refreshSeq" />
    </a-tab-pane>
  </a-tabs>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import ProjectSelector from "../components/ProjectSelector.vue";
import DashboardView from "./DashboardView.vue";
import JenkinsView from "./JenkinsView.vue";
import ScanView from "./ScanView.vue";
import NexusView from "./NexusView.vue";
import GitLabView from "./GitLabView.vue";

const props = defineProps({
  refreshSeq: { type: Number, default: 0 }
});

const route = useRoute();
const router = useRouter();

const projectId = ref(String(route.params.projectId || "default"));
const allowedTabs = new Set(["overview", "jenkins", "scan", "gitlab", "nexus"]);
function normalizeTab(v) {
  const t = String(v || "overview");
  return allowedTabs.has(t) ? t : "overview";
}
const tab = ref(normalizeTab(route.query.tab));

watch(
  () => route.params.projectId,
  (v) => {
    if (v) projectId.value = String(v);
  }
);

watch(
  () => route.query.tab,
  (v) => {
    const next = normalizeTab(v);
    if (tab.value !== next) tab.value = next;
  }
);

watch(projectId, (v) => {
  const next = String(v || "default");
  if (route.params.projectId !== next) router.push({ name: "project", params: { projectId: next }, query: { tab: tab.value } });
});

watch(tab, (v) => {
  const next = normalizeTab(v);
  if (String(route.query.tab || "overview") !== next) router.replace({ query: { ...route.query, tab: next } });
});

const refreshSeq = computed(() => props.refreshSeq);
</script>
