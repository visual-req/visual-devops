<template>
  <a-config-provider :theme="{ token: { colorPrimary: '#1677ff' } }">
    <a-layout style="min-height: 100vh">
      <a-layout-header class="header">
        <div class="brand" @click="go('dashboard')">
          <span class="brand-logo" aria-hidden="true">
            <svg viewBox="0 0 64 64" role="img" focusable="false">
              <circle cx="32" cy="32" r="30" fill="#1677ff" />
              <path d="M20 24h14a10 10 0 010 20H20z" fill="#fff" />
              <path d="M20 24v28" stroke="#fff" stroke-width="6" stroke-linecap="round" />
            </svg>
          </span>
          <span>智慧DevOps平台</span>
        </div>
        <a-menu
          mode="horizontal"
          theme="dark"
          :selectedKeys="[activeKey]"
          class="menu"
          @click="(e) => go(String(e.key))"
        >
          <a-menu-item key="dashboard">总览</a-menu-item>
          <a-menu-item key="connectivity">连通性</a-menu-item>
          <a-menu-item key="projects">项目</a-menu-item>
          <a-menu-item key="config">配置</a-menu-item>
        </a-menu>
      </a-layout-header>

      <a-layout-content style="padding: 16px">
        <router-view v-slot="{ Component }">
          <component :is="Component" :refresh-seq="refreshSeq" />
        </router-view>
      </a-layout-content>
    </a-layout>
  </a-config-provider>
</template>

<script setup>
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";

defineProps({
  refreshSeq: { type: Number, default: 0 }
});

const route = useRoute();
const router = useRouter();

const activeKey = computed(() => {
  const name = String(route.name || "dashboard");
  if (name === "project") return "projects";
  return name;
});

function go(name) {
  if (name === "dashboard") router.push({ name: "dashboard" });
  else if (name === "connectivity") router.push({ name: "connectivity" });
  else if (name === "projects") router.push({ name: "projects" });
  else if (name === "config") router.push({ name: "config" });
}
</script>

<style scoped>
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-weight: 800;
  color: rgba(255, 255, 255, 0.92);
  cursor: pointer;
}

.brand-logo {
  width: 22px;
  height: 22px;
  display: inline-flex;
}

.brand-logo svg {
  width: 100%;
  height: 100%;
}

.menu {
  flex: 1;
  min-width: 520px;
}
</style>
