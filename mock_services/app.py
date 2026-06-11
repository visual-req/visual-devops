import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import HTTPException


REPO_ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = REPO_ROOT / "work" / "mock" / "state.json"
PORT = int(os.environ.get("MOCK_PORT", "8788"))


def _now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _mock_hash(*parts: object) -> str:
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()


def _jenkins_job_path(job_name: str) -> str:
    return "/".join([f"job/{segment}" for segment in job_name.split("/") if segment.strip()])


def _default_repo(repo_id: str) -> dict:
    commits = [
        {
            "hash": _mock_hash(repo_id, "init"),
            "author": "Mock DevOps",
            "date": "2026-06-01T09:00:00Z",
            "subject": "feat: bootstrap mock repository",
        },
        {
            "hash": _mock_hash(repo_id, "pipeline"),
            "author": "Mock DevOps",
            "date": "2026-06-02T10:30:00Z",
            "subject": "ci: add jenkins pipeline and sonar stage",
        },
        {
            "hash": _mock_hash(repo_id, "ui"),
            "author": "Mock DevOps",
            "date": "2026-06-03T14:20:00Z",
            "subject": "feat: add dashboard project selector",
        },
    ]
    commits.reverse()
    return {
        "id": repo_id,
        "branch": "main",
        "remote": "origin",
        "dirty": False,
        "staged": False,
        "head": commits[0]["hash"],
        "commits": commits,
        "lastPush": None,
    }


def _default_build(job_name: str, number: int) -> dict:
    path = _jenkins_job_path(job_name)
    return {
        "number": number,
        "url": f"http://127.0.0.1:{PORT}/jenkins/{path}/{number}/",
        "result": "SUCCESS",
        "building": False,
        "timestamp": int(datetime(2026, 6, 3, 15, 0, tzinfo=UTC).timestamp() * 1000),
        "duration": 4200,
        "parameters": {
            "GIT_REMOTE": "origin",
            "GIT_BRANCH": "main",
            "SCAN_PROFILE": "default",
            "QUALITY_GATE": "fail",
        },
    }


def _default_state() -> dict:
    job_name = "folder/pipeline-code-scan"
    build = _default_build(job_name, 1)
    return {
        "repos": {"default": _default_repo("default")},
        "jenkins": {
            "jobs": {
                job_name: {
                    "nextBuildNumber": 2,
                    "lastBuildNumber": 1,
                    "builds": [build],
                }
            },
            "queue": {
                "1": {
                    "id": 1,
                    "url": f"http://127.0.0.1:{PORT}/jenkins/queue/item/1/",
                    "cancelled": False,
                    "executable": {"number": 1, "url": build["url"]},
                }
            },
            "nextQueueId": 2,
        },
        "sonar": {
            "projects": {
                "default": {
                    "qualityGate": "OK",
                    "metrics": {
                        "bugs": "0",
                        "vulnerabilities": "0",
                        "code_smells": "12",
                        "coverage": "87.6",
                        "duplicated_lines_density": "1.2",
                        "security_rating": "1.0",
                        "reliability_rating": "1.0",
                        "sqale_rating": "1.0",
                    },
                }
            }
        },
    }


def _load_state() -> dict:
    if not STATE_PATH.exists():
        state = _default_state()
        _save_state(state)
        return state
    text = STATE_PATH.read_text(encoding="utf-8").strip()
    if not text:
        state = _default_state()
        _save_state(state)
        return state
    return json.loads(text)


def _save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _repo(state: dict, repo_id: str) -> dict:
    repos = state.setdefault("repos", {})
    if repo_id not in repos:
        repos[repo_id] = _default_repo(repo_id)
    return repos[repo_id]


def _decode_job_name(job_path: str) -> str:
    parts = [segment for segment in job_path.split("/") if segment]
    if len(parts) % 2 != 0:
        raise ValueError(f"Invalid Jenkins job path: {job_path}")
    names: list[str] = []
    for index in range(0, len(parts), 2):
        if parts[index] != "job":
            raise ValueError(f"Invalid Jenkins job path: {job_path}")
        names.append(parts[index + 1])
    return "/".join(names)


def _job(state: dict, job_name: str) -> dict:
    jobs = state.setdefault("jenkins", {}).setdefault("jobs", {})
    if job_name not in jobs:
        jobs[job_name] = {"nextBuildNumber": 1, "lastBuildNumber": 0, "builds": []}
    return jobs[job_name]


def _sonar_project(state: dict, project_key: str) -> dict:
    projects = state.setdefault("sonar", {}).setdefault("projects", {})
    if project_key not in projects:
        projects[project_key] = {
            "qualityGate": "OK",
            "metrics": {
                "bugs": "0",
                "vulnerabilities": "0",
                "code_smells": "0",
                "coverage": "80.0",
            },
        }
    return projects[project_key]


def _git_graph(repo: dict, limit: int) -> str:
    lines: list[str] = []
    for index, commit in enumerate(repo.get("commits", [])[:limit]):
        decorate = ""
        if index == 0:
            decorate = f" (HEAD -> {repo.get('branch', 'main')}, {repo.get('remote', 'origin')}/{repo.get('branch', 'main')})"
        lines.append(f"* {str(commit.get('hash') or '')[:7]}{decorate} {commit.get('subject') or ''}")
    return "\n".join(lines)


def _create_build(state: dict, job_name: str, parameters: dict[str, str]) -> tuple[int, dict]:
    jenkins = state.setdefault("jenkins", {})
    queue = jenkins.setdefault("queue", {})
    next_queue_id = int(jenkins.get("nextQueueId") or 1)
    jenkins["nextQueueId"] = next_queue_id + 1

    job = _job(state, job_name)
    build_number = int(job.get("nextBuildNumber") or 1)
    job["nextBuildNumber"] = build_number + 1
    job["lastBuildNumber"] = build_number

    path = _jenkins_job_path(job_name)
    build = {
        "number": build_number,
        "url": f"http://127.0.0.1:{PORT}/jenkins/{path}/{build_number}/",
        "result": "SUCCESS",
        "building": False,
        "timestamp": int(datetime.now(UTC).timestamp() * 1000),
        "duration": 3500,
        "parameters": parameters,
    }
    job.setdefault("builds", []).insert(0, build)

    queue_item = {
        "id": next_queue_id,
        "url": f"http://127.0.0.1:{PORT}/jenkins/queue/item/{next_queue_id}/",
        "cancelled": False,
        "executable": {"number": build_number, "url": build["url"]},
    }
    queue[str(next_queue_id)] = queue_item
    return next_queue_id, build


app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify({"ok": True, "service": "devops-mock"})


@app.get("/git/repo/<repo_id>/status")
def git_status(repo_id: str):
    state = _load_state()
    repo = _repo(state, repo_id)
    _save_state(state)
    return jsonify(
        {
            "repoId": repo_id,
            "repoRoot": f"mock://{repo_id}",
            "isRepo": True,
            "branch": repo.get("branch", "main"),
            "head": repo.get("head"),
            "dirty": bool(repo.get("dirty")),
            "porcelain": " M mock-file.txt\n" if repo.get("dirty") else "",
        }
    )


@app.get("/git/repo/<repo_id>/log")
def git_log(repo_id: str):
    limit = min(max(int(request.args.get("limit", "50")), 1), 200)
    state = _load_state()
    repo = _repo(state, repo_id)
    _save_state(state)
    commits = repo.get("commits", [])[:limit]
    return jsonify({"repoRoot": f"mock://{repo_id}", "count": len(commits), "commits": commits})


@app.get("/git/repo/<repo_id>/graph")
def git_graph(repo_id: str):
    limit = min(max(int(request.args.get("limit", "100")), 1), 500)
    state = _load_state()
    repo = _repo(state, repo_id)
    _save_state(state)
    return Response(_git_graph(repo, limit), mimetype="text/plain; charset=utf-8")


@app.post("/git/repo/<repo_id>/add")
def git_add(repo_id: str):
    state = _load_state()
    repo = _repo(state, repo_id)
    repo["staged"] = True
    _save_state(state)
    return jsonify({"repoId": repo_id, "staged": True})


@app.post("/git/repo/<repo_id>/commit")
def git_commit(repo_id: str):
    body = request.get_json(silent=True) or {}
    message = str(body.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Missing commit message"}), 400
    state = _load_state()
    repo = _repo(state, repo_id)
    if not repo.get("dirty"):
        _save_state(state)
        return jsonify({"repoId": repo_id, "committed": False, "head": repo.get("head")})
    commit_hash = _mock_hash(repo_id, message, _now_iso(), len(repo.get("commits", [])))
    commit = {
        "hash": commit_hash,
        "author": "Mock DevOps",
        "date": _now_iso(),
        "subject": message,
    }
    repo.setdefault("commits", []).insert(0, commit)
    repo["head"] = commit_hash
    repo["dirty"] = False
    repo["staged"] = False
    _save_state(state)
    return jsonify({"repoId": repo_id, "committed": True, "head": commit_hash})


@app.post("/git/repo/<repo_id>/push")
def git_push(repo_id: str):
    body = request.get_json(silent=True) or {}
    remote = str(body.get("remote") or "origin")
    branch = str(body.get("branch") or "main")
    state = _load_state()
    repo = _repo(state, repo_id)
    repo["remote"] = remote
    repo["branch"] = branch
    repo["lastPush"] = _now_iso()
    _save_state(state)
    return jsonify(
        {
            "repoId": repo_id,
            "pushed": True,
            "remote": remote,
            "branch": branch,
            "head": repo.get("head"),
            "lastPush": repo.get("lastPush"),
        }
    )


@app.post("/jenkins/<path:job_path>/buildWithParameters")
def jenkins_build(job_path: str):
    job_name = _decode_job_name(job_path)
    parameters = {key: value for key, value in request.form.items()}
    state = _load_state()
    queue_id, _ = _create_build(state, job_name, parameters)
    _save_state(state)
    response = Response("", status=201)
    response.headers["Location"] = f"/jenkins/queue/item/{queue_id}/"
    return response


@app.get("/jenkins/api/json")
def jenkins_root():
    state = _load_state()
    jobs = state.setdefault("jenkins", {}).setdefault("jobs", {})
    out_jobs: list[dict] = []
    for job_name in sorted(jobs.keys()):
        path = _jenkins_job_path(job_name)
        out_jobs.append(
            {
                "name": job_name.split("/")[-1] if "/" in job_name else job_name,
                "fullName": job_name,
                "url": f"http://127.0.0.1:{PORT}/jenkins/{path}/",
                "color": "blue",
            }
        )
    return jsonify({"mode": "NORMAL", "nodeDescription": "mock", "jobs": out_jobs})


@app.get("/jenkins/queue/item/<int:item_id>/api/json")
def jenkins_queue_item(item_id: int):
    state = _load_state()
    queue = state.setdefault("jenkins", {}).setdefault("queue", {})
    item = queue.get(str(item_id))
    if not item:
        return jsonify({"error": f"Queue item {item_id} not found"}), 404
    return jsonify(item)


@app.get("/jenkins/<path:job_path>/lastBuild/api/json")
def jenkins_last_build(job_path: str):
    job_name = _decode_job_name(job_path)
    state = _load_state()
    job = _job(state, job_name)
    builds = job.get("builds", [])
    if not builds:
        return jsonify({"error": f"No builds for {job_name}"}), 404
    return jsonify(builds[0])


@app.get("/jenkins/<path:job_path>/<int:build_number>/api/json")
def jenkins_build_detail(job_path: str, build_number: int):
    job_name = _decode_job_name(job_path)
    state = _load_state()
    job = _job(state, job_name)
    for build in job.get("builds", []):
        if int(build.get("number") or 0) == build_number:
            return jsonify(build)
    return jsonify({"error": f"Build {build_number} not found for {job_name}"}), 404


@app.get("/sonar/api/qualitygates/project_status")
def sonar_quality_gate():
    project_key = str(request.args.get("projectKey") or "").strip() or "default"
    state = _load_state()
    project = _sonar_project(state, project_key)
    _save_state(state)
    return jsonify(
        {
            "projectStatus": {
                "status": project.get("qualityGate", "OK"),
                "conditions": [],
            }
        }
    )


@app.get("/sonar/api/system/status")
def sonar_system_status():
    return jsonify({"id": "mock", "version": "mock", "status": "UP"})


@app.get("/sonar/api/measures/component")
def sonar_measures():
    project_key = str(request.args.get("component") or "").strip() or "default"
    metric_keys = [key for key in str(request.args.get("metricKeys") or "").split(",") if key]
    state = _load_state()
    project = _sonar_project(state, project_key)
    _save_state(state)
    metrics = project.get("metrics", {})
    measures = [{"metric": key, "value": str(metrics.get(key, "0"))} for key in metric_keys]
    return jsonify({"component": {"key": project_key, "measures": measures}})


@app.get("/nexus/service/rest/v1/status")
def nexus_status():
    return jsonify({"status": "UP", "service": "nexus-mock"})


@app.get("/nexus/service/rest/v1/repositories")
def nexus_repositories():
    return jsonify(
        [
            {"name": "maven-releases", "format": "maven2", "type": "hosted", "url": f"http://127.0.0.1:{PORT}/nexus/repository/maven-releases/"},
            {"name": "maven-public", "format": "maven2", "type": "group", "url": f"http://127.0.0.1:{PORT}/nexus/repository/maven-public/"},
            {"name": "npm-hosted", "format": "npm", "type": "hosted", "url": f"http://127.0.0.1:{PORT}/nexus/repository/npm-hosted/"},
        ]
    )


@app.get("/nexus/service/rest/v1/components")
def nexus_components():
    repo = str(request.args.get("repository") or "").strip() or "unknown"
    page_size = int(request.args.get("pageSize") or "20")
    page_size = min(max(page_size, 1), 200)
    items = []
    now = datetime.now(UTC).replace(microsecond=0)
    for i in range(page_size):
        created = (now - timedelta(hours=i)).isoformat().replace("+00:00", "Z")
        items.append(
            {
                "id": f"{repo}:{i}",
                "repository": repo,
                "format": "maven2",
                "group": "com.example",
                "name": "demo",
                "version": f"1.0.{i}",
                "created": created,
                "assets": [
                    {
                        "path": f"com/example/demo/1.0.{i}/demo-1.0.{i}.jar",
                        "downloadUrl": f"http://127.0.0.1:{PORT}/nexus/repository/{repo}/com/example/demo/1.0.{i}/demo-1.0.{i}.jar",
                        "lastModified": created,
                    }
                ],
            }
        )
    return jsonify({"items": items, "continuationToken": None})


@app.get("/gitlab/api/v4/version")
def gitlab_version():
    return jsonify({"version": "17.11.0", "revision": "mock"})


def _gitlab_projects() -> list[dict]:
    return [
        {
            "id": 1,
            "name": "demo",
            "path": "demo",
            "path_with_namespace": "group/demo",
            "default_branch": "main",
            "web_url": f"http://127.0.0.1:{PORT}/gitlab/group/demo",
        },
        {
            "id": 2,
            "name": "platform",
            "path": "platform",
            "path_with_namespace": "group/platform",
            "default_branch": "main",
            "web_url": f"http://127.0.0.1:{PORT}/gitlab/group/platform",
        },
    ]


@app.get("/gitlab/api/v4/projects")
def gitlab_projects():
    search = str(request.args.get("search") or "").strip().lower()
    items = _gitlab_projects()
    if search:
        items = [p for p in items if search in str(p.get("name") or "").lower() or search in str(p.get("path_with_namespace") or "").lower()]
    return jsonify(items)


@app.get("/gitlab/api/v4/projects/<int:project_id>")
def gitlab_project(project_id: int):
    proj = next((p for p in _gitlab_projects() if int(p.get("id") or 0) == int(project_id)), None)
    if not proj:
        return jsonify({"message": "404 Project Not Found"}), 404
    return jsonify(proj)


@app.get("/gitlab/api/v4/projects/<int:project_id>/branches")
def gitlab_branches(project_id: int):
    proj = next((p for p in _gitlab_projects() if int(p.get("id") or 0) == int(project_id)), None)
    if not proj:
        return jsonify({"message": "404 Project Not Found"}), 404
    base = str(proj.get("default_branch") or "main")
    return jsonify(
        [
            {"name": base, "default": True, "merged": False, "protected": True},
            {"name": "develop", "default": False, "merged": False, "protected": False},
            {"name": "feature/login", "default": False, "merged": False, "protected": False},
            {"name": "release/1.0", "default": False, "merged": False, "protected": False},
            {"name": "hotfix/urgent-fix", "default": False, "merged": False, "protected": False},
        ]
    )


@app.get("/gitlab/api/v4/projects/<int:project_id>/repository/branches")
def gitlab_repository_branches(project_id: int):
    return gitlab_branches(project_id)


@app.get("/gitlab/api/v4/projects/<int:project_id>/pipelines")
def gitlab_pipelines(project_id: int):
    proj = next((p for p in _gitlab_projects() if int(p.get("id") or 0) == int(project_id)), None)
    if not proj:
        return jsonify({"message": "404 Project Not Found"}), 404
    items = []
    now = datetime.now(UTC)
    for i in range(20):
        d = now.replace(microsecond=0) - timedelta(days=i % 10, hours=i)
        items.append({"id": 1000 + i, "status": "success", "ref": str(proj.get("default_branch") or "main"), "sha": _mock_hash(project_id, i), "created_at": d.isoformat().replace("+00:00", "Z")})
    return jsonify(items)


@app.get("/gitlab/api/v4/projects/<int:project_id>/merge_requests")
def gitlab_merge_requests(project_id: int):
    proj = next((p for p in _gitlab_projects() if int(p.get("id") or 0) == int(project_id)), None)
    if not proj:
        return jsonify({"message": "404 Project Not Found"}), 404
    state = str(request.args.get("state") or "").strip().lower() or "opened"
    items = [
        {"id": 2001, "iid": 1, "title": "feat: improve pipeline stability", "state": state, "source_branch": "feature/login", "target_branch": str(proj.get("default_branch") or "main"), "created_at": _now_iso()},
        {"id": 2002, "iid": 2, "title": "fix: resolve flaky test", "state": state, "source_branch": "bugfix/flaky-test", "target_branch": str(proj.get("default_branch") or "main"), "created_at": _now_iso()},
    ]
    return jsonify(items)


@app.errorhandler(Exception)
def handle_error(err):  # noqa: ANN001
    if isinstance(err, HTTPException):
        return err
    if isinstance(err, ValueError):
        return jsonify({"error": str(err)}), 400
    return jsonify({"error": str(err)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=False)
