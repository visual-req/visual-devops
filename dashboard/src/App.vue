<template>
  <TopLayout :refresh-seq="refreshSeq" />
</template>

<script setup>
import { ref } from "vue";
import TopLayout from "./components/TopLayout.vue";

const refreshSeq = ref(0);
</script>
