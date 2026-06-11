<template>
  <a-space>
    <a-typography-text type="secondary">项目</a-typography-text>
    <a-select
      style="width: 220px"
      :value="modelValue"
      :options="options"
      :loading="loading"
      placeholder="选择项目"
      @change="(v) => $emit('update:modelValue', v)"
    />
  </a-space>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from "vue";
import { apiGetJson } from "../api";

const props = defineProps({
  modelValue: { type: String, default: "" }
});
defineEmits(["update:modelValue", "loaded"]);

const loading = ref(false);
const projects = ref([]);

const options = computed(() =>
  (projects.value || []).map((p) => ({
    value: p.id,
    label: p.name ? `${p.name} (${p.id})` : p.id
  }))
);

async function load() {
  loading.value = true;
  try {
    const data = await apiGetJson("/api/projects");
    projects.value = Array.isArray(data?.projects) ? data.projects : [];
  } finally {
    loading.value = false;
  }
}

function onProjectsChanged() {
  load();
}

onMounted(() => {
  window.addEventListener("devops-projects-changed", onProjectsChanged);
  load();
});

onUnmounted(() => {
  window.removeEventListener("devops-projects-changed", onProjectsChanged);
});
</script>
