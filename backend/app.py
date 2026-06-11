import base64
import datetime
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from flask import Flask, Response, jsonify, request

try:
    import yaml
except Exception as e:  # noqa: BLE001
    yaml = None
    _yaml_import_error = e


REPO_ROOT = Path(__file__).resolve().parents[1]
WORK_DIR = REPO_ROOT / "work"
AUDIT_DIR = WORK_DIR / "audit"
PROJECTS_PATH = WORK_DIR / "projects.json"
PROJECTS_DIR = WORK_DIR / "projects"
LLM_JSON_PATH = WORK_DIR / "llm.json"
LLM_YAML_PATH = WORK_DIR / "config.yaml"
CONFIG_DIR = WORK_DIR / "config"
APIS_DIR = CONFIG_DIR / "apis"
PORT = int(os.environ.get("PORT", "8787"))


def _default_llm_payload() -> dict:
    return {"llm": {"provider": "", "model": "", "api_base": "", "api_key_env": "OPENAI_API_KEY", "api_key": ""}}


def _load_json(path: Path, default: object) -> object:
    if not path.exists():
        return default
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return default
    return json.loads(text)


def _save_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_yaml(path: Path) -> dict:
    if yaml is None:
        raise RuntimeError(f"PyYAML is required: {_yaml_import_error}")
    if not path.exists():
        return {}
    content = path.read_text(encoding="utf-8")
    parsed = yaml.safe_load(content) or {}
    if not isinstance(parsed, dict):
        raise ValueError("config.yaml must be a mapping")
    return parsed


def _save_yaml(path: Path, payload: dict) -> None:
    if yaml is None:
        raise RuntimeError(f"PyYAML is required: {_yaml_import_error}")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(payload or {}, sort_keys=False, allow_unicode=True)
    path.write_text(text, encoding="utf-8")


def _merge_cfg(base: object, override: object) -> object:
    if isinstance(base, dict) and isinstance(override, dict):
        out: dict[str, object] = {}
        keys = set(base.keys()) | set(override.keys())
        for k in keys:
            if k in base and k in override:
                out[k] = _merge_cfg(base.get(k), override.get(k))
            elif k in override:
                out[k] = override.get(k)
            else:
                out[k] = base.get(k)
        return out
    if isinstance(base, list) and isinstance(override, list):
        return override if override else base
    if override is None:
        return base
    if isinstance(override, str) and override.strip() == "" and isinstance(base, str) and base.strip():
        return base
    return override


def _global_api_path(system: str) -> Path:
    sys = str(system or "").strip().lower()
    if sys not in {"jenkins", "sonar", "nexus", "gitlab"}:
        raise ValueError("Invalid system")
    return APIS_DIR / f"{sys}.json"


def _ensure_global_api_defaults() -> None:
    APIS_DIR.mkdir(parents=True, exist_ok=True)
    defaults: dict[str, dict] = {
        "jenkins": {
            "base_url": "",
            "build_endpoint": "buildWithParameters",
            "auth": {
                "type": "credential",
                "credential_type": "user_api_token",
                "credential_id": "",
                "user": "",
                "username": "",
                "username_env": "",
                "token_env": "JENKINS_API_TOKEN",
                "token_value": "",
                "secret": "",
                "secret_env": "",
            },
            "wait_for_completion": True,
            "poll_interval_seconds": 1,
            "timeout_seconds": 30,
            "parameters": {"GIT_BRANCH": "main", "SCAN_PROFILE": "default", "QUALITY_GATE": "fail"},
            "endpoints": [
                {"id": "root", "name": "get_root", "method": "GET", "path": "/api/json", "query": "depth=1"},
                {"id": "listJobs", "name": "list_jobs", "method": "GET", "path": "/api/json", "query": "tree=jobs[name,url,color]"},
                {"id": "listViews", "name": "list_views", "method": "GET", "path": "/api/json", "query": "tree=views[name,url]"},
                {"id": "queue", "name": "get_queue", "method": "GET", "path": "/queue/api/json", "query": "depth=1"},
                {"id": "listNodes", "name": "list_nodes", "method": "GET", "path": "/computer/api/json", "query": "depth=1"},
                {"id": "listPlugins", "name": "list_plugins", "method": "GET", "path": "/pluginManager/api/json", "query": "depth=1"},
                {"id": "job", "name": "get_job", "method": "GET", "path": "/{job_path}/api/json", "query": "depth=2"},
                {"id": "lastBuild", "name": "get_last_build", "method": "GET", "path": "/{job_path}/lastBuild/api/json", "query": "depth=2"},
                {"id": "lastSuccessfulBuild", "name": "get_last_successful_build", "method": "GET", "path": "/{job_path}/lastSuccessfulBuild/api/json", "query": "depth=2"},
                {"id": "lastFailedBuild", "name": "get_last_failed_build", "method": "GET", "path": "/{job_path}/lastFailedBuild/api/json", "query": "depth=2"},
                {"id": "trigger", "name": "trigger", "method": "POST", "path": "/{job_path}/{build_endpoint}"},
                {"id": "queueItem", "name": "get_queue_item", "method": "GET", "path": "/queue/item/{queue_id}/api/json"},
                {"id": "build", "name": "get_build", "method": "GET", "path": "/{job_path}/{build_number}/api/json", "query": "depth=3"},
                {"id": "consoleText", "name": "get_console_text", "method": "GET", "path": "/{job_path}/{build_number}/consoleText"},
                {"id": "testReport", "name": "get_test_report", "method": "GET", "path": "/{job_path}/{build_number}/testReport/api/json"},
                {"id": "artifacts", "name": "get_artifacts", "method": "GET", "path": "/{job_path}/{build_number}/api/json", "query": "tree=artifacts[fileName,relativePath],result,url,number,timestamp,duration"},
                {"id": "wfapiDescribe", "name": "get_wfapi_describe", "method": "GET", "path": "/{job_path}/{build_number}/wfapi/describe"},
                {"id": "wfapiStages", "name": "get_wfapi_stages", "method": "GET", "path": "/{job_path}/{build_number}/wfapi/describe"},
                {"id": "wfapiNodes", "name": "get_wfapi_nodes", "method": "GET", "path": "/{job_path}/{build_number}/wfapi/nodes"},
                {"id": "wfapiChangesets", "name": "get_wfapi_changesets", "method": "GET", "path": "/{job_path}/{build_number}/wfapi/changesets"},
                {"id": "wfapiLogs", "name": "get_wfapi_logs", "method": "GET", "path": "/{job_path}/{build_number}/wfapi/log"},
            ],
            "mock": {"base_url": "http://127.0.0.1:8788/jenkins", "auth": {"user": "mock-user", "token_value": "mock-token"}},
        },
        "sonar": {
            "enabled": True,
            "base_url": "",
            "token_env": "SONAR_TOKEN",
            "metrics": [
                "bugs",
                "vulnerabilities",
                "code_smells",
                "coverage",
                "duplicated_lines_density",
                "security_rating",
                "reliability_rating",
                "sqale_rating",
            ],
            "endpoints": [
                {"id": "systemStatus", "name": "systemStatus", "method": "GET", "path": "/api/system/status"},
                {"id": "serverVersion", "name": "serverVersion", "method": "GET", "path": "/api/server/version"},
                {"id": "projectsSearch", "name": "projectsSearch", "method": "GET", "path": "/api/projects/search", "query": "ps=100&p=1"},
                {"id": "project", "name": "project", "method": "GET", "path": "/api/components/show", "query": "component={project_key}"},
                {"id": "projectBranches", "name": "projectBranches", "method": "GET", "path": "/api/project_branches/list", "query": "project={project_key}"},
                {"id": "qualityGate", "name": "qualityGate", "method": "GET", "path": "/api/qualitygates/project_status", "query": "projectKey={project_key}"},
                {"id": "qualityGates", "name": "qualityGates", "method": "GET", "path": "/api/qualitygates/list"},
                {"id": "qualityProfiles", "name": "qualityProfiles", "method": "GET", "path": "/api/qualityprofiles/search", "query": "project={project_key}"},
                {"id": "measures", "name": "measures", "method": "GET", "path": "/api/measures/component", "query": "component={project_key}&metricKeys={metrics_csv}"},
                {"id": "measureHistory", "name": "measureHistory", "method": "GET", "path": "/api/measures/search_history", "query": "component={project_key}&metrics={metric_key}&ps=100"},
                {"id": "issues", "name": "issues", "method": "GET", "path": "/api/issues/search", "query": "componentKeys={project_key}&ps=100&p=1&s=FILE_LINE&resolved=false"},
                {"id": "hotspots", "name": "hotspots", "method": "GET", "path": "/api/hotspots/search", "query": "projectKey={project_key}&ps=100&p=1"},
                {"id": "ceComponent", "name": "ceComponent", "method": "GET", "path": "/api/ce/component", "query": "component={project_key}"},
                {"id": "newCodePeriods", "name": "newCodePeriods", "method": "GET", "path": "/api/new_code_periods/show", "query": "project={project_key}"},
                {"id": "metricsCatalog", "name": "metricsCatalog", "method": "GET", "path": "/api/metrics/search", "query": "ps=500&p=1"},
            ],
            "mock": {"base_url": "http://127.0.0.1:8788/sonar", "token_value": "mock-token"},
        },
        "nexus": {
            "base_url": "",
            "auth": {"user": "", "password_env": "NEXUS_PASSWORD"},
            "endpoints": [
                {"id": "status", "name": "status", "method": "GET", "path": "/service/rest/v1/status"},
                {"id": "statusWritable", "name": "statusWritable", "method": "GET", "path": "/service/rest/v1/status/writable"},
                {"id": "repositories", "name": "repositories", "method": "GET", "path": "/service/rest/v1/repositories"},
                {"id": "repository", "name": "repository", "method": "GET", "path": "/service/rest/v1/repositories/{repository_name}"},
                {"id": "components", "name": "components", "method": "GET", "path": "/service/rest/v1/components", "query": "repository={repository_name}"},
                {"id": "assets", "name": "assets", "method": "GET", "path": "/service/rest/v1/assets", "query": "repository={repository_name}"},
                {"id": "search", "name": "search", "method": "GET", "path": "/service/rest/v1/search"},
                {"id": "searchAssets", "name": "searchAssets", "method": "GET", "path": "/service/rest/v1/search/assets", "query": "repository={repository_name}"},
                {"id": "searchAssetsDownload", "name": "searchAssetsDownload", "method": "GET", "path": "/service/rest/v1/search/assets/download", "query": "repository={repository_name}&group={group}&name={name}&version={version}"},
                {"id": "searchByCoordinate", "name": "searchByCoordinate", "method": "GET", "path": "/service/rest/v1/search", "query": "repository={repository_name}&group={group}&name={name}&version={version}"},
                {"id": "searchBySha1", "name": "searchBySha1", "method": "GET", "path": "/service/rest/v1/search", "query": "sha1={sha1}"},
                {"id": "searchByMd5", "name": "searchByMd5", "method": "GET", "path": "/service/rest/v1/search", "query": "md5={md5}"},
                {"id": "tags", "name": "tags", "method": "GET", "path": "/service/rest/v1/tags"},
                {"id": "blobstores", "name": "blobstores", "method": "GET", "path": "/service/rest/v1/blobstores"},
                {"id": "tasks", "name": "tasks", "method": "GET", "path": "/service/rest/v1/tasks"},
                {"id": "task", "name": "task", "method": "GET", "path": "/service/rest/v1/tasks/{task_id}"},
                {"id": "formatsUploadSpec", "name": "formatsUploadSpec", "method": "GET", "path": "/service/rest/v1/formats/upload-specifications"},
                {"id": "licenseStatus", "name": "licenseStatus", "method": "GET", "path": "/service/rest/v1/system/license"},
                {"id": "readOnlyFreeze", "name": "readOnlyFreeze", "method": "GET", "path": "/service/rest/v1/read-only/freeze"},
                {"id": "readOnlyForceRelease", "name": "readOnlyForceRelease", "method": "GET", "path": "/service/rest/v1/read-only/force-release"},
                {"id": "securityRealms", "name": "securityRealms", "method": "GET", "path": "/service/rest/v1/security/realms/active"},
                {"id": "users", "name": "users", "method": "GET", "path": "/service/rest/v1/security/users"},
                {"id": "privileges", "name": "privileges", "method": "GET", "path": "/service/rest/v1/security/privileges"},
                {"id": "roles", "name": "roles", "method": "GET", "path": "/service/rest/v1/security/roles"},
            ],
            "mock": {"base_url": "http://127.0.0.1:8788/nexus"},
        },
        "gitlab": {
            "base_url": "",
            "token_env": "GITLAB_TOKEN",
            "token_value": "",
            "endpoints": [
                {"id": "version", "name": "version", "method": "GET", "path": "/api/v4/version"},
                {"id": "currentUser", "name": "currentUser", "method": "GET", "path": "/api/v4/user"},
                {"id": "groups", "name": "groups", "method": "GET", "path": "/api/v4/groups", "query": "per_page=100"},
                {"id": "groupProjects", "name": "groupProjects", "method": "GET", "path": "/api/v4/groups/{group_id}/projects", "query": "include_subgroups=true&per_page=100"},
                {"id": "projects", "name": "projects", "method": "GET", "path": "/api/v4/projects"},
                {"id": "project", "name": "project", "method": "GET", "path": "/api/v4/projects/{project_id}"},
                {"id": "projectLanguages", "name": "projectLanguages", "method": "GET", "path": "/api/v4/projects/{project_id}/languages"},
                {"id": "projectMembers", "name": "projectMembers", "method": "GET", "path": "/api/v4/projects/{project_id}/members/all", "query": "per_page=100"},
                {"id": "branches", "name": "branches", "method": "GET", "path": "/api/v4/projects/{project_id}/repository/branches"},
                {"id": "branch", "name": "branch", "method": "GET", "path": "/api/v4/projects/{project_id}/repository/branches/{branch}"},
                {"id": "tags", "name": "tags", "method": "GET", "path": "/api/v4/projects/{project_id}/repository/tags"},
                {"id": "repositoryTree", "name": "repositoryTree", "method": "GET", "path": "/api/v4/projects/{project_id}/repository/tree", "query": "ref={ref}&path={path}&per_page=100"},
                {"id": "file", "name": "file", "method": "GET", "path": "/api/v4/projects/{project_id}/repository/files/{file_path}", "query": "ref={ref}"},
                {"id": "commits", "name": "commits", "method": "GET", "path": "/api/v4/projects/{project_id}/repository/commits"},
                {"id": "commit", "name": "commit", "method": "GET", "path": "/api/v4/projects/{project_id}/repository/commits/{commit_sha}"},
                {"id": "compare", "name": "compare", "method": "GET", "path": "/api/v4/projects/{project_id}/repository/compare", "query": "from={from_ref}&to={to_ref}"},
                {"id": "mergeRequests", "name": "mergeRequests", "method": "GET", "path": "/api/v4/projects/{project_id}/merge_requests", "query": "state=opened&per_page=50"},
                {"id": "mergeRequest", "name": "mergeRequest", "method": "GET", "path": "/api/v4/projects/{project_id}/merge_requests/{merge_request_iid}"},
                {"id": "mergeRequestCommits", "name": "mergeRequestCommits", "method": "GET", "path": "/api/v4/projects/{project_id}/merge_requests/{merge_request_iid}/commits"},
                {"id": "mergeRequestChanges", "name": "mergeRequestChanges", "method": "GET", "path": "/api/v4/projects/{project_id}/merge_requests/{merge_request_iid}/changes"},
                {"id": "pipelines", "name": "pipelines", "method": "GET", "path": "/api/v4/projects/{project_id}/pipelines"},
                {"id": "pipeline", "name": "pipeline", "method": "GET", "path": "/api/v4/projects/{project_id}/pipelines/{pipeline_id}"},
                {"id": "pipelineJobs", "name": "pipelineJobs", "method": "GET", "path": "/api/v4/projects/{project_id}/pipelines/{pipeline_id}/jobs"},
                {"id": "pipelineBridges", "name": "pipelineBridges", "method": "GET", "path": "/api/v4/projects/{project_id}/pipelines/{pipeline_id}/bridges"},
                {"id": "createPipeline", "name": "createPipeline", "method": "POST", "path": "/api/v4/projects/{project_id}/pipeline", "query": "ref={ref}"},
                {"id": "jobs", "name": "jobs", "method": "GET", "path": "/api/v4/projects/{project_id}/jobs", "query": "per_page=50"},
                {"id": "job", "name": "job", "method": "GET", "path": "/api/v4/projects/{project_id}/jobs/{job_id}"},
                {"id": "jobTrace", "name": "jobTrace", "method": "GET", "path": "/api/v4/projects/{project_id}/jobs/{job_id}/trace"},
                {"id": "jobArtifacts", "name": "jobArtifacts", "method": "GET", "path": "/api/v4/projects/{project_id}/jobs/{job_id}/artifacts"},
                {"id": "projectVariables", "name": "projectVariables", "method": "GET", "path": "/api/v4/projects/{project_id}/variables", "query": "per_page=100"},
                {"id": "releases", "name": "releases", "method": "GET", "path": "/api/v4/projects/{project_id}/releases", "query": "per_page=50"},
            ],
            "mock": {"base_url": "http://127.0.0.1:8788/gitlab", "token_value": "mock-token"},
        },
    }

    def _normalize_endpoint(ep: dict, fallback_id: str) -> dict:
        out = dict(ep or {})
        if not str(out.get("id") or "").strip():
            out["id"] = fallback_id
        if not str(out.get("name") or "").strip():
            out["name"] = str(out.get("id") or fallback_id)
        out["method"] = str(out.get("method") or "GET").strip().upper()
        out["path"] = str(out.get("path") or "").strip() or "/"
        if "query" in out and out.get("query") is not None:
            out["query"] = str(out.get("query") or "").strip()
        return out

    def _ensure_one(sys: str) -> None:
        path = _global_api_path(sys)
        if not path.exists():
            _save_json(path, defaults[sys])
            return
        raw = _load_json(path, {})
        cfg = raw if isinstance(raw, dict) else {}
        if cfg.get("provider") is not None:
            cfg = dict(cfg)
            cfg.pop("provider", None)

        base_url = str(cfg.get("base_url") or "").strip()
        if base_url != str(cfg.get("base_url") or ""):
            cfg = dict(cfg)
            cfg["base_url"] = base_url

        mock_cfg = cfg.get("mock") if isinstance(cfg.get("mock"), dict) else {}
        if not isinstance(mock_cfg, dict):
            mock_cfg = {}
        mock_base = str(mock_cfg.get("base_url") or "").strip()
        if not mock_base:
            mock_base = str((defaults[sys].get("mock") or {}).get("base_url") or "")
        new_mock = dict(mock_cfg)
        new_mock["base_url"] = mock_base
        cfg = dict(cfg)
        cfg["mock"] = new_mock

        eps = cfg.get("endpoints")
        eps_list: list[dict] = []
        if isinstance(eps, list):
            eps_list = [e for e in eps if isinstance(e, dict)]
        by_id = {str(e.get("id") or "").strip(): e for e in eps_list if str(e.get("id") or "").strip()}
        by_name = {str(e.get("name") or "").strip(): e for e in eps_list if str(e.get("name") or "").strip()}

        merged: list[dict] = []
        for idx, e in enumerate(eps_list):
            merged.append(_normalize_endpoint(e, fallback_id=str(e.get("id") or e.get("name") or idx)))

        for d in defaults[sys].get("endpoints", []):
            if not isinstance(d, dict):
                continue
            did = str(d.get("id") or "").strip()
            dname = str(d.get("name") or "").strip()
            if (did and did in by_id) or (dname and dname in by_name):
                continue
            merged.append(_normalize_endpoint(d, fallback_id=did or dname or "api"))

        if not merged:
            merged = [dict(e) for e in defaults[sys].get("endpoints", []) if isinstance(e, dict)]
            merged = [_normalize_endpoint(e, fallback_id=str(i)) for i, e in enumerate(merged)]
        cfg["endpoints"] = merged

        _save_json(path, cfg)

    for sys in ["jenkins", "sonar", "nexus", "gitlab"]:
        _ensure_one(sys)


def _load_global_api_config(system: str) -> dict:
    _ensure_work_layout()
    path = _global_api_path(system)
    payload = _load_json(path, {})
    return payload if isinstance(payload, dict) else {}


def _save_global_api_config(system: str, payload: dict) -> Path:
    _ensure_work_layout()
    path = _global_api_path(system)
    _save_json(path, payload or {})
    return path


def _llm_config() -> dict:
    _ensure_work_layout()
    if LLM_JSON_PATH.exists():
        raw_any = _load_json(LLM_JSON_PATH, _default_llm_payload())
        raw = raw_any if isinstance(raw_any, dict) else _default_llm_payload()
    elif LLM_YAML_PATH.exists():
        raw = _load_yaml(LLM_YAML_PATH)
    else:
        raw = _default_llm_payload()
    llm = raw.get("llm") if isinstance(raw.get("llm"), dict) else {}
    return {
        "provider": str(llm.get("provider") or "").strip(),
        "model": str(llm.get("model") or "").strip(),
        "api_base": str(llm.get("api_base") or "").strip().rstrip("/"),
        "api_key_env": str(llm.get("api_key_env") or "OPENAI_API_KEY").strip(),
        "api_key": str(llm.get("api_key") or "").strip(),
    }


def _llm_api_key_candidates(cfg: dict) -> list[dict[str, str]]:
    candidates: list[dict[str, str]] = []
    seen: set[str] = set()

    api_key = str(cfg.get("api_key") or "").strip()
    if api_key and api_key not in seen:
        candidates.append({"source": "api_key", "label": "config.api_key", "value": api_key})
        seen.add(api_key)

    env_name = str(cfg.get("api_key_env") or "").strip()
    env_value = str(os.environ.get(env_name, "")).strip() if env_name else ""
    if env_name and env_value and env_value not in seen:
        candidates.append({"source": "api_key_env", "label": f"env:{env_name}", "value": env_value})
        seen.add(env_value)

    return candidates


def _llm_is_configured() -> bool:
    cfg = _llm_config()
    if not cfg["model"] or not cfg["api_base"]:
        return False
    return bool(_llm_api_key_candidates(cfg))


def _llm_connectivity() -> dict:
    cfg = _llm_config()
    base = cfg["api_base"]
    model = cfg["model"]
    if not base or not model or (not cfg["api_key"] and not cfg["api_key_env"]):
        return {"configured": False, "reason": "LLM config is incomplete"}
    candidates = _llm_api_key_candidates(cfg)
    if not candidates:
        return {"configured": False, "reason": f"Missing LLM api key or env var: {cfg['api_key_env']}"}
    url = base + "/models"
    attempts: list[dict[str, object]] = []
    last_result: dict[str, object] | None = None
    for candidate in candidates:
        api_key = str(candidate.get("value") or "").strip()
        source = str(candidate.get("source") or "").strip()
        label = str(candidate.get("label") or source).strip()
        req = urllib.request.Request(url, headers={"authorization": f"Bearer {api_key}"}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:  # noqa: S310
                status = int(resp.status)
                result = {
                    "configured": True,
                    "ok": 200 <= status < 300,
                    "status": status,
                    "url": url,
                    "authSource": source,
                    "authLabel": label,
                }
                attempts.append({"source": source, "status": status, "ok": True})
                result["attempts"] = attempts
                return result
        except urllib.error.HTTPError as e:  # noqa: BLE001
            code = int(getattr(e, "code", 0) or 0)
            ok = 200 <= code < 300 or code in {401, 403, 404}
            attempt = {"source": source, "status": code, "ok": ok, "error": str(e)}
            attempts.append(attempt)
            last_result = {
                "configured": True,
                "ok": ok,
                "status": code,
                "url": url,
                "error": str(e),
                "authSource": source,
                "authLabel": label,
            }
            if code not in {401, 403}:
                break
        except Exception as e:  # noqa: BLE001
            attempts.append({"source": source, "ok": False, "error": str(e)})
            last_result = {
                "configured": True,
                "ok": False,
                "url": url,
                "error": str(e),
                "authSource": source,
                "authLabel": label,
            }
    if last_result is None:
        return {"configured": True, "ok": False, "url": url, "error": "No usable LLM auth source found", "attempts": attempts}
    last_result["attempts"] = attempts
    return last_result


def _llm_chat(messages: list[dict], *, max_tokens: int = 600) -> str:
    cfg = _llm_config()
    candidates = _llm_api_key_candidates(cfg)
    if not candidates:
        raise ValueError(f"Missing LLM api key or env var: {cfg['api_key_env']}")
    if not cfg["api_base"] or not cfg["model"]:
        raise ValueError("LLM config is incomplete")
    url = cfg["api_base"] + "/chat/completions"
    payload = {"model": cfg["model"], "messages": messages, "max_tokens": int(max_tokens)}
    errors: list[str] = []
    for candidate in candidates:
        api_key = str(candidate.get("value") or "").strip()
        label = str(candidate.get("label") or candidate.get("source") or "unknown").strip()
        status, _, body = _http_post_json(url, payload, headers={"authorization": f"Bearer {api_key}"}, timeout=25)
        if 200 <= status < 300:
            data = json.loads(body) if body else {}
            try:
                content = data["choices"][0]["message"]["content"]
            except Exception as e:  # noqa: BLE001
                raise RuntimeError(f"LLM response parse failed: {e}") from e
            return str(content or "").strip()
        errors.append(f"{label}: HTTP {status}: {(body or '')[:300]}")
        if status not in {401, 403}:
            break
    raise RuntimeError("LLM request failed: " + " | ".join(errors[:3]))


def _normalize_project_id(project_id: str) -> str:
    pid = str(project_id or "").strip()
    if not pid:
        raise ValueError("Missing project id")
    if "/" in pid or "\\" in pid:
        raise ValueError("Invalid project id")
    return pid


def _ensure_project_defaults(project_id: str) -> None:
    pid = _normalize_project_id(project_id)
    base = PROJECTS_DIR / pid / "api"
    if not (base / "jenkins.json").exists():
        _save_json(
            base / "jenkins.json",
            {
                "provider": "auto",
                "base_url": "",
                "job_name": "folder/pipeline-code-scan",
                "build_endpoint": "buildWithParameters",
                "auth": {"user": "", "token_env": "JENKINS_API_TOKEN"},
                "wait_for_completion": True,
                "poll_interval_seconds": 1,
                "timeout_seconds": 30,
                "parameters": {"GIT_BRANCH": "main", "SCAN_PROFILE": "default", "QUALITY_GATE": "fail"},
                "mock": {"base_url": "http://127.0.0.1:8788/jenkins", "auth": {"user": "mock-user", "token_value": "mock-token"}},
            },
        )
    if not (base / "sonar.json").exists():
        _save_json(
            base / "sonar.json",
            {
                "enabled": True,
                "provider": "auto",
                "base_url": "",
                "project_key": pid,
                "token_env": "SONAR_TOKEN",
                "metrics": [
                    "bugs",
                    "vulnerabilities",
                    "code_smells",
                    "coverage",
                    "duplicated_lines_density",
                    "security_rating",
                    "reliability_rating",
                    "sqale_rating",
                ],
                "mock": {"base_url": "http://127.0.0.1:8788/sonar", "token_value": "mock-token", "project_key": pid},
            },
        )
    if not (base / "nexus.json").exists():
        _save_json(
            base / "nexus.json",
            {
                "provider": "auto",
                "base_url": "",
                "auth": {"user": "", "password_env": "NEXUS_PASSWORD"},
                "mock": {"base_url": "http://127.0.0.1:8788/nexus"},
            },
        )
    if not (base / "gitlab.json").exists():
        _save_json(
            base / "gitlab.json",
            {
                "provider": "auto",
                "base_url": "",
                "token_env": "GITLAB_TOKEN",
                "token_value": "",
                "mock": {"base_url": "http://127.0.0.1:8788/gitlab", "token_value": "mock-token"},
            },
        )


def _ensure_work_layout() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not PROJECTS_PATH.exists():
        _save_json(PROJECTS_PATH, {"projects": [{"id": "default", "name": "Default", "repo_path": "."}]})
    if not LLM_JSON_PATH.exists():
        seed: object = None
        if LLM_YAML_PATH.exists():
            try:
                seed = _load_yaml(LLM_YAML_PATH)
            except Exception:  # noqa: BLE001
                seed = None
        payload = seed if isinstance(seed, dict) else _default_llm_payload()
        if "llm" not in payload:
            payload = _default_llm_payload()
        _save_json(LLM_JSON_PATH, payload)
    _ensure_global_api_defaults()
    try:
        data = _load_json(PROJECTS_PATH, {"projects": []})
    except Exception:  # noqa: BLE001
        data = {"projects": []}
    projects = data.get("projects") if isinstance(data, dict) else []
    if not isinstance(projects, list) or not projects:
        projects = [{"id": "default", "name": "Default", "repo_path": "."}]
        _save_json(PROJECTS_PATH, {"projects": projects})
    for p in projects:
        if isinstance(p, dict):
            pid = str(p.get("id") or "").strip()
            if pid:
                _ensure_project_defaults(pid)


def _sanitize_project_payload(payload: dict) -> dict:
    pid = str(payload.get("id") or "").strip()
    if not pid:
        raise ValueError("Missing project.id")
    out: dict = {"id": _normalize_project_id(pid)}
    name = str(payload.get("name") or "").strip()
    if name:
        out["name"] = name
    repo_path = payload.get("repo_path", payload.get("repoPath"))
    if repo_path is not None:
        rp = str(repo_path).strip()
        if rp:
            out["repo_path"] = rp

    def _str_list(val: object) -> list[str]:
        if val is None:
            return []
        if isinstance(val, list):
            items = [str(x).strip() for x in val if str(x).strip()]
            return items
        if isinstance(val, str):
            s = val.strip()
            return [s] if s else []
        return []

    jenkins_jobs = _str_list(payload.get("jenkins_jobs", payload.get("jenkinsJobs")))
    if jenkins_jobs:
        out["jenkins_jobs"] = jenkins_jobs

    sonar_projects = _str_list(payload.get("sonar_project_ids", payload.get("sonarProjectIds")))
    if sonar_projects:
        out["sonar_project_ids"] = sonar_projects

    nexus_rules = payload.get("nexus_naming_rules", payload.get("nexusNamingRules"))
    if isinstance(nexus_rules, dict):
        cleaned: dict[str, object] = {}
        patterns = _str_list(nexus_rules.get("patterns"))
        if patterns:
            cleaned["patterns"] = patterns
        notes = str(nexus_rules.get("notes") or "").strip()
        if notes:
            cleaned["notes"] = notes
        if cleaned:
            out["nexus_naming_rules"] = cleaned

    return out


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base or {})
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _projects_from_config(config: dict) -> list[dict]:
    _ensure_work_layout()
    data = _load_json(PROJECTS_PATH, {"projects": []})
    if not isinstance(data, dict):
        return [{"id": "default", "name": "Default", "repo_path": "."}]
    raw = data.get("projects")
    if not isinstance(raw, list) or not raw:
        return [{"id": "default", "name": "Default", "repo_path": "."}]
    out: list[dict] = []
    for p in raw:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "").strip()
        if not pid:
            continue
        item = {"id": _normalize_project_id(pid), "name": str(p.get("name") or pid), "repo_path": str(p.get("repo_path") or ".")}
        out.append(item)
    return out if out else [{"id": "default", "name": "Default", "repo_path": "."}]


def _project_id_from_request(config: dict) -> str:
    pid = (request.args.get("project") or request.args.get("projectId") or "").strip()
    if pid:
        return _normalize_project_id(pid)
    projects = _projects_from_config({})
    return str(projects[0].get("id") or "default")


def _effective_project_config(config: dict, project_id: str) -> dict:
    pid = _normalize_project_id(project_id)
    raw = _load_json(PROJECTS_PATH, {"projects": []})
    projects_raw = raw.get("projects") if isinstance(raw, dict) else []
    projects_raw = projects_raw if isinstance(projects_raw, list) and projects_raw else [{"id": "default", "name": "Default", "repo_path": "."}]
    proj = next((p for p in projects_raw if isinstance(p, dict) and str(p.get("id") or "").strip() == pid), projects_raw[0])
    _ensure_project_defaults(pid)
    api_dir = PROJECTS_DIR / pid / "api"
    proj_jenkins_cfg = _load_json(api_dir / "jenkins.json", {}) if api_dir.exists() else {}
    proj_sonar_cfg = _load_json(api_dir / "sonar.json", {}) if api_dir.exists() else {}
    proj_nexus_cfg = _load_json(api_dir / "nexus.json", {}) if api_dir.exists() else {}
    proj_gitlab_cfg = _load_json(api_dir / "gitlab.json", {}) if api_dir.exists() else {}

    global_jenkins = _load_global_api_config("jenkins")
    global_sonar = _load_global_api_config("sonar")
    global_nexus = _load_global_api_config("nexus")
    global_gitlab = _load_global_api_config("gitlab")

    jenkins_cfg = _merge_cfg(global_jenkins, proj_jenkins_cfg) if isinstance(proj_jenkins_cfg, dict) else global_jenkins
    sonar_cfg = _merge_cfg(global_sonar, proj_sonar_cfg) if isinstance(proj_sonar_cfg, dict) else global_sonar
    nexus_cfg = _merge_cfg(global_nexus, proj_nexus_cfg) if isinstance(proj_nexus_cfg, dict) else global_nexus
    gitlab_cfg = _merge_cfg(global_gitlab, proj_gitlab_cfg) if isinstance(proj_gitlab_cfg, dict) else global_gitlab

    def _override_keys(dst: object, src: object, keys: list[str]) -> object:
        if not isinstance(dst, dict) or not isinstance(src, dict):
            return dst
        out = dict(dst)
        for k in keys:
            if k in src:
                out[k] = src.get(k)
        return out

    jenkins_cfg = _override_keys(jenkins_cfg, global_jenkins, ["provider", "base_url", "auth", "mock"])
    sonar_cfg = _override_keys(sonar_cfg, global_sonar, ["enabled", "provider", "base_url", "token_env", "token_value", "mock"])
    nexus_cfg = _override_keys(nexus_cfg, global_nexus, ["provider", "base_url", "auth", "mock"])
    gitlab_cfg = _override_keys(gitlab_cfg, global_gitlab, ["provider", "base_url", "token_env", "token_value", "mock"])

    def _str_list(v: object) -> list[str]:
        if v is None:
            return []
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str):
            s = v.strip()
            return [s] if s else []
        return []

    jenkins_jobs = _str_list((proj or {}).get("jenkins_jobs"))
    sonar_project_ids = _str_list((proj or {}).get("sonar_project_ids"))
    nexus_rules = (proj or {}).get("nexus_naming_rules") if isinstance((proj or {}).get("nexus_naming_rules"), dict) else {}
    nexus_rules = nexus_rules if isinstance(nexus_rules, dict) else {}

    if isinstance(jenkins_cfg, dict):
        if not str(jenkins_cfg.get("job_name") or "").strip() and jenkins_jobs:
            jenkins_cfg = dict(jenkins_cfg)
            jenkins_cfg["job_name"] = jenkins_jobs[0]
    if isinstance(sonar_cfg, dict):
        if not str(sonar_cfg.get("project_key") or "").strip() and sonar_project_ids:
            sonar_cfg = dict(sonar_cfg)
            sonar_cfg["project_key"] = sonar_project_ids[0]
    return {
        "id": pid,
        "name": str((proj or {}).get("name") or pid),
        "repo_path": str((proj or {}).get("repo_path") or "."),
        "jenkins_jobs": jenkins_jobs,
        "sonar_project_ids": sonar_project_ids,
        "nexus_naming_rules": nexus_rules,
        "jenkins": jenkins_cfg if isinstance(jenkins_cfg, dict) else {},
        "sonar": sonar_cfg if isinstance(sonar_cfg, dict) else {},
        "nexus": nexus_cfg if isinstance(nexus_cfg, dict) else {},
        "gitlab": gitlab_cfg if isinstance(gitlab_cfg, dict) else {},
    }


def _repo_root_for_project(project_cfg: dict) -> Path:
    raw = project_cfg.get("repo_path")
    if raw is None:
        return REPO_ROOT
    p = Path(str(raw))
    if p.is_absolute():
        return p
    return (REPO_ROOT / p).resolve()


def _push_scan_audit_path(project_id: str) -> Path:
    pid = _normalize_project_id(project_id)
    return PROJECTS_DIR / pid / "data" / "push-scan.jsonl"


def _append_audit_line(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False)
    path.write_text("", encoding="utf-8") if not path.exists() else None
    with path.open("a", encoding="utf-8") as f:
        f.write(line)
        f.write("\n")


def _read_audit_lines(path: Path, limit: int) -> list[dict]:
    if not path.exists():
        return []
    limit = min(max(int(limit or 50), 1), 500)
    lines = path.read_text(encoding="utf-8").splitlines()
    out: list[dict] = []
    for s in reversed(lines):
        if len(out) >= limit:
            break
        s = s.strip()
        if not s:
            continue
        try:
            v = json.loads(s)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(v, dict):
            out.append(v)
    return out


def _parse_audit_ts(value: object) -> int:
    if isinstance(value, (int, float)):
        iv = int(value)
        return iv if iv > 0 else 0
    text = str(value or "").strip()
    if not text:
        return 0
    if text.isdigit():
        iv = int(text)
        return iv if iv > 0 else 0
    try:
        dt = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        return 0
    return int(dt.timestamp())


def _latest_push_scan(project_id: str) -> dict | None:
    pid = _normalize_project_id(project_id)
    items = _read_audit_lines(_push_scan_audit_path(pid), 1)
    if items:
        it = items[0]
        if isinstance(it, dict):
            it = dict(it)
            if not str(it.get("status") or "").strip():
                it["status"] = _push_scan_status(it)
            ts = _parse_audit_ts(it.get("ts"))
            if ts:
                it["ts"] = ts * 1000
        return it
    legacy = AUDIT_DIR / pid / "push-scan.jsonl"
    more = _read_audit_lines(legacy, 1)
    if more:
        it = more[0]
        if isinstance(it, dict):
            it = dict(it)
            if not str(it.get("status") or "").strip():
                it["status"] = _push_scan_status(it)
            ts = _parse_audit_ts(it.get("ts"))
            if ts:
                it["ts"] = ts * 1000
        return it
    return None


def _push_scan_status(it: dict) -> str:
    status = str(it.get("status") or "").strip().upper()
    if status:
        return status
    j = it.get("jenkins") if isinstance(it.get("jenkins"), dict) else {}
    s = it.get("sonar") if isinstance(it.get("sonar"), dict) else {}
    jr = str((j or {}).get("result") or "").strip().upper()
    qg = str((s or {}).get("qualityGate") or "").strip().upper()
    if jr == "SUCCESS" and (not qg or qg == "OK"):
        return "SUCCESS"
    if jr and jr != "SUCCESS":
        return "FAILURE"
    return ""


def _push_scan_stats(project_id: str, limit: int = 200) -> dict:
    pid = _normalize_project_id(project_id)
    items = _read_audit_lines(_push_scan_audit_path(pid), limit)
    if not items:
        legacy = AUDIT_DIR / pid / "push-scan.jsonl"
        items = _read_audit_lines(legacy, limit)
    total = len(items)
    ok = 0
    fail = 0
    for it in items:
        status = _push_scan_status(it)
        if status == "SUCCESS":
            ok += 1
        elif status in {"FAILURE", "FAILED", "ERROR", "TIMEOUT", "UNSTABLE", "ABORTED"}:
            fail += 1
    rate = (ok / total) if total else None
    return {"total": total, "success": ok, "failure": fail, "successRate": rate}


def _jenkins_result_rank(result: str | None) -> int:
    r = str(result or "").upper()
    if r == "SUCCESS":
        return 0
    if r == "UNSTABLE":
        return 1
    if r == "ABORTED":
        return 2
    if r == "FAILURE":
        return 3
    if r == "TIMEOUT":
        return 4
    return 2


def _jenkins_jobs_last_builds(project_cfg: dict, base_cfg: dict) -> dict:
    jobs = project_cfg.get("jenkins_jobs")
    job_names: list[str] = []
    if isinstance(jobs, list):
        job_names = [str(x).strip() for x in jobs if str(x).strip()]
    if not job_names:
        job_names = [str(base_cfg.get("job_name") or "").strip()] if str(base_cfg.get("job_name") or "").strip() else []
    out_jobs: list[dict] = []
    worst_result = None
    worst_rank = -1
    total_builds = 0
    ok_jobs = 0
    configured_any = False
    for jn in job_names[:10]:
        cfg = dict(base_cfg or {})
        cfg["job_name"] = jn
        data = _jenkins_last_build(cfg)
        item = {"job_name": jn, **(data if isinstance(data, dict) else {})}
        out_jobs.append(item)
        if bool(item.get("configured")):
            configured_any = True
        num = item.get("number")
        if isinstance(num, int):
            total_builds += max(num, 0)
        res = item.get("result")
        rank = _jenkins_result_rank(res if isinstance(res, str) else None)
        if rank > worst_rank:
            worst_rank = rank
            worst_result = res if isinstance(res, str) else None
        if str(res or "").upper() == "SUCCESS":
            ok_jobs += 1
    primary = out_jobs[0] if out_jobs else {}
    return {
        "configured": configured_any,
        "result": worst_result,
        "number": primary.get("number"),
        "jobs": out_jobs,
        "totalJobs": len(out_jobs),
        "okJobs": ok_jobs,
        "totalBuildCount": total_builds,
    }


def _sonar_quality_gate_rank(status: str | None) -> int:
    s = str(status or "").upper()
    if s in {"OK", "GREEN", "PASSED"}:
        return 0
    if s in {"WARN", "WARNING"}:
        return 1
    if s in {"ERROR", "FAILED", "RED"}:
        return 2
    if not s:
        return 1
    return 1


def _sonar_multi_fetch(project_cfg: dict, base_cfg: dict) -> dict:
    keys = project_cfg.get("sonar_project_ids")
    project_keys: list[str] = []
    if isinstance(keys, list):
        project_keys = [str(x).strip() for x in keys if str(x).strip()]
    if not project_keys:
        project_keys = [str(base_cfg.get("project_key") or "").strip()] if str(base_cfg.get("project_key") or "").strip() else []
    items: list[dict] = []
    worst = None
    worst_rank = -1
    configured_any = False
    ok_count = 0
    for pk in project_keys[:10]:
        cfg = dict(base_cfg or {})
        cfg["project_key"] = pk
        data = _sonar_fetch(cfg)
        item = {"project_key": pk, **(data if isinstance(data, dict) else {})}
        items.append(item)
        if bool(item.get("configured")):
            configured_any = True
        qg = item.get("qualityGate")
        rank = _sonar_quality_gate_rank(qg if isinstance(qg, str) else None)
        if rank > worst_rank:
            worst_rank = rank
            worst = qg if isinstance(qg, str) else None
        if str(qg or "").upper() in {"OK", "GREEN", "PASSED"}:
            ok_count += 1
    primary = items[0] if items else {}
    summary = dict(primary) if isinstance(primary, dict) else {}
    if worst is not None:
        summary["qualityGate"] = worst
    summary["projects"] = items
    summary["totalProjects"] = len(items)
    summary["okProjects"] = ok_count
    summary["configured"] = configured_any if items else bool(summary.get("configured"))
    return summary


def _health_score(project_summary: dict) -> dict:
    score = 100
    reasons: list[str] = []
    ps = project_summary.get("pushScan") if isinstance(project_summary.get("pushScan"), dict) else {}
    if isinstance(ps.get("successRate"), (int, float)):
        if ps["successRate"] < 0.5:
            score -= 25
            reasons.append("push-scan success rate < 50%")
        elif ps["successRate"] < 0.8:
            score -= 10
            reasons.append("push-scan success rate < 80%")
    last = project_summary.get("lastPushScan") if isinstance(project_summary.get("lastPushScan"), dict) else {}
    if str(last.get("status") or "").upper() in {"FAILURE", "FAILED", "ERROR"}:
        score -= 15
        reasons.append("last push-scan failed")

    j = project_summary.get("jenkins") if isinstance(project_summary.get("jenkins"), dict) else {}
    if j.get("configured") and str(j.get("result") or "").upper() in {"FAILURE", "ABORTED", "UNSTABLE"}:
        score -= 15
        reasons.append("jenkins last build not SUCCESS")

    s = project_summary.get("sonar") if isinstance(project_summary.get("sonar"), dict) else {}
    if s.get("configured") and str(s.get("qualityGate") or "").upper() not in {"OK", "GREEN", "PASSED", ""}:
        score -= 15
        reasons.append("sonar quality gate not OK")

    score = max(0, min(100, score))
    return {"score": score, "reasons": reasons}


def _require_env(name: str) -> str:
    v = os.environ.get(name)
    if not v:
        raise ValueError(f"Missing required env var: {name}")
    return v


def _resolve_secret(
    env_name: str | None = None,
    literal: str | None = None,
    *,
    required: bool = True,
    label: str = "secret",
) -> str | None:
    value = str(literal or "").strip()
    if value:
        return value
    env = str(env_name or "").strip()
    if env:
        return _require_env(env)
    if required:
        raise ValueError(f"Missing {label}")
    return None


def _basic_auth_header(user: str, token: str) -> str:
    raw = f"{user}:{token}".encode("utf-8")
    return "Basic " + base64.b64encode(raw).decode("ascii")


def _jenkins_auth_parts(jenkins_cfg: dict) -> tuple[str, str]:
    auth_cfg = jenkins_cfg.get("auth") if isinstance(jenkins_cfg.get("auth"), dict) else {}
    user = str(auth_cfg.get("user") or auth_cfg.get("username") or "").strip()
    if not user:
        username_env = str(auth_cfg.get("username_env") or "").strip()
        if username_env:
            user = _require_env(username_env)
    if not user:
        raise ValueError("Missing jenkins.auth.user")
    token_env = str(auth_cfg.get("token_env") or auth_cfg.get("secret_env") or "").strip()
    token_value = str(auth_cfg.get("token_value") or auth_cfg.get("secret") or "").strip()
    token = _resolve_secret(token_env, token_value, label="jenkins auth token")
    return user, token


def _http_json(url: str, headers: dict | None = None, timeout: int = 15) -> dict | None:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        text = resp.read().decode("utf-8") if resp.readable() else ""
        if not text:
            return None
        return json.loads(text)


def _parse_iso_ts(value: object) -> int | None:
    s = str(value or "").strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return int(dt.timestamp())
    except Exception:  # noqa: BLE001
        return None


def _mock_git_base_url(project_cfg: dict) -> str:
    gitlab_cfg = project_cfg.get("gitlab") if isinstance(project_cfg.get("gitlab"), dict) else {}
    base = str(gitlab_cfg.get("base_url") or "").rstrip("/")
    if base.endswith("/gitlab"):
        return base[: -len("/gitlab")] + "/git"
    if "/gitlab" in base:
        return base.split("/gitlab", 1)[0] + "/git"
    return "http://127.0.0.1:8788/git"


def _git_commit_summary(project_cfg: dict, days: int = 14) -> dict:
    days = min(max(int(days or 14), 7), 60)
    today = datetime.datetime.now(datetime.timezone.utc).date()
    start = today - datetime.timedelta(days=days - 1)
    buckets: dict[str, dict[str, object]] = {}
    for i in range(days):
        d = start + datetime.timedelta(days=i)
        k = d.isoformat()
        buckets[k] = {"date": k, "count": 0}

    base = _mock_git_base_url(project_cfg)
    repo_id = str(project_cfg.get("id") or "default")
    url = base.rstrip("/") + f"/repo/{urllib.parse.quote(repo_id)}/log?limit=200"
    try:
        data = _http_json(url, timeout=5) or {}
        commits = data.get("commits") if isinstance(data, dict) else []
    except Exception:  # noqa: BLE001
        commits = []

    latest_ts = None
    for c in commits if isinstance(commits, list) else []:
        if not isinstance(c, dict):
            continue
        ts = _parse_iso_ts(c.get("date"))
        if not ts:
            continue
        d = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).date()
        if d < start or d > today:
            continue
        k = d.isoformat()
        if k in buckets:
            buckets[k]["count"] = int(buckets[k].get("count") or 0) + 1
        if latest_ts is None or ts > latest_ts:
            latest_ts = ts

    daily = [buckets[k] for k in sorted(buckets.keys())]
    total = sum(int(x.get("count") or 0) for x in daily)
    return {"configured": True, "mock": True, "url": url, "days": days, "total": total, "latestTs": latest_ts, "daily": daily}


def _nexus_artifact_summary(project_cfg: dict, days: int = 14) -> dict:
    days = min(max(int(days or 14), 7), 60)
    today = datetime.datetime.now(datetime.timezone.utc).date()
    start = today - datetime.timedelta(days=days - 1)
    buckets: dict[str, dict[str, object]] = {}
    for i in range(days):
        d = start + datetime.timedelta(days=i)
        k = d.isoformat()
        buckets[k] = {"date": k, "count": 0}

    cfg = _nexus_effective_cfg(project_cfg)
    base_url = str(cfg.get("base_url") or "").rstrip("/")
    if not base_url:
        return {"configured": False, "reason": "nexus.base_url is missing"}

    total = 0
    latest_ts = None
    try:
        repos = _nexus_get(cfg, "/service/rest/v1/repositories")
        repo_items = repos if isinstance(repos, list) else []
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "url": base_url, "ok": False, "error": str(e)}

    for r in repo_items[:20]:
        if not isinstance(r, dict):
            continue
        repo = str(r.get("name") or "").strip()
        if not repo:
            continue
        try:
            data = _nexus_get(cfg, "/service/rest/v1/components", {"repository": repo, "pageSize": 50})
            items = data.get("items") if isinstance(data, dict) else []
        except Exception:
            continue
        if not isinstance(items, list):
            continue
        total += len(items)
        for it in items:
            if not isinstance(it, dict):
                continue
            ts = _parse_iso_ts(it.get("created"))
            if not ts:
                assets = it.get("assets") if isinstance(it.get("assets"), list) else []
                if assets and isinstance(assets[0], dict):
                    ts = _parse_iso_ts(assets[0].get("lastModified"))
            if not ts:
                continue
            d = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).date()
            if d < start or d > today:
                continue
            k = d.isoformat()
            if k in buckets:
                buckets[k]["count"] = int(buckets[k].get("count") or 0) + 1
            if latest_ts is None or ts > latest_ts:
                latest_ts = ts

    daily = [buckets[k] for k in sorted(buckets.keys())]
    freq = (sum(int(x.get("count") or 0) for x in daily) / float(days)) if days else 0.0
    return {"configured": True, "days": days, "total": total, "latestTs": latest_ts, "daily": daily, "avgPerDay": freq}


def _http_text(url: str, headers: dict | None = None, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read().decode("utf-8") if resp.readable() else ""


def _http_post_form(url: str, form: dict, headers: dict | None = None, timeout: int = 20) -> tuple[int, dict, str]:
    data = urllib.parse.urlencode({k: str(v) for k, v in form.items()}).encode("utf-8")
    h = {"content-type": "application/x-www-form-urlencoded"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            body = resp.read().decode("utf-8") if resp.readable() else ""
            return resp.status, resp_headers, body
    except urllib.error.HTTPError as e:  # noqa: BLE001
        resp_headers = {k.lower(): v for k, v in e.headers.items()} if e.headers else {}
        body = e.read().decode("utf-8") if hasattr(e, "read") else ""
        return e.code, resp_headers, body


def _http_post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 20) -> tuple[int, dict, str]:
    data = json.dumps(payload or {}).encode("utf-8")
    h = {"content-type": "application/json"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            body = resp.read().decode("utf-8") if resp.readable() else ""
            return resp.status, resp_headers, body
    except urllib.error.HTTPError as e:  # noqa: BLE001
        resp_headers = {k.lower(): v for k, v in e.headers.items()} if e.headers else {}
        body = e.read().decode("utf-8") if hasattr(e, "read") else ""
        return e.code, resp_headers, body


def _absolutize_url(maybe_relative: str | None, base_url: str) -> str | None:
    if not maybe_relative:
        return None
    return urllib.parse.urljoin(base_url.rstrip("/") + "/", maybe_relative)


def _jenkins_job_path(job_name: str) -> str:
    segs = [urllib.parse.quote(s) for s in job_name.split("/") if s.strip()]
    return "/".join([f"job/{s}" for s in segs])


def _endpoint_def(cfg: dict, name: str) -> dict:
    endpoints = cfg.get("endpoints")
    if not isinstance(endpoints, list):
        return {}
    want = str(name or "").strip()
    for e in endpoints:
        if not isinstance(e, dict):
            continue
        if str(e.get("id") or "").strip() == want or str(e.get("name") or "").strip() == want:
            return e
    return {}


def _render_path(template: str, vars: dict[str, str]) -> str:
    out = str(template or "")
    for k, v in (vars or {}).items():
        out = out.replace("{" + str(k) + "}", str(v))
    return out


def _repo_root_label(project_cfg: dict) -> str:
    return str(_repo_root_for_project(project_cfg))


def _mock_base_url_from(cfg: dict) -> str:
    mock_cfg = cfg.get("mock") if isinstance(cfg.get("mock"), dict) else {}
    return str(mock_cfg.get("base_url") or "").rstrip("/")


def _can_connect_url(url: str, timeout: int = 2) -> bool:
    u = str(url or "").strip()
    if not u:
        return False
    try:
        req = urllib.request.Request(u, method="GET")
        with urllib.request.urlopen(req, timeout=timeout):  # noqa: S310
            return True
    except urllib.error.HTTPError:
        return True
    except Exception:  # noqa: BLE001
        return False


def _jenkins_is_real_configured(jenkins_cfg: dict) -> bool:
    base_url = str(jenkins_cfg.get("base_url") or "").strip()
    job_name = str(jenkins_cfg.get("job_name") or "").strip()
    auth_cfg = jenkins_cfg.get("auth") if isinstance(jenkins_cfg.get("auth"), dict) else {}
    user = str((auth_cfg or {}).get("user") or "").strip()
    token_env = str((auth_cfg or {}).get("token_env") or "").strip()
    token_value = str((auth_cfg or {}).get("token_value") or "").strip()
    return bool(base_url and job_name and user and (token_env or token_value))


def _jenkins_mock_cfg(project_cfg: dict) -> dict:
    jenkins_cfg = project_cfg.get("jenkins") if isinstance(project_cfg.get("jenkins"), dict) else {}
    mock_cfg = jenkins_cfg.get("mock") if isinstance(jenkins_cfg.get("mock"), dict) else {}
    auth_cfg = mock_cfg.get("auth") if isinstance(mock_cfg.get("auth"), dict) else {}
    base_url = str(jenkins_cfg.get("mock_base_url") or "").rstrip("/") or str(mock_cfg.get("base_url") or "").rstrip("/")
    out = dict(jenkins_cfg)
    out["base_url"] = base_url
    out["auth"] = {
        "user": str(auth_cfg.get("user") or "mock-user"),
        "token_value": str(auth_cfg.get("token_value") or "mock-token"),
    }
    return out


def _jenkins_effective_cfg(project_cfg: dict) -> dict:
    jenkins_cfg = project_cfg.get("jenkins") if isinstance(project_cfg.get("jenkins"), dict) else {}
    provider = str(jenkins_cfg.get("provider") or "auto").strip().lower()
    if provider == "mock":
        return _jenkins_mock_cfg(project_cfg)
    if provider == "real":
        return jenkins_cfg
    if _jenkins_is_real_configured(jenkins_cfg) and _can_connect_url(str(jenkins_cfg.get("base_url") or "").rstrip("/")):
        return jenkins_cfg
    return _jenkins_mock_cfg(project_cfg)


def _sonar_is_real_configured(sonar_cfg: dict) -> bool:
    if not sonar_cfg.get("enabled"):
        return False
    base_url = str(sonar_cfg.get("base_url") or "").strip()
    project_key = str(sonar_cfg.get("project_key") or "").strip()
    token_env = str(sonar_cfg.get("token_env") or "").strip()
    token_value = str(sonar_cfg.get("token_value") or "").strip()
    return bool(base_url and project_key and (token_env or token_value))


def _sonar_mock_cfg(project_cfg: dict) -> dict:
    sonar_cfg = project_cfg.get("sonar") if isinstance(project_cfg.get("sonar"), dict) else {}
    mock_cfg = sonar_cfg.get("mock") if isinstance(sonar_cfg.get("mock"), dict) else {}
    base_url = str(sonar_cfg.get("mock_base_url") or "").rstrip("/") or str(mock_cfg.get("base_url") or "").rstrip("/")
    out = dict(sonar_cfg)
    out["base_url"] = base_url
    out["token_value"] = str(out.get("token_value") or mock_cfg.get("token_value") or "mock-token")
    out["project_key"] = str(out.get("project_key") or mock_cfg.get("project_key") or project_cfg.get("id") or "default")
    out["enabled"] = True
    return out


def _sonar_effective_cfg(project_cfg: dict) -> dict:
    sonar_cfg = project_cfg.get("sonar") if isinstance(project_cfg.get("sonar"), dict) else {}
    if not sonar_cfg.get("enabled"):
        return sonar_cfg
    provider = str(sonar_cfg.get("provider") or "auto").strip().lower()
    if provider == "mock":
        return _sonar_mock_cfg(project_cfg)
    if provider == "real":
        return sonar_cfg
    if _sonar_is_real_configured(sonar_cfg) and _can_connect_url(str(sonar_cfg.get("base_url") or "").rstrip("/")):
        return sonar_cfg
    return _sonar_mock_cfg(project_cfg)

def _sonar_fetch(sonar_cfg: dict) -> dict:
    if not sonar_cfg.get("enabled"):
        return {"configured": False, "reason": "sonar.enabled is false"}
    base_url = str(sonar_cfg.get("base_url") or "").rstrip("/")
    project_key = str(sonar_cfg.get("project_key") or "")
    token_env = str(sonar_cfg.get("token_env") or "")
    token_value = str(sonar_cfg.get("token_value") or "")
    metrics = sonar_cfg.get("metrics") if isinstance(sonar_cfg.get("metrics"), list) else []
    metrics = [str(m) for m in metrics if str(m).strip()]
    if not base_url or not project_key:
        return {"configured": False, "reason": "sonar.base_url / sonar.project_key is missing"}
    try:
        token = _resolve_secret(token_env, token_value, label="sonar token")
    except ValueError as e:
        return {"configured": False, "reason": str(e)}
    auth = _basic_auth_header(token, "")

    qg_url = f"{base_url}/api/qualitygates/project_status?projectKey={urllib.parse.quote(project_key)}"
    measures_url = None
    if metrics:
        measures_url = (
            f"{base_url}/api/measures/component?component={urllib.parse.quote(project_key)}&metricKeys="
            f"{urllib.parse.quote(','.join(metrics))}"
        )
    try:
        qg = _http_json(qg_url, headers={"authorization": auth})
        measures = _http_json(measures_url, headers={"authorization": auth}) if measures_url else None
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "projectKey": project_key, "error": str(e), "qualityGate": None, "metrics": {}}
    qg_status = (qg or {}).get("projectStatus", {}).get("status")
    measure_list = ((measures or {}).get("component") or {}).get("measures") or []
    metric_map: dict[str, str | None] = {}
    for m in measure_list:
        if not isinstance(m, dict):
            continue
        key = m.get("metric")
        if not key:
            continue
        val = m.get("value")
        if val is None and isinstance(m.get("period"), dict):
            val = m["period"].get("value")
        metric_map[str(key)] = val
    return {"configured": True, "projectKey": project_key, "qualityGate": qg_status, "metrics": metric_map}


def _jenkins_last_build(jenkins_cfg: dict) -> dict:
    base_url = str(jenkins_cfg.get("base_url") or "").rstrip("/")
    job_name = str(jenkins_cfg.get("job_name") or "")
    if not base_url or not job_name:
        return {"configured": False, "reason": "jenkins.base_url or jenkins.job_name is missing"}
    try:
        user, token = _jenkins_auth_parts(jenkins_cfg)
    except ValueError as e:
        return {"configured": False, "reason": str(e)}
    auth = _basic_auth_header(user, token)
    job_path = _jenkins_job_path(job_name)
    ep = _endpoint_def(jenkins_cfg, "lastBuild")
    path_tpl = str(ep.get("path") or "/{job_path}/lastBuild/api/json")
    path = _render_path(path_tpl, {"job_path": job_path})
    api_url = base_url.rstrip("/") + "/" + path.lstrip("/")
    try:
        data = _http_json(api_url, headers={"authorization": auth})
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "apiUrl": api_url, "jobName": job_name, "error": str(e)}
    return {
        "configured": True,
        "apiUrl": api_url,
        "number": (data or {}).get("number"),
        "buildUrl": (data or {}).get("url"),
        "result": (data or {}).get("result"),
        "building": bool((data or {}).get("building")),
        "timestamp": (data or {}).get("timestamp"),
        "duration": (data or {}).get("duration"),
    }


def _jenkins_trigger(jenkins_cfg: dict, git_branch: str | None, git_commit: str | None) -> dict:
    base_url = str(jenkins_cfg.get("base_url") or "").rstrip("/")
    job_name = str(jenkins_cfg.get("job_name") or "")
    endpoint = str(jenkins_cfg.get("build_endpoint") or "buildWithParameters")
    if not base_url or not job_name:
        raise ValueError("Missing jenkins.base_url or jenkins.job_name")
    user, token = _jenkins_auth_parts(jenkins_cfg)
    auth = _basic_auth_header(user, token)

    job_path = _jenkins_job_path(job_name)
    ep = _endpoint_def(jenkins_cfg, "trigger")
    path_tpl = str(ep.get("path") or "/{job_path}/{build_endpoint}")
    path = _render_path(path_tpl, {"job_path": job_path, "build_endpoint": endpoint})
    trigger_url = base_url.rstrip("/") + "/" + path.lstrip("/")
    cfg_params = jenkins_cfg.get("parameters") if isinstance(jenkins_cfg.get("parameters"), dict) else {}
    params: dict[str, str] = {str(k): str(v) for k, v in (cfg_params or {}).items()}
    if git_branch:
        params["GIT_BRANCH"] = str(git_branch)
    if git_commit:
        params["GIT_COMMIT"] = str(git_commit)

    status, headers, body = _http_post_form(trigger_url, params, headers={"authorization": auth})
    if status < 200 or status >= 400:
        raise RuntimeError(f"Jenkins trigger failed: HTTP {status}: {(body or '')[:2000]}")
    queue_url = _absolutize_url(headers.get("location"), base_url)
    return {"baseUrl": base_url, "jobName": job_name, "triggerUrl": trigger_url, "queueUrl": queue_url, "auth": auth}


def _jenkins_wait(auth: str, queue_url: str | None, poll_interval: int, timeout_seconds: int) -> dict:
    if not queue_url:
        return {"buildUrl": None, "result": None, "building": None}
    poll_interval = max(1, int(poll_interval or 5))
    timeout_seconds = max(1, int(timeout_seconds or 1800))
    deadline = time.time() + timeout_seconds

    queue_api = queue_url.rstrip("/") + "/api/json"
    build_url: str | None = None
    while time.time() < deadline:
        q = _http_json(queue_api, headers={"authorization": auth})
        if (q or {}).get("cancelled"):
            raise RuntimeError("Jenkins queue item was cancelled")
        exec_url = ((q or {}).get("executable") or {}).get("url")
        if exec_url:
            build_url = str(exec_url)
            break
        time.sleep(poll_interval)

    if not build_url:
        return {"buildUrl": None, "result": "TIMEOUT", "building": None}

    build_api = build_url.rstrip("/") + "/api/json"
    while time.time() < deadline:
        b = _http_json(build_api, headers={"authorization": auth})
        building = bool((b or {}).get("building"))
        result = (b or {}).get("result")
        if not building:
            return {"buildUrl": (b or {}).get("url") or build_url, "result": result, "building": False}
        time.sleep(poll_interval)
    return {"buildUrl": build_url, "result": "TIMEOUT", "building": True}


app = Flask(__name__)


@app.get("/api/projects")
def api_projects():
    _ensure_work_layout()
    projects = _projects_from_config({})
    out = []
    for p in projects:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "").strip()
        if not pid:
            continue
        effective = _effective_project_config({}, pid)
        out.append(
            {
                "id": pid,
                "name": str(effective.get("name") or pid),
                "repoPath": str(effective.get("repo_path") or "."),
                "repoRoot": _repo_root_label(effective),
                "hasJenkins": True,
                "hasSonar": True,
                "hasNexus": True,
            }
        )
    return jsonify({"projects": out})


@app.get("/api/dashboard/overview")
def api_dashboard_overview():
    _ensure_work_layout()
    projects = _projects_from_config({})
    out: list[dict] = []
    want_ai = request.args.get("ai", "0") == "1"
    allow_ai = want_ai and _llm_is_configured()

    for p in projects:
        pid = str((p or {}).get("id") or "").strip()
        if not pid:
            continue
        effective = _effective_project_config({}, pid)

        jenkins_cfg = _jenkins_effective_cfg(effective)
        sonar_cfg = _sonar_effective_cfg(effective)
        nexus_cfg = _nexus_effective_cfg(effective)
        jenkins_data = _jenkins_jobs_last_builds(effective, jenkins_cfg)
        sonar_data = _sonar_multi_fetch(effective, sonar_cfg)
        gitlab_data = _gitlab_version(_gitlab_effective_cfg(effective))

        summary = {
            "id": pid,
            "name": str(effective.get("name") or pid),
            "repoPath": str(effective.get("repo_path") or "."),
            "repoRoot": _repo_root_label(effective),
            "pushScan": _push_scan_stats(pid, 200),
            "lastPushScan": _latest_push_scan(pid),
            "jenkins": jenkins_data,
            "sonar": sonar_data,
            "nexus": _nexus_status(nexus_cfg),
            "gitlab": gitlab_data,
            "git": _git_commit_summary(effective, 14),
            "nexusArtifacts": _nexus_artifact_summary(effective, 14),
        }
        summary["health"] = _health_score(summary)
        if allow_ai:
            try:
                content = _llm_chat(
                    [
                        {"role": "system", "content": "你是 DevOps 项目健康度分析助手，用一句话结论 + 3 条建议。"},
                        {"role": "user", "content": json.dumps(summary, ensure_ascii=False)},
                    ],
                    max_tokens=220,
                )
                summary["healthAi"] = {"enabled": True, "text": content}
            except Exception as e:  # noqa: BLE001
                summary["healthAi"] = {"enabled": False, "error": str(e)}
        else:
            summary["healthAi"] = {"enabled": False, "reason": "LLM is not configured"} if want_ai else {"enabled": False}

        out.append(summary)

    total = len(out)
    avg = None
    if total:
        avg = sum(int((x.get("health") or {}).get("score") or 0) for x in out) / float(total)
    return jsonify({"count": total, "avgHealth": avg, "projects": out})


@app.get("/api/dashboard/trends")
def api_dashboard_trends():
    _ensure_work_layout()
    days = int(request.args.get("days") or "14")
    days = min(max(days, 7), 60)
    today = datetime.datetime.now(datetime.timezone.utc).date()
    start = today - datetime.timedelta(days=days - 1)

    buckets: dict[str, dict[str, object]] = {}
    jenkins_buckets: dict[str, dict[str, object]] = {}
    for i in range(days):
        d = start + datetime.timedelta(days=i)
        k = d.isoformat()
        buckets[k] = {"date": k, "success": 0, "failure": 0, "total": 0, "successRate": None}
        jenkins_buckets[k] = {"date": k, "success": 0, "failure": 0, "total": 0, "successRate": None}

    projects = _projects_from_config({})
    for p in projects:
        pid = str((p or {}).get("id") or "").strip()
        if not pid:
            continue
        pid = _normalize_project_id(pid)
        for path in (_push_scan_audit_path(pid), AUDIT_DIR / pid / "push-scan.jsonl"):
            if not path.exists():
                continue
            for s in path.read_text(encoding="utf-8").splitlines():
                s = s.strip()
                if not s:
                    continue
                try:
                    it = json.loads(s)
                except Exception:  # noqa: BLE001
                    continue
                if not isinstance(it, dict):
                    continue
                ts = _parse_audit_ts(it.get("ts"))
                if not ts:
                    continue
                d = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).date()
                if d < start or d > today:
                    continue
                k = d.isoformat()
                b = buckets.get(k)
                if not b:
                    continue
                b["total"] = int(b.get("total") or 0) + 1
                status = _push_scan_status(it)
                if status == "SUCCESS":
                    b["success"] = int(b.get("success") or 0) + 1
                elif status:
                    b["failure"] = int(b.get("failure") or 0) + 1

                jb = jenkins_buckets.get(k)
                if jb:
                    j = it.get("jenkins") if isinstance(it.get("jenkins"), dict) else {}
                    jr = str((j or {}).get("result") or "").strip().upper()
                    if jr:
                        jb["total"] = int(jb.get("total") or 0) + 1
                        if jr == "SUCCESS":
                            jb["success"] = int(jb.get("success") or 0) + 1
                        else:
                            jb["failure"] = int(jb.get("failure") or 0) + 1

    out: list[dict[str, object]] = []
    for k in sorted(buckets.keys()):
        b = buckets[k]
        total = int(b.get("total") or 0)
        success = int(b.get("success") or 0)
        b["successRate"] = (success / total) if total else None
        out.append(b)

    jenkins_out: list[dict[str, object]] = []
    for k in sorted(jenkins_buckets.keys()):
        b = jenkins_buckets[k]
        total = int(b.get("total") or 0)
        success = int(b.get("success") or 0)
        b["successRate"] = (success / total) if total else None
        jenkins_out.append(b)

    return jsonify({"days": days, "pushScanDaily": out, "jenkinsDaily": jenkins_out})


@app.get("/api/projects/raw")
def api_projects_raw():
    _ensure_work_layout()
    data = _load_json(PROJECTS_PATH, {"projects": []})
    projects = data.get("projects") if isinstance(data, dict) else []
    out = projects if isinstance(projects, list) else []
    return jsonify({"projectsPath": str(PROJECTS_PATH), "projects": out})


@app.post("/api/projects")
def api_projects_upsert():
    _ensure_work_layout()
    body = request.get_json(silent=True) or {}
    payload = body.get("project") if isinstance(body.get("project"), dict) else body
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    proj = _sanitize_project_payload(payload)
    data = _load_json(PROJECTS_PATH, {"projects": []})
    if not isinstance(data, dict):
        data = {"projects": []}
    projects = data.get("projects") if isinstance(data.get("projects"), list) else []
    next_projects: list[dict] = []
    replaced = False
    for p in projects:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "").strip()
        if pid and pid == proj["id"]:
            next_projects.append(proj)
            replaced = True
        else:
            next_projects.append(p)
    if not replaced:
        next_projects.append(proj)
    data["projects"] = next_projects
    _save_json(PROJECTS_PATH, data)
    _ensure_project_defaults(proj["id"])
    return jsonify({"ok": True, "projectId": proj["id"]})


@app.delete("/api/projects/<project_id>")
def api_projects_delete(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    data = _load_json(PROJECTS_PATH, {"projects": []})
    if not isinstance(data, dict):
        data = {"projects": []}
    projects = data.get("projects") if isinstance(data.get("projects"), list) else []
    next_projects: list[dict] = []
    removed = False
    for p in projects:
        if not isinstance(p, dict):
            continue
        cur = str(p.get("id") or "").strip()
        if cur and cur == pid:
            removed = True
            continue
        next_projects.append(p)
    if not removed:
        return jsonify({"ok": True, "removed": False, "projectId": pid})
    if not next_projects:
        raise ValueError("At least one project must remain")
    data["projects"] = next_projects
    _save_json(PROJECTS_PATH, data)
    return jsonify({"ok": True, "removed": True, "projectId": pid})


@app.get("/api/config/llm")
def api_llm_config_get():
    _ensure_work_layout()
    if LLM_JSON_PATH.exists():
        raw = _load_json(LLM_JSON_PATH, _default_llm_payload())
        cfg = raw if isinstance(raw, dict) else _default_llm_payload()
    elif LLM_YAML_PATH.exists():
        cfg = _load_yaml(LLM_YAML_PATH)
    else:
        cfg = _default_llm_payload()
    return jsonify({"path": str(LLM_JSON_PATH), "config": cfg})


@app.put("/api/config/llm")
def api_llm_config_put():
    _ensure_work_layout()
    body = request.get_json(silent=True) or {}
    payload = body.get("config") if isinstance(body.get("config"), dict) else body
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    _save_json(LLM_JSON_PATH, payload)
    return jsonify({"ok": True, "path": str(LLM_JSON_PATH)})


@app.get("/api/config/apis")
def api_config_apis_get_all():
    _ensure_work_layout()
    out: dict[str, object] = {}
    paths: dict[str, str] = {}
    for sys in ["jenkins", "sonar", "nexus", "gitlab"]:
        path = _global_api_path(sys)
        paths[sys] = str(path)
        out[sys] = _load_json(path, {}) if path.exists() else {}
    return jsonify({"dir": str(APIS_DIR), "paths": paths, "configs": out})


@app.get("/api/config/apis/<system>")
def api_config_api_get(system: str):
    _ensure_work_layout()
    path = _global_api_path(system)
    payload = _load_json(path, {})
    return jsonify({"path": str(path), "config": payload if isinstance(payload, dict) else {}})


@app.put("/api/config/apis/<system>")
def api_config_api_put(system: str):
    _ensure_work_layout()
    path = _global_api_path(system)
    body = request.get_json(silent=True) or {}
    payload = body.get("config") if isinstance(body.get("config"), dict) else body
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    _save_json(path, payload)
    return jsonify({"ok": True, "path": str(path)})


def _project_api_path(project_id: str, system: str) -> Path:
    pid = _normalize_project_id(project_id)
    sys = str(system or "").strip().lower()
    if sys not in {"jenkins", "sonar", "nexus", "gitlab"}:
        raise ValueError("Invalid system")
    _ensure_project_defaults(pid)
    return PROJECTS_DIR / pid / "api" / f"{sys}.json"


@app.get("/api/projects/<project_id>/api/<system>")
def api_project_api_get(project_id: str, system: str):
    _ensure_work_layout()
    path = _project_api_path(project_id, system)
    payload = _load_json(path, {})
    return jsonify({"path": str(path), "config": payload if isinstance(payload, dict) else {}})


@app.put("/api/projects/<project_id>/api/<system>")
def api_project_api_put(project_id: str, system: str):
    _ensure_work_layout()
    path = _project_api_path(project_id, system)
    body = request.get_json(silent=True) or {}
    payload = body.get("config") if isinstance(body.get("config"), dict) else body
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    _save_json(path, payload)
    return jsonify({"ok": True, "path": str(path)})


def _nexus_effective_cfg(project_cfg: dict) -> dict:
    nexus_cfg = project_cfg.get("nexus") if isinstance(project_cfg.get("nexus"), dict) else {}
    provider = str(nexus_cfg.get("provider") or "auto").strip().lower()
    if provider == "real":
        return nexus_cfg
    if provider == "mock":
        mock_cfg = nexus_cfg.get("mock") if isinstance(nexus_cfg.get("mock"), dict) else {}
        out = dict(nexus_cfg)
        out["base_url"] = str(mock_cfg.get("base_url") or "").rstrip("/")
        out["auth"] = {}
        return out
    base_url = str(nexus_cfg.get("base_url") or "").rstrip("/")
    if base_url and _can_connect_url(base_url):
        return nexus_cfg
    mock_cfg = nexus_cfg.get("mock") if isinstance(nexus_cfg.get("mock"), dict) else {}
    out = dict(nexus_cfg)
    out["base_url"] = str(mock_cfg.get("base_url") or "").rstrip("/")
    out["auth"] = {}
    return out


def _nexus_status(nexus_cfg: dict) -> dict:
    base_url = str(nexus_cfg.get("base_url") or "").rstrip("/")
    if not base_url:
        return {"configured": False, "reason": "nexus.base_url is missing"}
    auth_cfg = nexus_cfg.get("auth") if isinstance(nexus_cfg.get("auth"), dict) else {}
    user = str(auth_cfg.get("user") or "").strip()
    password_env = str(auth_cfg.get("password_env") or "").strip()
    password_value = str(auth_cfg.get("password_value") or "").strip()
    headers: dict[str, str] = {}
    if user and (password_env or password_value):
        password = _resolve_secret(password_env, password_value, label="nexus password")
        headers["authorization"] = _basic_auth_header(user, password or "")
    url = base_url.rstrip("/") + "/service/rest/v1/status"
    try:
        data = _http_json(url, headers=headers, timeout=5) or {}
        return {"configured": True, "url": url, "status": data}
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "url": url, "error": str(e)}


def _nexus_headers(nexus_cfg: dict) -> dict[str, str]:
    auth_cfg = nexus_cfg.get("auth") if isinstance(nexus_cfg.get("auth"), dict) else {}
    user = str(auth_cfg.get("user") or "").strip()
    password_env = str(auth_cfg.get("password_env") or "").strip()
    password_value = str(auth_cfg.get("password_value") or "").strip()
    if not user or not (password_env or password_value):
        return {}
    password = _resolve_secret(password_env, password_value, label="nexus password")
    return {"authorization": _basic_auth_header(user, password or "")}


def _nexus_get(nexus_cfg: dict, path: str, query: dict | None = None) -> object:
    base_url = str(nexus_cfg.get("base_url") or "").rstrip("/")
    if not base_url:
        raise ValueError("nexus.base_url is missing")
    q = ""
    if query:
        q = "?" + urllib.parse.urlencode({k: str(v) for k, v in query.items() if v is not None})
    url = base_url + path + q
    headers = _nexus_headers(nexus_cfg)
    return _http_json(url, headers=headers, timeout=10) or {}


def _gitlab_effective_cfg(project_cfg: dict) -> dict:
    gitlab_cfg = project_cfg.get("gitlab") if isinstance(project_cfg.get("gitlab"), dict) else {}
    provider = str(gitlab_cfg.get("provider") or "auto").strip().lower()
    if provider == "real":
        return gitlab_cfg
    if provider == "mock":
        mock_cfg = gitlab_cfg.get("mock") if isinstance(gitlab_cfg.get("mock"), dict) else {}
        out = dict(gitlab_cfg)
        out["base_url"] = str(mock_cfg.get("base_url") or "").rstrip("/")
        out["token_value"] = str(mock_cfg.get("token_value") or "")
        return out
    base_url = str(gitlab_cfg.get("base_url") or "").rstrip("/")
    if base_url:
        return gitlab_cfg
    mock_cfg = gitlab_cfg.get("mock") if isinstance(gitlab_cfg.get("mock"), dict) else {}
    out = dict(gitlab_cfg)
    out["base_url"] = str(mock_cfg.get("base_url") or "").rstrip("/")
    out["token_value"] = str(mock_cfg.get("token_value") or "")
    return out


def _gitlab_headers(gitlab_cfg: dict) -> dict[str, str]:
    token_env = str(gitlab_cfg.get("token_env") or "").strip()
    token_value = str(gitlab_cfg.get("token_value") or "").strip()
    token = ""
    if token_value:
        token = token_value
    elif token_env:
        token = os.environ.get(token_env, "")
    if not token:
        return {}
    return {"private-token": token}


def _gitlab_version(gitlab_cfg: dict) -> dict:
    base_url = str(gitlab_cfg.get("base_url") or "").rstrip("/")
    if not base_url:
        return {"configured": False, "reason": "gitlab.base_url is missing"}
    url = base_url + "/api/v4/version"
    try:
        data = _http_json(url, headers=_gitlab_headers(gitlab_cfg), timeout=5) or {}
        return {"configured": True, "url": url, "data": data}
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "url": url, "error": str(e)}


def _gitlab_query_dict(template: object, vars: dict[str, object] | None = None, extra: dict[str, object] | None = None) -> dict[str, str]:
    out: dict[str, str] = {}
    q = str(template or "").strip()
    if q:
        rendered = _render_path(q, {str(k): str(v) for k, v in (vars or {}).items()})
        for k, v in urllib.parse.parse_qsl(rendered, keep_blank_values=False):
            ks = str(k).strip()
            vs = str(v).strip()
            if ks and vs:
                out[ks] = vs
    for k, v in (extra or {}).items():
        ks = str(k).strip()
        vs = str(v).strip()
        if ks and vs:
            out[ks] = vs
    return out


def _gitlab_api_get(gitlab_cfg: dict, endpoint_name: str, path_vars: dict[str, object] | None = None, extra_query: dict[str, object] | None = None) -> dict:
    base_url = str(gitlab_cfg.get("base_url") or "").rstrip("/")
    if not base_url:
        raise ValueError("gitlab.base_url is missing")
    ep = _endpoint_def(gitlab_cfg, endpoint_name)
    path_tpl = str(ep.get("path") or "").strip()
    if not path_tpl:
        raise ValueError(f"Missing gitlab endpoint: {endpoint_name}")
    encoded_vars = {str(k): urllib.parse.quote(str(v), safe="") for k, v in (path_vars or {}).items() if str(v).strip()}
    path = _render_path(path_tpl, encoded_vars)
    query = _gitlab_query_dict(ep.get("query"), path_vars, extra_query)
    url = base_url.rstrip("/") + "/" + path.lstrip("/")
    if query:
        url += "?" + urllib.parse.urlencode(query)
    data = _http_json(url, headers=_gitlab_headers(gitlab_cfg), timeout=10)
    return {"url": url, "data": data}


def _gitlab_project_query_args() -> tuple[str, dict[str, str]]:
    gitlab_project_id = str(request.args.get("gitlabProjectId") or request.args.get("gitlab_project_id") or "").strip()
    if not gitlab_project_id:
        raise ValueError("Missing gitlabProjectId")
    common: dict[str, str] = {}
    for key in ["page", "per_page", "search", "ref", "path", "state", "status", "scope"]:
        val = str(request.args.get(key) or "").strip()
        if val:
            common[key] = val
    return gitlab_project_id, common


@app.get("/api/projects/<project_id>/nexus/repositories")
def api_nexus_repositories(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    cfg = _nexus_effective_cfg(effective)
    data = _nexus_get(cfg, "/service/rest/v1/repositories")
    return jsonify({"projectId": pid, "items": data if isinstance(data, list) else []})


@app.get("/api/projects/<project_id>/nexus/components")
def api_nexus_components(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    repo = str(request.args.get("repository") or "").strip()
    if not repo:
        raise ValueError("Missing repository")
    page_size = int(request.args.get("pageSize") or "20")
    page_size = min(max(page_size, 1), 200)
    effective = _effective_project_config({}, pid)
    cfg = _nexus_effective_cfg(effective)
    data = _nexus_get(cfg, "/service/rest/v1/components", {"repository": repo, "pageSize": page_size})
    return jsonify({"projectId": pid, "repository": repo, "data": data if isinstance(data, dict) else {}})


@app.get("/api/projects/<project_id>/gitlab/version")
def api_gitlab_version(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    cfg = _gitlab_effective_cfg(effective)
    return jsonify({"projectId": pid, "gitlab": _gitlab_version(cfg)})


@app.get("/api/projects/<project_id>/gitlab/projects")
def api_gitlab_projects(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    cfg = _gitlab_effective_cfg(effective)
    extra: dict[str, str] = {}
    for key in ["search", "page", "per_page", "membership", "owned", "simple"]:
        val = str(request.args.get(key) or "").strip()
        if val:
            extra[key] = val
    res = _gitlab_api_get(cfg, "projects", extra_query=extra)
    return jsonify({"projectId": pid, "url": res["url"], "items": res["data"] if isinstance(res["data"], list) else []})


@app.get("/api/projects/<project_id>/gitlab/project")
def api_gitlab_project(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    cfg = _gitlab_effective_cfg(effective)
    gitlab_project_id, _common = _gitlab_project_query_args()
    res = _gitlab_api_get(cfg, "project", {"project_id": gitlab_project_id})
    return jsonify({"projectId": pid, "gitlabProjectId": gitlab_project_id, "url": res["url"], "data": res["data"] if isinstance(res["data"], dict) else {}})


@app.get("/api/projects/<project_id>/gitlab/branches")
def api_gitlab_branches(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    cfg = _gitlab_effective_cfg(effective)
    gitlab_project_id, common = _gitlab_project_query_args()
    res = _gitlab_api_get(cfg, "branches", {"project_id": gitlab_project_id}, common)
    return jsonify({"projectId": pid, "gitlabProjectId": gitlab_project_id, "url": res["url"], "items": res["data"] if isinstance(res["data"], list) else []})


@app.get("/api/projects/<project_id>/gitlab/merge_requests")
def api_gitlab_merge_requests(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    cfg = _gitlab_effective_cfg(effective)
    gitlab_project_id, common = _gitlab_project_query_args()
    res = _gitlab_api_get(cfg, "mergeRequests", {"project_id": gitlab_project_id}, common)
    return jsonify({"projectId": pid, "gitlabProjectId": gitlab_project_id, "url": res["url"], "items": res["data"] if isinstance(res["data"], list) else []})


@app.get("/api/projects/<project_id>/gitlab/pipelines")
def api_gitlab_pipelines(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    cfg = _gitlab_effective_cfg(effective)
    gitlab_project_id, common = _gitlab_project_query_args()
    res = _gitlab_api_get(cfg, "pipelines", {"project_id": gitlab_project_id}, common)
    return jsonify({"projectId": pid, "gitlabProjectId": gitlab_project_id, "url": res["url"], "items": res["data"] if isinstance(res["data"], list) else []})


@app.get("/api/projects/<project_id>/gitlab/jobs")
def api_gitlab_jobs(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    cfg = _gitlab_effective_cfg(effective)
    gitlab_project_id, common = _gitlab_project_query_args()
    pipeline_id = str(request.args.get("pipelineId") or request.args.get("pipeline_id") or "").strip()
    if pipeline_id:
        res = _gitlab_api_get(cfg, "pipelineJobs", {"project_id": gitlab_project_id, "pipeline_id": pipeline_id}, common)
    else:
        res = _gitlab_api_get(cfg, "jobs", {"project_id": gitlab_project_id}, common)
    return jsonify({"projectId": pid, "gitlabProjectId": gitlab_project_id, "pipelineId": pipeline_id, "url": res["url"], "items": res["data"] if isinstance(res["data"], list) else []})


@app.get("/api/projects/<project_id>/gitlab/ai/summary")
def api_gitlab_ai_summary(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    if not _llm_is_configured():
        return jsonify({"enabled": False, "reason": "LLM is not configured"})

    try:
        cfg = _gitlab_effective_cfg(effective)
        gitlab_project_id, common = _gitlab_project_query_args()
        per_page = str(request.args.get("per_page") or "50").strip()
        page = str(request.args.get("page") or "1").strip()

        branches = _gitlab_api_get(cfg, "branches", {"project_id": gitlab_project_id}, {**common, "per_page": per_page, "page": page})
        pipelines = _gitlab_api_get(cfg, "pipelines", {"project_id": gitlab_project_id}, {**common, "per_page": per_page, "page": page})
        merge_requests = _gitlab_api_get(cfg, "mergeRequests", {"project_id": gitlab_project_id}, {**common, "per_page": per_page, "page": page, "state": "opened"})
        project = _gitlab_api_get(cfg, "project", {"project_id": gitlab_project_id})

        payload = {
            "project": {"id": pid, "name": str(effective.get("name") or pid)},
            "gitlab": {
                "gitlabProjectId": gitlab_project_id,
                "project": project.get("data") if isinstance(project.get("data"), dict) else {},
                "branches": (branches.get("data") if isinstance(branches.get("data"), list) else [])[:120],
                "pipelines": (pipelines.get("data") if isinstance(pipelines.get("data"), list) else [])[:120],
                "mergeRequests": (merge_requests.get("data") if isinstance(merge_requests.get("data"), list) else [])[:120],
            },
        }

        content = _llm_chat(
            [
                {
                    "role": "system",
                    "content": "你是 GitLab 工程效率与分支策略分析助手。请用中文输出：一句话结论 + 3 条建议，重点关注分支命名/主干策略、合并请求治理、流水线频率与稳定性。",
                },
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            max_tokens=420,
        )
        return jsonify({"enabled": True, "text": content})
    except Exception as e:  # noqa: BLE001
        return jsonify({"enabled": False, "error": str(e)})


@app.post("/api/projects/<project_id>/nexus/ai/summary")
def api_nexus_ai_summary(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)
    cfg = _nexus_effective_cfg(effective)
    repos = _nexus_get(cfg, "/service/rest/v1/repositories")
    items = repos if isinstance(repos, list) else []
    by_format: dict[str, int] = {}
    by_type: dict[str, int] = {}
    for r in items:
        if not isinstance(r, dict):
            continue
        fmt = str(r.get("format") or "unknown")
        typ = str(r.get("type") or "unknown")
        by_format[fmt] = by_format.get(fmt, 0) + 1
        by_type[typ] = by_type.get(typ, 0) + 1
    ai: dict = {"enabled": False}
    if request.args.get("llm", "1") != "0":
        if not _llm_is_configured():
            ai = {"enabled": False, "reason": "LLM is not configured"}
        else:
            try:
                prompt = {
                    "projectId": pid,
                    "repositories": len(items),
                    "byFormat": by_format,
                    "byType": by_type,
                    "examples": [
                        {"name": str(r.get("name") or ""), "format": str(r.get("format") or ""), "type": str(r.get("type") or "")}
                        for r in items[:15]
                        if isinstance(r, dict)
                    ],
                }
                content = _llm_chat(
                    [
                        {"role": "system", "content": "你是 DevOps 与制品仓库（Nexus）专家，输出清晰、可执行的建议。"},
                        {
                            "role": "user",
                            "content": "基于以下 Nexus 仓库信息，给出：1) 当前仓库结构总结 2) 风险点 3) 建议的治理动作（命名、权限、清理、保留策略、代理/私服分层）。\n\n"
                            + json.dumps(prompt, ensure_ascii=False),
                        },
                    ],
                    max_tokens=700,
                )
                ai = {"enabled": True, "text": content}
            except Exception as e:  # noqa: BLE001
                ai = {"enabled": False, "error": str(e)}

    return jsonify({"projectId": pid, "repositories": len(items), "byFormat": by_format, "byType": by_type, "ai": ai})


@app.post("/api/projects/<project_id>/nexus/ai/repository-report")
def api_nexus_ai_repository_report(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    repo = str(request.args.get("repository") or "").strip()
    if not repo:
        raise ValueError("Missing repository")
    page_size = int(request.args.get("pageSize") or "50")
    page_size = min(max(page_size, 1), 200)
    effective = _effective_project_config({}, pid)
    cfg = _nexus_effective_cfg(effective)
    data = _nexus_get(cfg, "/service/rest/v1/components", {"repository": repo, "pageSize": page_size})
    items = data.get("items") if isinstance(data, dict) else []
    sample = items[:30] if isinstance(items, list) else []
    ai: dict = {"enabled": False}
    if request.args.get("llm", "1") != "0":
        if not _llm_is_configured():
            ai = {"enabled": False, "reason": "LLM is not configured"}
        else:
            try:
                prompt = {"projectId": pid, "repository": repo, "sample": sample}
                content = _llm_chat(
                    [
                        {"role": "system", "content": "你是 DevOps 与制品仓库（Nexus）专家，擅长治理建议与问题定位。"},
                        {
                            "role": "user",
                            "content": "对这个仓库的组件样本做分析，输出：1) 主要坐标/包类型 2) 版本分布/异常 3) 可能的重复与污染风险 4) 建议的清理与保留策略。\n\n"
                            + json.dumps(prompt, ensure_ascii=False),
                        },
                    ],
                    max_tokens=800,
                )
                ai = {"enabled": True, "text": content}
            except Exception as e:  # noqa: BLE001
                ai = {"enabled": False, "error": str(e)}
    return jsonify({"projectId": pid, "repository": repo, "data": data if isinstance(data, dict) else {}, "ai": ai})


@app.post("/api/projects/<project_id>/connectivity/test")
def api_connectivity_test(project_id: str):
    _ensure_work_layout()
    pid = _normalize_project_id(project_id)
    effective = _effective_project_config({}, pid)

    jenkins_cfg = _jenkins_effective_cfg(effective)
    jenkins_data = _jenkins_jobs_last_builds(effective, jenkins_cfg)
    jenkins_ok = bool(jenkins_data.get("configured")) and (int(jenkins_data.get("okJobs") or 0) > 0 or int(jenkins_data.get("totalJobs") or 0) == 0)

    sonar_cfg = _sonar_effective_cfg(effective)
    sonar_data = _sonar_multi_fetch(effective, sonar_cfg)
    sonar_ok = bool(sonar_data.get("configured"))

    nexus_cfg = _nexus_effective_cfg(effective)
    nexus_data = _nexus_status(nexus_cfg)
    nexus_ok = bool(nexus_data.get("configured")) and not nexus_data.get("error")

    gitlab_cfg = _gitlab_effective_cfg(effective)
    gitlab_data = _gitlab_version(gitlab_cfg)
    gitlab_ok = bool(gitlab_data.get("configured")) and not gitlab_data.get("error")

    j_auth = jenkins_cfg.get("auth") if isinstance(jenkins_cfg.get("auth"), dict) else {}
    jenkins_summary = {
        "provider": str(jenkins_cfg.get("provider") or "auto"),
        "base_url": str(jenkins_cfg.get("base_url") or ""),
        "jenkins_jobs": effective.get("jenkins_jobs") if isinstance(effective.get("jenkins_jobs"), list) else [],
        "job_name": str(jenkins_cfg.get("job_name") or ""),
        "user": str(j_auth.get("user") or ""),
        "token_env": str(j_auth.get("token_env") or ""),
        "mock_base_url": str(((jenkins_cfg.get("mock") or {}) if isinstance(jenkins_cfg.get("mock"), dict) else {}).get("base_url") or ""),
    }
    sonar_summary = {
        "provider": str(sonar_cfg.get("provider") or "auto"),
        "enabled": bool(sonar_cfg.get("enabled")),
        "base_url": str(sonar_cfg.get("base_url") or ""),
        "sonar_project_ids": effective.get("sonar_project_ids") if isinstance(effective.get("sonar_project_ids"), list) else [],
        "project_key": str(sonar_cfg.get("project_key") or ""),
        "token_env": str(sonar_cfg.get("token_env") or ""),
        "mock_base_url": str(((sonar_cfg.get("mock") or {}) if isinstance(sonar_cfg.get("mock"), dict) else {}).get("base_url") or ""),
    }
    n_auth = nexus_cfg.get("auth") if isinstance(nexus_cfg.get("auth"), dict) else {}
    nexus_summary = {
        "provider": str(nexus_cfg.get("provider") or "auto"),
        "base_url": str(nexus_cfg.get("base_url") or ""),
        "user": str(n_auth.get("user") or ""),
        "password_env": str(n_auth.get("password_env") or ""),
        "mock_base_url": str(((nexus_cfg.get("mock") or {}) if isinstance(nexus_cfg.get("mock"), dict) else {}).get("base_url") or ""),
    }
    gitlab_summary = {
        "provider": str(gitlab_cfg.get("provider") or "auto"),
        "base_url": str(gitlab_cfg.get("base_url") or ""),
        "token_env": str(gitlab_cfg.get("token_env") or ""),
        "mock_base_url": str(((gitlab_cfg.get("mock") or {}) if isinstance(gitlab_cfg.get("mock"), dict) else {}).get("base_url") or ""),
    }
    llm = _llm_connectivity()

    return jsonify(
        {
            "projectId": pid,
            "llm": {"ok": bool(llm.get("ok")), "detail": llm, "config": {"api_base": _llm_config().get("api_base"), "model": _llm_config().get("model"), "api_key_env": _llm_config().get("api_key_env")}},
            "jenkins": {"ok": jenkins_ok, "config": jenkins_summary, "detail": jenkins_data},
            "sonar": {"ok": sonar_ok, "config": sonar_summary, "detail": sonar_data},
            "nexus": {"ok": nexus_ok, "config": nexus_summary, "detail": nexus_data},
            "gitlab": {"ok": gitlab_ok, "config": gitlab_summary, "detail": gitlab_data},
        }
    )


def _jenkins_connectivity(cfg: dict) -> dict:
    provider = str(cfg.get("provider") or "auto").strip().lower()
    base_url = str(cfg.get("base_url") or "").rstrip("/")
    mock_cfg = cfg.get("mock") if isinstance(cfg.get("mock"), dict) else {}
    mock_base = str(mock_cfg.get("base_url") or "").rstrip("/")

    use_mock = provider == "mock"
    if provider == "auto" and base_url and _can_connect_url(base_url):
        use_mock = False
    if not base_url:
        use_mock = True

    url = ""
    headers: dict[str, str] = {}
    if use_mock:
        if not mock_base:
            return {"configured": False, "reason": "jenkins.mock.base_url is missing"}
        url = mock_base.rstrip("/") + "/api/json"
    else:
        if not base_url:
            return {"configured": False, "reason": "jenkins.base_url is missing"}
        try:
            user, token = _jenkins_auth_parts(cfg)
        except ValueError as e:
            return {"configured": False, "reason": str(e)}
        headers["authorization"] = _basic_auth_header(user, token)
        url = base_url.rstrip("/") + "/api/json"

    try:
        data = _http_json(url, headers=headers, timeout=5) or {}
        return {"configured": True, "url": url, "ok": True, "data": data}
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "url": url, "ok": False, "error": str(e)}


def _sonar_connectivity(cfg: dict) -> dict:
    if not cfg.get("enabled", True):
        return {"configured": False, "reason": "sonar.enabled is false"}
    provider = str(cfg.get("provider") or "auto").strip().lower()
    base_url = str(cfg.get("base_url") or "").rstrip("/")
    mock_cfg = cfg.get("mock") if isinstance(cfg.get("mock"), dict) else {}
    mock_base = str(mock_cfg.get("base_url") or "").rstrip("/")
    token_env = str(cfg.get("token_env") or "").strip()
    token_value = str(cfg.get("token_value") or "").strip()

    use_mock = provider == "mock"
    if provider == "auto" and base_url and _can_connect_url(base_url):
        use_mock = False
    if not base_url:
        use_mock = True

    url = ""
    headers: dict[str, str] = {}
    if use_mock:
        if not mock_base:
            return {"configured": False, "reason": "sonar.mock.base_url is missing"}
        url = mock_base.rstrip("/") + "/api/system/status"
    else:
        if not base_url:
            return {"configured": False, "reason": "sonar.base_url is missing"}
        if token_env or token_value:
            try:
                token = _resolve_secret(token_env, token_value, label="sonar token")
            except ValueError as e:
                return {"configured": False, "reason": str(e)}
            headers["authorization"] = _basic_auth_header(token, "")
        url = base_url.rstrip("/") + "/api/system/status"

    try:
        data = _http_json(url, headers=headers, timeout=5) or {}
        return {"configured": True, "url": url, "ok": True, "data": data}
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "url": url, "ok": False, "error": str(e)}


def _nexus_connectivity(cfg: dict) -> dict:
    provider = str(cfg.get("provider") or "auto").strip().lower()
    base_url = str(cfg.get("base_url") or "").rstrip("/")
    mock_cfg = cfg.get("mock") if isinstance(cfg.get("mock"), dict) else {}
    mock_base = str(mock_cfg.get("base_url") or "").rstrip("/")

    use_mock = provider == "mock"
    if provider == "auto" and base_url and _can_connect_url(base_url):
        use_mock = False
    if not base_url:
        use_mock = True

    url = ""
    headers: dict[str, str] = {}
    if use_mock:
        if not mock_base:
            return {"configured": False, "reason": "nexus.mock.base_url is missing"}
        url = mock_base.rstrip("/") + "/service/rest/v1/status"
    else:
        if not base_url:
            return {"configured": False, "reason": "nexus.base_url is missing"}
        auth_cfg = cfg.get("auth") if isinstance(cfg.get("auth"), dict) else {}
        user = str(auth_cfg.get("user") or "").strip()
        password_env = str(auth_cfg.get("password_env") or "").strip()
        password_value = str(auth_cfg.get("password_value") or "").strip()
        if user and (password_env or password_value):
            password = _resolve_secret(password_env, password_value, label="nexus password")
            headers["authorization"] = _basic_auth_header(user, password or "")
        url = base_url.rstrip("/") + "/service/rest/v1/status"

    try:
        data = _http_json(url, headers=headers, timeout=5) or {}
        return {"configured": True, "url": url, "ok": True, "data": data}
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "url": url, "ok": False, "error": str(e)}


def _gitlab_connectivity(cfg: dict) -> dict:
    provider = str(cfg.get("provider") or "auto").strip().lower()
    base_url = str(cfg.get("base_url") or "").rstrip("/")
    mock_cfg = cfg.get("mock") if isinstance(cfg.get("mock"), dict) else {}
    mock_base = str(mock_cfg.get("base_url") or "").rstrip("/")
    token_env = str(cfg.get("token_env") or "").strip()
    token_value = str(cfg.get("token_value") or "").strip()

    use_mock = provider == "mock"
    if provider == "auto" and base_url and _can_connect_url(base_url):
        use_mock = False
    if not base_url:
        use_mock = True

    url = ""
    headers: dict[str, str] = {}
    if use_mock:
        if not mock_base:
            return {"configured": False, "reason": "gitlab.mock.base_url is missing"}
        url = mock_base.rstrip("/") + "/api/v4/version"
    else:
        if not base_url:
            return {"configured": False, "reason": "gitlab.base_url is missing"}
        if token_env or token_value:
            token = _resolve_secret(token_env, token_value, label="gitlab token")
            headers["private-token"] = token
        url = base_url.rstrip("/") + "/api/v4/version"

    try:
        data = _http_json(url, headers=headers, timeout=5) or {}
        return {"configured": True, "url": url, "ok": True, "data": data}
    except Exception as e:  # noqa: BLE001
        return {"configured": True, "url": url, "ok": False, "error": str(e)}


@app.post("/api/connectivity/test")
def api_connectivity_test_global():
    _ensure_work_layout()
    llm = _llm_connectivity()

    global_jenkins = _load_global_api_config("jenkins")
    global_sonar = _load_global_api_config("sonar")
    global_nexus = _load_global_api_config("nexus")
    global_gitlab = _load_global_api_config("gitlab")

    jenkins_cfg = global_jenkins if isinstance(global_jenkins, dict) else {}
    sonar_cfg = global_sonar if isinstance(global_sonar, dict) else {}
    nexus_cfg = global_nexus if isinstance(global_nexus, dict) else {}
    gitlab_cfg = global_gitlab if isinstance(global_gitlab, dict) else {}

    j_detail = _jenkins_connectivity(jenkins_cfg)
    s_detail = _sonar_connectivity(sonar_cfg)
    n_detail = _nexus_connectivity(nexus_cfg)
    g_detail = _gitlab_connectivity(gitlab_cfg)

    return jsonify(
        {
            "llm": {"ok": bool(llm.get("ok")), "detail": llm, "config": {"api_base": _llm_config().get("api_base"), "model": _llm_config().get("model"), "api_key_env": _llm_config().get("api_key_env")}},
            "jenkins": {"ok": bool(j_detail.get("ok")), "config": {"base_url": str(jenkins_cfg.get("base_url") or ""), "provider": str(jenkins_cfg.get("provider") or "auto")}, "detail": j_detail},
            "sonar": {"ok": bool(s_detail.get("ok")), "config": {"base_url": str(sonar_cfg.get("base_url") or ""), "provider": str(sonar_cfg.get("provider") or "auto"), "enabled": bool(sonar_cfg.get("enabled", True))}, "detail": s_detail},
            "nexus": {"ok": bool(n_detail.get("ok")), "config": {"base_url": str(nexus_cfg.get("base_url") or ""), "provider": str(nexus_cfg.get("provider") or "auto")}, "detail": n_detail},
            "gitlab": {"ok": bool(g_detail.get("ok")), "config": {"base_url": str(gitlab_cfg.get("base_url") or ""), "provider": str(gitlab_cfg.get("provider") or "auto")}, "detail": g_detail},
        }
    )


@app.get("/api/config")
def api_config():
    _ensure_work_layout()
    project_id = _project_id_from_request({})
    effective = _effective_project_config({}, project_id)

    jenkins_cfg = effective.get("jenkins") if isinstance(effective.get("jenkins"), dict) else {}
    jenkins_mode = str(jenkins_cfg.get("provider") or "auto").strip().lower()
    if jenkins_mode == "real":
        jenkins_provider = "real"
    elif jenkins_mode == "mock":
        jenkins_provider = "mock"
    else:
        base_url = str(jenkins_cfg.get("base_url") or "").rstrip("/")
        jenkins_provider = "real" if (_jenkins_is_real_configured(jenkins_cfg) and _can_connect_url(base_url)) else "mock"

    sonar_cfg = effective.get("sonar") if isinstance(effective.get("sonar"), dict) else {}
    if not sonar_cfg.get("enabled"):
        sonar_provider = "disabled"
    else:
        sonar_mode = str(sonar_cfg.get("provider") or "auto").strip().lower()
        if sonar_mode == "real":
            sonar_provider = "real"
        elif sonar_mode == "mock":
            sonar_provider = "mock"
        else:
            base_url = str(sonar_cfg.get("base_url") or "").rstrip("/")
            sonar_provider = "real" if (_sonar_is_real_configured(sonar_cfg) and _can_connect_url(base_url)) else "mock"

    nexus_cfg = effective.get("nexus") if isinstance(effective.get("nexus"), dict) else {}
    nexus_mode = str(nexus_cfg.get("provider") or "auto").strip().lower()
    if nexus_mode == "real":
        nexus_provider = "real"
    elif nexus_mode == "mock":
        nexus_provider = "mock"
    else:
        base_url = str(nexus_cfg.get("base_url") or "").rstrip("/")
        nexus_provider = "real" if (bool(base_url) and _can_connect_url(base_url)) else "mock"

    gitlab_cfg = effective.get("gitlab") if isinstance(effective.get("gitlab"), dict) else {}
    gitlab_mode = str(gitlab_cfg.get("provider") or "auto").strip().lower()
    if gitlab_mode == "real":
        gitlab_provider = "real"
    elif gitlab_mode == "mock":
        gitlab_provider = "mock"
    else:
        base_url = str(gitlab_cfg.get("base_url") or "").rstrip("/")
        gitlab_provider = "real" if (bool(base_url) and _can_connect_url(base_url)) else "mock"

    return jsonify(
        {
            "llmConfigPath": str(LLM_JSON_PATH),
            "projectsPath": str(PROJECTS_PATH),
            "projectId": str(effective.get("id") or project_id),
            "projectName": str(effective.get("name") or project_id),
            "repoRoot": _repo_root_label(effective),
            "providers": {
                "jenkins": jenkins_provider,
                "sonar": sonar_provider,
                "nexus": nexus_provider,
                "gitlab": gitlab_provider,
            },
        }
    )


@app.get("/api/jenkins/lastBuild")
def api_jenkins_last_build():
    _ensure_work_layout()
    project_id = _project_id_from_request({})
    effective = _effective_project_config({}, project_id)
    return jsonify(_jenkins_last_build(_jenkins_effective_cfg(effective)))


@app.get("/api/ai/jenkins/summary")
def api_ai_jenkins_summary():
    _ensure_work_layout()
    project_id = _project_id_from_request({})
    effective = _effective_project_config({}, project_id)
    if not _llm_is_configured():
        return jsonify({"enabled": False, "reason": "LLM is not configured"})

    pid = str(effective.get("id") or project_id)
    items = _read_audit_lines(_push_scan_audit_path(pid), 200)
    if len(items) < 200:
        legacy = AUDIT_DIR / _normalize_project_id(pid) / "push-scan.jsonl"
        more = _read_audit_lines(legacy, 200)
        seen: set[str] = set()
        merged: list[dict] = []
        for it in items + more:
            key = json.dumps(it, sort_keys=True, ensure_ascii=False)
            if key in seen:
                continue
            seen.add(key)
            merged.append(it)
            if len(merged) >= 200:
                break
        items = merged

    total = 0
    success = 0
    building = 0
    last_ts = 0
    for it in items:
        if not isinstance(it, dict):
            continue
        j = it.get("jenkins") if isinstance(it.get("jenkins"), dict) else {}
        if not isinstance(j, dict):
            continue
        total += 1
        if j.get("building"):
            building += 1
        r = str(j.get("result") or "").strip().upper()
        if r == "SUCCESS":
            success += 1
        ts = _parse_audit_ts(it.get("ts"))
        if ts and ts > last_ts:
            last_ts = ts

    success_rate = (success / total) if total else None

    payload = {
        "project": {"id": pid, "name": str(effective.get("name") or pid)},
        "jenkins": _jenkins_last_build(_jenkins_effective_cfg(effective)),
        "pushScan": {"count": total, "success": success, "building": building, "successRate": success_rate, "lastTs": last_ts or None},
    }

    content = _llm_chat(
        [
            {"role": "system", "content": "你是 Jenkins 集成分析助手。请用中文输出：一句话结论 + 3 条建议。不要输出多余的前后缀。"},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        max_tokens=260,
    )
    return jsonify({"enabled": True, "text": content})


@app.get("/api/ai/sonar/summary")
def api_ai_sonar_summary():
    _ensure_work_layout()
    project_id = _project_id_from_request({})
    effective = _effective_project_config({}, project_id)
    if not _llm_is_configured():
        return jsonify({"enabled": False, "reason": "LLM is not configured"})

    sonar = _sonar_fetch(_sonar_effective_cfg(effective))
    pid = str(effective.get("id") or project_id)
    items = _read_audit_lines(_push_scan_audit_path(pid), 120)
    if len(items) < 120:
        legacy = AUDIT_DIR / _normalize_project_id(pid) / "push-scan.jsonl"
        more = _read_audit_lines(legacy, 120)
        seen: set[str] = set()
        merged: list[dict] = []
        for it in items + more:
            key = json.dumps(it, sort_keys=True, ensure_ascii=False)
            if key in seen:
                continue
            seen.add(key)
            merged.append(it)
            if len(merged) >= 120:
                break
        items = merged

    qg_counts: dict[str, int] = {}
    for it in items:
        if not isinstance(it, dict):
            continue
        s = it.get("sonar") if isinstance(it.get("sonar"), dict) else {}
        gate = str((s or {}).get("qualityGate") or "").strip().upper()
        if gate:
            qg_counts[gate] = qg_counts.get(gate, 0) + 1

    payload = {
        "project": {"id": pid, "name": str(effective.get("name") or pid)},
        "sonar": sonar,
        "history": {"count": len(items), "qualityGateCounts": qg_counts},
    }
    content = _llm_chat(
        [
            {"role": "system", "content": "你是 SonarQube 质量分析助手。请用中文输出：一句话结论 + 3 条建议。"},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        max_tokens=320,
    )
    return jsonify({"enabled": True, "text": content})


@app.get("/api/sonar/summary")
def api_sonar_summary():
    _ensure_work_layout()
    project_id = _project_id_from_request({})
    effective = _effective_project_config({}, project_id)
    return jsonify(_sonar_fetch(_sonar_effective_cfg(effective)))


@app.post("/api/actions/push-scan")
def api_action_push_scan():
    _ensure_work_layout()
    project_id = _project_id_from_request({})
    effective = _effective_project_config({}, project_id)
    jenkins_cfg = _jenkins_effective_cfg(effective)
    params = jenkins_cfg.get("parameters") if isinstance(jenkins_cfg.get("parameters"), dict) else {}
    git_branch = str(params.get("GIT_BRANCH") or "").strip() or None
    trigger = _jenkins_trigger(jenkins_cfg, git_branch=git_branch, git_commit=None)
    build = {"buildUrl": None, "result": None, "building": None}
    if jenkins_cfg.get("wait_for_completion"):
        build = _jenkins_wait(
            auth=trigger["auth"],
            queue_url=trigger["queueUrl"],
            poll_interval=int(jenkins_cfg.get("poll_interval_seconds") or 5),
            timeout_seconds=int(jenkins_cfg.get("timeout_seconds") or 1800),
        )

    sonar = _sonar_fetch(_sonar_effective_cfg(effective))

    result = {
        "ts": int(time.time()),
        "project": {"id": str(effective.get("id") or project_id), "name": str(effective.get("name") or project_id)},
        "jenkins": {
            "job": trigger["jobName"],
            "triggerUrl": trigger["triggerUrl"],
            "queueUrl": trigger["queueUrl"],
            "buildUrl": build.get("buildUrl"),
            "result": build.get("result"),
            "building": build.get("building"),
        },
        "sonar": sonar,
    }
    _append_audit_line(_push_scan_audit_path(str(effective.get("id") or project_id)), result)
    return jsonify(result)


@app.get("/api/history/push-scan")
def api_history_push_scan():
    _ensure_work_layout()
    project_id = _project_id_from_request({})
    effective = _effective_project_config({}, project_id)
    limit = int(request.args.get("limit", "50"))
    pid = str(effective.get("id") or project_id)
    items = _read_audit_lines(_push_scan_audit_path(pid), limit)
    if len(items) < min(max(int(limit or 50), 1), 500):
        legacy = AUDIT_DIR / _normalize_project_id(pid) / "push-scan.jsonl"
        more = _read_audit_lines(legacy, limit)
        seen: set[str] = set()
        merged: list[dict] = []
        for it in items + more:
            key = json.dumps(it, sort_keys=True, ensure_ascii=False)
            if key in seen:
                continue
            seen.add(key)
            merged.append(it)
            if len(merged) >= min(max(int(limit or 50), 1), 500):
                break
        items = merged
    return jsonify({"count": len(items), "items": items})


@app.errorhandler(Exception)
def _handle_error(e):  # noqa: ANN001
    msg = str(e)
    if isinstance(e, ValueError):
        return jsonify({"error": msg}), 400
    return jsonify({"error": msg}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=False)
