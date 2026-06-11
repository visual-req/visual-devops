<template>
  <a-row :gutter="[16, 16]">
    <a-col :xs="24">
      <a-card :bordered="false">
        <a-space wrap align="center" style="justify-content: space-between; width: 100%">
          <a-space wrap align="center">
            <a-typography-title :level="4" style="margin: 0">配置中心</a-typography-title>
          </a-space>
        </a-space>
      </a-card>
    </a-col>

    <a-col :xs="24" v-if="backendErrorMessage">
      <a-alert type="error" show-icon banner message="后端服务未启动" :description="backendErrorMessage" />
    </a-col>

    <a-col :xs="24" v-if="errorSummary.length">
      <a-alert type="error" show-icon message="存在配置错误">
        <template #description>
          <a-space direction="vertical" size="small" style="width: 100%">
            <a-typography-text v-for="it in errorSummary" :key="it.key" type="secondary">
              {{ it.label }}：{{ it.message }}
            </a-typography-text>
          </a-space>
        </template>
      </a-alert>
    </a-col>

    <a-col :xs="24">
      <a-tabs type="card">
        <a-tab-pane key="llm" tab="大模型">
          <a-card title="大模型配置（llm.json）" :loading="loading.llm">
            <a-form layout="vertical">
              <a-form-item label="供应商">
                <a-input v-model:value="llm.llm.provider" placeholder="例如：openai / azure / deepseek" />
              </a-form-item>
              <a-form-item label="模型">
                <a-input v-model:value="llm.llm.model" placeholder="例如：gpt-4.1 / gpt-4o-mini" />
              </a-form-item>
              <a-form-item label="接口地址">
                <a-input v-model:value="llm.llm.api_base" placeholder="例如：https://api.openai.com/v1" />
              </a-form-item>
              <a-form-item label="密钥环境变量">
                <a-input v-model:value="llm.llm.api_key_env" placeholder="OPENAI_API_KEY" />
              </a-form-item>
              <a-form-item label="密钥值（可选）">
                <a-input-password v-model:value="llm.llm.api_key" placeholder="留空则使用环境变量" />
              </a-form-item>
              <a-space>
                <a-button type="primary" @click="saveLlm" :loading="loading.saveLlm">保存</a-button>
                <a-typography-text type="secondary">{{ llmPath }}</a-typography-text>
              </a-space>
            </a-form>
            <a-alert v-if="errors.llm" type="error" show-icon :message="errors.llm" style="margin-top: 12px" />
          </a-card>
        </a-tab-pane>

        <a-tab-pane key="auth" tab="认证">
          <a-card :bordered="false">
            <a-layout style="background: transparent">
              <a-layout-sider width="180" style="background: transparent">
                <a-menu mode="inline" :selectedKeys="[authActive]" @click="(e) => (authActive = String(e.key))">
                  <a-menu-item key="jenkins">Jenkins</a-menu-item>
                  <a-menu-item key="sonar">Sonar</a-menu-item>
                  <a-menu-item key="nexus">Nexus</a-menu-item>
                  <a-menu-item key="gitlab">GitLab</a-menu-item>
                </a-menu>
              </a-layout-sider>
              <a-layout-content style="padding-left: 16px; background: transparent">
                <a-space wrap style="margin-bottom: 10px">
                  <a-tag color="blue">{{ authActive.toUpperCase() }}</a-tag>
                  <a-typography-text type="secondary">{{ apiMgmt.paths[authActive] }}</a-typography-text>
                  <a-button
                    type="primary"
                    size="small"
                    @click="saveAuth(authActive)"
                    :loading="authActive === 'jenkins' ? loading.saveAuthJenkins : authActive === 'sonar' ? loading.saveAuthSonar : authActive === 'nexus' ? loading.saveAuthNexus : loading.saveAuthGitlab"
                  >
                    保存
                  </a-button>
                </a-space>

                <a-form v-if="authActive === 'jenkins'" layout="vertical">
                  <a-form-item label="Base URL">
                    <a-input v-model:value="auth.jenkins.base_url" placeholder="例如：http://localhost:18080" />
                  </a-form-item>
                  <a-form-item label="Mock Base URL（可选）">
                    <a-input v-model:value="auth.jenkins.mock_base_url" placeholder="例如：http://127.0.0.1:8788/jenkins" />
                  </a-form-item>
                  <a-form-item label="用户名">
                    <a-input v-model:value="auth.jenkins.user" placeholder="jenkins-user" />
                  </a-form-item>
                  <a-form-item label="Token 环境变量">
                    <a-input v-model:value="auth.jenkins.token_env" placeholder="JENKINS_API_TOKEN" />
                  </a-form-item>
                  <a-form-item label="Token 值（可选）">
                    <a-input-password v-model:value="auth.jenkins.token_value" placeholder="留空则使用环境变量" />
                  </a-form-item>
                </a-form>

                <a-form v-else-if="authActive === 'sonar'" layout="vertical">
                  <a-form-item label="Base URL">
                    <a-input v-model:value="auth.sonar.base_url" placeholder="例如：http://localhost:9000" />
                  </a-form-item>
                  <a-form-item label="Mock Base URL（可选）">
                    <a-input v-model:value="auth.sonar.mock_base_url" placeholder="例如：http://127.0.0.1:8788/sonar" />
                  </a-form-item>
                  <a-form-item label="Token 环境变量">
                    <a-input v-model:value="auth.sonar.token_env" placeholder="SONAR_TOKEN" />
                  </a-form-item>
                  <a-form-item label="Token 值（可选）">
                    <a-input-password v-model:value="auth.sonar.token_value" placeholder="留空则使用环境变量" />
                  </a-form-item>
                </a-form>

                <a-form v-else-if="authActive === 'nexus'" layout="vertical">
                  <a-form-item label="Base URL">
                    <a-input v-model:value="auth.nexus.base_url" placeholder="例如：http://localhost:8081" />
                  </a-form-item>
                  <a-form-item label="Mock Base URL（可选）">
                    <a-input v-model:value="auth.nexus.mock_base_url" placeholder="例如：http://127.0.0.1:8788/nexus" />
                  </a-form-item>
                  <a-form-item label="用户名">
                    <a-input v-model:value="auth.nexus.user" placeholder="admin" />
                  </a-form-item>
                  <a-form-item label="密码环境变量">
                    <a-input v-model:value="auth.nexus.password_env" placeholder="NEXUS_PASSWORD" />
                  </a-form-item>
                  <a-form-item label="密码值（可选）">
                    <a-input-password v-model:value="auth.nexus.password_value" placeholder="留空则使用环境变量" />
                  </a-form-item>
                </a-form>

                <a-form v-else layout="vertical">
                  <a-form-item label="Base URL">
                    <a-input v-model:value="auth.gitlab.base_url" placeholder="例如：http://localhost:8929" />
                  </a-form-item>
                  <a-form-item label="Mock Base URL（可选）">
                    <a-input v-model:value="auth.gitlab.mock_base_url" placeholder="例如：http://127.0.0.1:8788/gitlab" />
                  </a-form-item>
                  <a-form-item label="Token 环境变量">
                    <a-input v-model:value="auth.gitlab.token_env" placeholder="GITLAB_TOKEN" />
                  </a-form-item>
                  <a-form-item label="Token 值（可选）">
                    <a-input-password v-model:value="auth.gitlab.token_value" placeholder="留空则使用环境变量" />
                  </a-form-item>
                </a-form>

                <a-alert v-if="authErrors[authActive]" type="error" show-icon :message="authErrors[authActive]" style="margin-top: 12px" />
              </a-layout-content>
            </a-layout>
          </a-card>
        </a-tab-pane>

        <a-tab-pane key="apiMgmt" tab="API管理">
          <a-card title="全局 API 配置（work/config/apis）" :loading="loading.apiMgmt">
            <a-space wrap style="margin-bottom: 12px">
              <a-typography-text type="secondary">{{ apiMgmt.dir }}</a-typography-text>
            </a-space>
            <a-layout style="background: transparent">
              <a-layout-sider width="180" style="background: transparent">
                <a-menu mode="inline" :selectedKeys="[apiActive]" @click="(e) => (apiActive = String(e.key))">
                  <a-menu-item key="jenkins">Jenkins</a-menu-item>
                  <a-menu-item key="sonar">Sonar</a-menu-item>
                  <a-menu-item key="nexus">Nexus</a-menu-item>
                  <a-menu-item key="gitlab">GitLab</a-menu-item>
                </a-menu>
              </a-layout-sider>
              <a-layout-content style="padding-left: 16px; background: transparent">
                <a-space wrap style="margin-bottom: 10px">
                  <a-tag color="blue">{{ apiActive.toUpperCase() }}</a-tag>
                  <a-typography-text type="secondary">{{ apiMgmt.paths[apiActive] }}</a-typography-text>
                  <a-button
                    type="primary"
                    size="small"
                    @click="saveApi(apiActive)"
                    :loading="apiActive === 'jenkins' ? loading.saveApiJenkins : apiActive === 'sonar' ? loading.saveApiSonar : apiActive === 'nexus' ? loading.saveApiNexus : loading.saveApiGitlab"
                  >
                    保存
                  </a-button>
                </a-space>

                <a-space wrap style="margin-bottom: 8px">
                  <a-typography-text type="secondary">API 列表（HTTP 级别：method + path + query/body）</a-typography-text>
                  <a-button size="small" @click="addEndpoint">新增 API</a-button>
                </a-space>

                <a-table size="small" :columns="endpointColumns" :data-source="apiEndpoints" rowKey="id" :pagination="false">
                  <template #bodyCell="{ column, record }">
                    <template v-if="column.key === 'name'">
                      <a-input :value="record.name" @change="(e) => updateEndpoint(record.id, 'name', String(e?.target?.value || ''))" />
                    </template>
                    <template v-else-if="column.key === 'method'">
                      <a-select
                        :value="record.method"
                        :options="methodOptions"
                        style="width: 110px"
                        @change="(v) => updateEndpoint(record.id, 'method', String(v || 'GET'))"
                      />
                    </template>
                    <template v-else-if="column.key === 'path'">
                      <a-input :value="record.path" @change="(e) => updateEndpoint(record.id, 'path', String(e?.target?.value || ''))" />
                    </template>
                    <template v-else-if="column.key === 'query'">
                      <a-input :value="record.query" @change="(e) => updateEndpoint(record.id, 'query', String(e?.target?.value || ''))" />
                    </template>
                    <template v-else-if="column.key === 'actions'">
                      <a-button size="small" danger @click="removeEndpoint(record.id)">删除</a-button>
                    </template>
                  </template>
                </a-table>

                <a-alert v-if="apiErrors[apiActive]" type="error" show-icon :message="apiErrors[apiActive]" style="margin-top: 12px" />
              </a-layout-content>
            </a-layout>
          </a-card>
        </a-tab-pane>
      </a-tabs>
    </a-col>
  </a-row>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import { apiGetJson } from "../api";

const props = defineProps({
  refreshSeq: { type: Number, default: 0 }
});

const llmPath = ref("");

const loading = reactive({
  all: false,
  llm: false,
  apiMgmt: false,
  saveLlm: false,
  saveAuthJenkins: false,
  saveAuthSonar: false,
  saveAuthNexus: false,
  saveAuthGitlab: false,
  saveApiJenkins: false,
  saveApiSonar: false,
  saveApiNexus: false,
  saveApiGitlab: false
});

const errors = reactive({ llm: "" });
const apiErrors = reactive({ jenkins: "", sonar: "", nexus: "", gitlab: "" });
const authErrors = reactive({ jenkins: "", sonar: "", nexus: "", gitlab: "" });

const llm = reactive({ llm: { provider: "", model: "", api_base: "", api_key_env: "OPENAI_API_KEY", api_key: "" } });

const apiMgmt = reactive({
  dir: "",
  paths: { jenkins: "", sonar: "", nexus: "", gitlab: "" }
});

const apiActive = ref("jenkins");
const apiCfg = reactive({ jenkins: {}, sonar: {}, nexus: {}, gitlab: {} });
const authActive = ref("jenkins");

const auth = reactive({
  jenkins: { base_url: "", mock_base_url: "", user: "", token_env: "JENKINS_API_TOKEN", token_value: "" },
  sonar: { base_url: "", mock_base_url: "", token_env: "SONAR_TOKEN", token_value: "" },
  nexus: { base_url: "", mock_base_url: "", user: "", password_env: "NEXUS_PASSWORD", password_value: "" },
  gitlab: { base_url: "", mock_base_url: "", token_env: "GITLAB_TOKEN", token_value: "" }
});

const errorSummary = computed(() => {
  const out = [];
  for (const k of Object.keys(errors)) {
    const msg = String(errors[k] || "");
    if (msg) out.push({ key: `cfg:${k}`, label: k.toUpperCase(), message: msg });
  }
  for (const k of Object.keys(authErrors)) {
    const msg = String(authErrors[k] || "");
    if (msg) out.push({ key: `auth:${k}`, label: `AUTH(${k.toUpperCase()})`, message: msg });
  }
  for (const k of Object.keys(apiErrors)) {
    const msg = String(apiErrors[k] || "");
    if (msg) out.push({ key: `api:${k}`, label: `API(${k.toUpperCase()})`, message: msg });
  }
  return out;
});

const backendErrorMessage = computed(() => {
  const msgs = [];
  for (const k of Object.keys(errors)) msgs.push(String(errors[k] || "").trim());
  for (const k of Object.keys(authErrors)) msgs.push(String(authErrors[k] || "").trim());
  for (const k of Object.keys(apiErrors)) msgs.push(String(apiErrors[k] || "").trim());
  const m = msgs.find((x) => x && (x === "Failed to fetch" || x.includes("NetworkError") || x.includes("fetch")));
  if (!m) return "";
  return "无法连接后端接口，请先启动后端服务（/api），再刷新此页面。";
});

const methodOptions = [
  { label: "GET", value: "GET" },
  { label: "POST", value: "POST" },
  { label: "PUT", value: "PUT" },
  { label: "DELETE", value: "DELETE" }
];

const endpointColumns = [
  { title: "Name", key: "name", width: 180 },
  { title: "Method", key: "method", width: 120 },
  { title: "Path", key: "path" },
  { title: "Query（可选）", key: "query", width: 220 },
  { title: "操作", key: "actions", width: 90 }
];

const apiEndpoints = computed(() => {
  const key = String(apiActive.value || "jenkins");
  const cfg = apiCfg[key] && typeof apiCfg[key] === "object" ? apiCfg[key] : {};
  const eps = Array.isArray(cfg.endpoints) ? cfg.endpoints : [];
  return eps.map((e, idx) => ({
    id: String(e?.id || e?.name || idx),
    name: String(e?.name || ""),
    method: String(e?.method || "GET").toUpperCase(),
    path: String(e?.path || ""),
    query: String(e?.query || "")
  }));
});

function ensureApiShape(sys) {
  if (!apiCfg[sys] || typeof apiCfg[sys] !== "object") apiCfg[sys] = {};
  if (apiCfg[sys].provider !== undefined) delete apiCfg[sys].provider;
  if (!apiCfg[sys].base_url) apiCfg[sys].base_url = "";
  if (!apiCfg[sys].mock || typeof apiCfg[sys].mock !== "object") apiCfg[sys].mock = {};
  if (!apiCfg[sys].mock.base_url) apiCfg[sys].mock.base_url = "";
  if (!Array.isArray(apiCfg[sys].endpoints)) apiCfg[sys].endpoints = [];
  apiCfg[sys].endpoints = (apiCfg[sys].endpoints || []).map((e, idx) => {
    const obj = e && typeof e === "object" ? { ...e } : {};
    if (!obj.id) obj.id = String(idx);
    if (!obj.method) obj.method = "GET";
    if (!obj.path) obj.path = "";
    if (!obj.name) obj.name = "";
    if (!obj.query) obj.query = "";
    return obj;
  });
}

function addEndpoint() {
  const sys = String(apiActive.value || "");
  ensureApiShape(sys);
  apiCfg[sys].endpoints.push({ id: String(Date.now()), name: "", method: "GET", path: "", query: "" });
}

function updateEndpoint(id, field, value) {
  const sys = String(apiActive.value || "");
  ensureApiShape(sys);
  const eps = apiCfg[sys].endpoints;
  const idx = eps.findIndex((x) => String(x?.id || x?.name || "") === String(id));
  if (idx < 0) return;
  eps[idx] = { ...(eps[idx] || {}), [field]: value };
  apiCfg[sys].endpoints = eps;
}

function removeEndpoint(id) {
  const sys = String(apiActive.value || "");
  ensureApiShape(sys);
  apiCfg[sys].endpoints = (apiCfg[sys].endpoints || []).filter((x) => String(x?.id || x?.name || "") !== String(id));
}

function applyAuthFromConfigs() {
  const j = apiCfg.jenkins || {};
  const ja = j.auth && typeof j.auth === "object" ? j.auth : {};
  auth.jenkins.base_url = String(j.base_url || "");
  auth.jenkins.mock_base_url = String((j.mock && typeof j.mock === "object" ? j.mock.base_url : "") || "");
  auth.jenkins.user = String(ja.user || ja.username || "");
  auth.jenkins.token_env = String(ja.token_env || ja.secret_env || "JENKINS_API_TOKEN");
  auth.jenkins.token_value = String(ja.token_value || ja.secret || "");

  const s = apiCfg.sonar || {};
  auth.sonar.base_url = String(s.base_url || "");
  auth.sonar.mock_base_url = String((s.mock && typeof s.mock === "object" ? s.mock.base_url : "") || "");
  auth.sonar.token_env = String(s.token_env || "SONAR_TOKEN");
  auth.sonar.token_value = String(s.token_value || "");

  const n = apiCfg.nexus || {};
  const na = n.auth && typeof n.auth === "object" ? n.auth : {};
  auth.nexus.base_url = String(n.base_url || "");
  auth.nexus.mock_base_url = String((n.mock && typeof n.mock === "object" ? n.mock.base_url : "") || "");
  auth.nexus.user = String(na.user || "");
  auth.nexus.password_env = String(na.password_env || "NEXUS_PASSWORD");
  auth.nexus.password_value = String(na.password_value || "");

  const g = apiCfg.gitlab || {};
  auth.gitlab.base_url = String(g.base_url || "");
  auth.gitlab.mock_base_url = String((g.mock && typeof g.mock === "object" ? g.mock.base_url : "") || "");
  auth.gitlab.token_env = String(g.token_env || "GITLAB_TOKEN");
  auth.gitlab.token_value = String(g.token_value || "");
}


function assignObj(target, src) {
  if (!src || typeof src !== "object") return;
  for (const [k, v] of Object.entries(src)) target[k] = v;
}

async function loadLlm() {
  loading.llm = true;
  errors.llm = "";
  try {
    const data = await apiGetJson("/api/config/llm");
    llmPath.value = String(data?.path || "");
    assignObj(llm, data?.config || {});
    if (!llm.llm) llm.llm = { provider: "", model: "", api_base: "", api_key_env: "OPENAI_API_KEY", api_key: "" };
    if (llm.llm.api_key === undefined) llm.llm.api_key = "";
  } catch (e) {
    errors.llm = e?.message || String(e);
  } finally {
    loading.llm = false;
  }
}

async function loadApis() {
  loading.apiMgmt = true;
  for (const k of Object.keys(apiErrors)) apiErrors[k] = "";
  try {
    const data = await apiGetJson("/api/config/apis");
    apiMgmt.dir = String(data?.dir || "");
    apiMgmt.paths = data?.paths || apiMgmt.paths;
    const cfgs = data?.configs || {};
    for (const sys of ["jenkins", "sonar", "nexus", "gitlab"]) apiCfg[sys] = cfgs?.[sys] || {};
    for (const sys of ["jenkins", "sonar", "nexus", "gitlab"]) ensureApiShape(sys);
    applyAuthFromConfigs();
  } catch (e) {
    const msg = e?.message || String(e);
    for (const k of Object.keys(apiErrors)) apiErrors[k] = msg;
  } finally {
    loading.apiMgmt = false;
  }
}

async function saveApi(system) {
  const key =
    system === "jenkins"
      ? "saveApiJenkins"
      : system === "sonar"
        ? "saveApiSonar"
        : system === "nexus"
          ? "saveApiNexus"
          : "saveApiGitlab";
  loading[key] = true;
  apiErrors[system] = "";
  try {
    const payload = JSON.parse(JSON.stringify(apiCfg[system] || {}));
    if (payload && typeof payload === "object" && payload.provider !== undefined) delete payload.provider;
    await fetch(new URL(`/api/config/apis/${encodeURIComponent(system)}`, window.location.origin).toString(), {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload)
    });
    await loadApis();
  } catch (e) {
    apiErrors[system] = e?.message || String(e);
  } finally {
    loading[key] = false;
  }
}

async function saveAuth(system) {
  const key = system;
  const savingKey =
    system === "jenkins"
      ? "saveAuthJenkins"
      : system === "sonar"
        ? "saveAuthSonar"
        : system === "nexus"
          ? "saveAuthNexus"
          : "saveAuthGitlab";
  loading[savingKey] = true;
  authErrors[key] = "";
  try {
    const cfg = apiCfg[system] && typeof apiCfg[system] === "object" ? apiCfg[system] : {};
    const next = { ...(cfg || {}) };
    next.base_url = String((auth[system] && auth[system].base_url) || "").trim();
    if (!next.mock || typeof next.mock !== "object") next.mock = {};
    next.mock.base_url = String((auth[system] && auth[system].mock_base_url) || "").trim();
    if (system === "jenkins") {
      const authCfg = next.auth && typeof next.auth === "object" ? next.auth : {};
      next.auth = {
        ...authCfg,
        type: String(authCfg.type || "credential"),
        credential_type: String(authCfg.credential_type || "user_api_token"),
        user: String(auth.jenkins.user || "").trim(),
        username: String(auth.jenkins.user || "").trim(),
        token_env: String(auth.jenkins.token_env || "").trim(),
        secret_env: String(auth.jenkins.token_env || "").trim(),
        token_value: String(auth.jenkins.token_value || ""),
        secret: String(auth.jenkins.token_value || "")
      };
    }
    if (system === "sonar") {
      next.token_env = String(auth.sonar.token_env || "").trim();
      next.token_value = String(auth.sonar.token_value || "");
    }
    if (system === "nexus") {
      const authCfg = next.auth && typeof next.auth === "object" ? next.auth : {};
      next.auth = {
        ...authCfg,
        user: String(auth.nexus.user || "").trim(),
        password_env: String(auth.nexus.password_env || "").trim(),
        password_value: String(auth.nexus.password_value || "")
      };
    }
    if (system === "gitlab") {
      next.token_env = String(auth.gitlab.token_env || "").trim();
      next.token_value = String(auth.gitlab.token_value || "");
    }
    await fetch(new URL(`/api/config/apis/${encodeURIComponent(system)}`, window.location.origin).toString(), {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(next)
    });
    await loadApis();
  } catch (e) {
    authErrors[key] = e?.message || String(e);
  } finally {
    loading[savingKey] = false;
  }
}

async function saveLlm() {
  loading.saveLlm = true;
  errors.llm = "";
  try {
    await fetch(new URL("/api/config/llm", window.location.origin).toString(), {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(llm)
    });
    await loadLlm();
  } catch (e) {
    errors.llm = e?.message || String(e);
  } finally {
    loading.saveLlm = false;
  }
}

async function loadAll() {
  loading.all = true;
  try {
    await Promise.all([loadLlm(), loadApis()]);
  } finally {
    loading.all = false;
  }
}

watch(
  () => props.refreshSeq,
  () => loadAll()
);

onMounted(async () => {
  await loadAll();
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
