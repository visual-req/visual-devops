import DashboardHome from "./views/DashboardHome.vue";
import ProjectsListView from "./views/ProjectsListView.vue";
import ProjectDetailView from "./views/ProjectDetailView.vue";
import ConfigView from "./views/ConfigView.vue";
import ConnectivityView from "./views/ConnectivityView.vue";

export const routes = [
  { path: "/", redirect: "/dashboard" },
  { path: "/dashboard", name: "dashboard", component: DashboardHome },
  { path: "/connectivity", name: "connectivity", component: ConnectivityView },
  { path: "/projects", name: "projects", component: ProjectsListView },
  { path: "/projects/:projectId", name: "project", component: ProjectDetailView },
  { path: "/config", name: "config", component: ConfigView },
  { path: "/:projectId/:rest(.*)", redirect: (to) => `/projects/${encodeURIComponent(String(to.params.projectId || "default"))}` }
];
