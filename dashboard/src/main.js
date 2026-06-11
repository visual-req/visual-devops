import { createApp } from "vue";
import Antd from "ant-design-vue";
import "ant-design-vue/dist/reset.css";
import { createRouter, createWebHistory } from "vue-router";
import App from "./App.vue";
import { routes } from "./routes";

const router = createRouter({
  history: createWebHistory(),
  routes
});

createApp(App).use(Antd).use(router).mount("#app");
