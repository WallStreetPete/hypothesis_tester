"""GitHub AI repo activity — daily commit counts + current snapshot stats.

Unauthenticated GitHub API: 60 req/hr — paginating commits would blow that.
So: snapshot stats now, and for commit history we use the /stats/commit_activity
endpoint which returns the last 52 weeks pre-computed. That's free, one call per repo.
"""
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from _http import fetch

OUT_DIR = os.path.join(os.path.dirname(__file__), "github_ai_repos")

REPOS = [
    "pytorch/pytorch",
    "huggingface/transformers",
    "vllm-project/vllm",
    "ggerganov/llama.cpp",
    "jax-ml/jax",
    "NVIDIA/Megatron-LM",
    "NVIDIA/TensorRT-LLM",
    "NVIDIA/cuda-samples",
    "NVIDIA/cutlass",
    "triton-lang/triton",
    "openai/whisper",
    "Significant-Gravitas/AutoGPT",
    "tensorflow/tensorflow",
    "facebookresearch/llama",
]

os.makedirs(OUT_DIR, exist_ok=True)

HEADERS_UA = "HypothesisTester alt-data"

# Snapshot: stars, forks, open issues, subscribers, last push
snapshot_rows = []
weekly_rows = []  # date_week_start, repo, commit_count
errors = []

for repo in REPOS:
    # 1) snapshot
    try:
        url = f"https://api.github.com/repos/{repo}"
        body = fetch(url, ua=HEADERS_UA, accept="application/vnd.github+json").decode()
        d = json.loads(body)
        snapshot_rows.append({
            "repo": repo,
            "stars": d.get("stargazers_count", 0),
            "forks": d.get("forks_count", 0),
            "watchers": d.get("subscribers_count", 0),
            "open_issues": d.get("open_issues_count", 0),
            "size_kb": d.get("size", 0),
            "default_branch": d.get("default_branch", ""),
            "created_at": d.get("created_at", ""),
            "pushed_at": d.get("pushed_at", ""),
            "language": d.get("language", "") or "",
        })
        time.sleep(0.5)
    except Exception as e:
        errors.append((repo, "snapshot", str(e)))
        continue

    # 2) commit_activity = list of 52 weeks, each with .week (epoch sec Sunday), .total, .days[7]
    try:
        url = f"https://api.github.com/repos/{repo}/stats/commit_activity"
        # GitHub may return 202 while computing; retry once.
        for _ in range(3):
            body = fetch(url, ua=HEADERS_UA, accept="application/vnd.github+json").decode()
            if body and body.strip().startswith("["):
                break
            time.sleep(2)
        try:
            weeks = json.loads(body)
        except json.JSONDecodeError:
            weeks = []
        if isinstance(weeks, list):
            for wk in weeks:
                week_start = datetime.fromtimestamp(wk["week"], tz=timezone.utc).strftime("%Y-%m-%d")
                days = wk.get("days", [])
                # Expand to per-day rows
                for i, count in enumerate(days):
                    d_str = datetime.fromtimestamp(wk["week"] + i*86400, tz=timezone.utc).strftime("%Y-%m-%d")
                    weekly_rows.append({"date": d_str, "repo": repo, "commits": count})
        time.sleep(0.5)
    except Exception as e:
        errors.append((repo, "commit_activity", str(e)))

# Save snapshot
snap_path = os.path.join(OUT_DIR, "github_repo_snapshot.csv")
with open(snap_path, "w", newline="", encoding="utf-8") as f:
    if snapshot_rows:
        w = csv.DictWriter(f, fieldnames=list(snapshot_rows[0].keys()))
        w.writeheader()
        for r in snapshot_rows:
            w.writerow(r)

# Save commit activity (long format)
ca_long = os.path.join(OUT_DIR, "github_daily_commits_long.csv")
with open(ca_long, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["date", "repo", "commits"])
    w.writeheader()
    for r in sorted(weekly_rows, key=lambda x: (x["date"], x["repo"])):
        w.writerow(r)

# Wide format (one column per repo)
all_dates = sorted({r["date"] for r in weekly_rows})
repo_set = sorted({r["repo"] for r in weekly_rows})
wide = {d: {} for d in all_dates}
for r in weekly_rows:
    wide[r["date"]][r["repo"]] = r["commits"]
ca_wide = os.path.join(OUT_DIR, "github_daily_commits_wide.csv")
with open(ca_wide, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date"] + repo_set)
    for d in all_dates:
        w.writerow([d] + [wide[d].get(rp, "") for rp in repo_set])

print(f"Snapshot rows: {len(snapshot_rows)}")
print(f"Commit-activity rows: {len(weekly_rows)} (covers ~52 weeks per repo)")
if errors:
    print(f"\n{len(errors)} errors:")
    for r, kind, e in errors[:10]:
        print(f"  {r} {kind}: {e[:100]}")
