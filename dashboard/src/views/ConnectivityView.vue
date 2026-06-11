<template>
  <a-card :bordered="false">
    <a-space wrap align="center" style="justify-content: space-between; width: 100%">
      <a-space wrap align="center">
        <a-typography-title :level="4" style="margin: 0">连通性测试</a-typography-title>
        <a-tag color="blue">按登录信息</a-tag>
      </a-space>
      <a-space wrap>
        <a-button type="primary" @click="runAll" :loading="loading.all">开始测试</a-button>
      </a-space>
    </a-space>
  </a-card>

  <a-card style="margin-top: 16px">
    <a-alert
      v-if="result"
      :type="result.ok ? 'success' : 'error'"
      show-icon
      :message="result.ok ? '全部通过' : '存在失败项'"
      style="margin-bottom: 12px"
    />

    <a-collapse v-model:activeKey="activeKey" accordion>
      <a-collapse-panel key="llm" :header="panelTitle('大模型', sys('llm')?.ok)">
        <a-descriptions bordered size="small" :column="1">
          <a-descriptions-item label="API Base">{{ sys('llm')?.config?.api_base || "-" }}</a-descriptions-item>
          <a-descriptions-item label="Model">{{ sys('llm')?.config?.model || "-" }}</a-descriptions-item>
          <a-descriptions-item label="API Key Env">{{ sys('llm')?.config?.api_key_env || "-" }}</a-descriptions-item>
        </a-descriptions>
        <pre class="pre" style="margin-top: 12px">{{ jsonText(sys('llm')?.detail) }}</pre>
      </a-collapse-panel>

      <a-collapse-panel key="jenkins" :header="panelTitle('Jenkins', sys('jenkins')?.ok)">
        <a-descriptions bordered size="small" :column="1">
          <a-descriptions-item label="Base URL">{{ sys('jenkins')?.config?.base_url || "-" }}</a-descriptions-item>
        </a-descriptions>
        <pre class="pre" style="margin-top: 12px">{{ jsonText(sys('jenkins')?.detail) }}</pre>
      </a-collapse-panel>

      <a-collapse-panel key="sonar" :header="panelTitle('Sonar', sys('sonar')?.ok)">
        <a-descriptions bordered size="small" :column="1">
          <a-descriptions-item label="Enabled">{{ String(Boolean(sys('sonar')?.config?.enabled)) }}</a-descriptions-item>
          <a-descriptions-item label="Base URL">{{ sys('sonar')?.config?.base_url || "-" }}</a-descriptions-item>
        </a-descriptions>
        <pre class="pre" style="margin-top: 12px">{{ jsonText(sys('sonar')?.detail) }}</pre>
      </a-collapse-panel>

      <a-collapse-panel key="nexus" :header="panelTitle('Nexus', sys('nexus')?.ok)">
        <a-descriptions bordered size="small" :column="1">
          <a-descriptions-item label="Base URL">{{ sys('nexus')?.config?.base_url || "-" }}</a-descriptions-item>
        </a-descriptions>
        <pre class="pre" style="margin-top: 12px">{{ jsonText(sys('nexus')?.detail) }}</pre>
      </a-collapse-panel>

      <a-collapse-panel key="gitlab" :header="panelTitle('GitLab', sys('gitlab')?.ok)">
        <a-descriptions bordered size="small" :column="1">
          <a-descriptions-item label="Base URL">{{ sys('gitlab')?.config?.base_url || "-" }}</a-descriptions-item>
        </a-descriptions>
        <pre class="pre" style="margin-top: 12px">{{ jsonText(sys('gitlab')?.detail) }}</pre>
      </a-collapse-panel>
    </a-collapse>

    <a-alert v-if="error" type="error" show-icon :message="error" style="margin-top: 12px" />
  </a-card>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import { apiPostJson } from "../api";

const loading = reactive({ all: false });
const error = ref("");
const result = ref(null);
const activeKey = ref("");

function jsonText(v) {
  if (!v) return "";
  try {
    return JSON.stringify(v, null, 2);
  } catch {
    return String(v);
  }
}

function panelTitle(label, ok) {
  const flag = ok === true ? "（通过）" : ok === false ? "（失败）" : "（未知）";
  return `${label}${flag}`;
}

function sys(name) {
  const raw = result.value?.raw || null;
  return raw ? raw[name] : null;
}

function summarize(data) {
  const ok = Boolean(data?.llm?.ok && data?.jenkins?.ok && data?.sonar?.ok && data?.nexus?.ok && data?.gitlab?.ok);
  const msg = ok ? "全部通过" : "存在失败项";
  return { ok, message: msg };
}

async function runAll() {
  loading.all = true;
  error.value = "";
  try {
    const data = await apiPostJson("/api/connectivity/test", {}, {});
    const s = summarize(data);
    result.value = { ...s, raw: data };
    if (!activeKey.value) activeKey.value = "llm";
  } catch (e) {
    error.value = e?.message || String(e);
    result.value = null;
  } finally {
    loading.all = false;
  }
}

onMounted(async () => {
  await runAll();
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
  max-height: 70vh;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}
</style>
