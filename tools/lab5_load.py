"""Measure public clinic pages with Locust against the disposable localhost server."""

import argparse
import csv
import json
import random
from pathlib import Path
from time import monotonic

import gevent
import psutil
from locust import FastHttpUser, between, task
from locust.env import Environment


HOST = "http://127.0.0.1:8055"
OUT = Path(__file__).resolve().parents[1] / "docs" / "lab5-evidence"
STAGES = (("baseline", 1, 25), ("load", 20, 20),
          *((f"stress-{users}", users, 15) for users in (40, 80, 120, 180, 256, 384, 512)))
ROUTES = (("Главная", "/", "Здоровье"), ("Услуги", "/services/?search=&sort=price", "Наши услуги"),
          ("Врачи", "/doctors/", "Наши специалисты"))


class Guest(FastHttpUser):
    host = HOST
    wait_time = between(0.25, 0.75)
    connection_timeout = 3
    network_timeout = 3
    max_retries = 0

    def read(self, route):
        name, url, marker = route
        with self.client.get(url, name=name, catch_response=True, allow_redirects=False) as response:
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}" if response.status_code else
                                 f"{type(response.error).__name__}: {response.error}")
            elif marker not in response.text:
                response.failure("Unexpected HTML")

    @task(4)
    def home(self):
        self.read(ROUTES[0])

    @task(4)
    def services(self):
        self.read(ROUTES[1])

    @task(2)
    def doctors(self):
        self.read(ROUTES[2])


def cpu_time(processes):
    total = 0
    for process in processes:
        if process.is_running():
            with process.oneshot():
                times = process.cpu_times()
                total += times.user + times.system
    return total


def record(stage, users, seconds, stats, cpu):
    return {
        "stage": stage, "users": users, "route": stats.name,
        "seconds": round(seconds, 3), "requests": stats.num_requests, "errors": stats.num_failures,
        "error_pct": round(100 * stats.fail_ratio, 3),
        "rps": round(stats.num_requests / seconds, 2),
        "mean_ms": round(stats.avg_response_time, 2),
        "p50_ms": stats.get_response_time_percentile(0.5),
        "p90_ms": stats.get_response_time_percentile(0.9),
        "p95_ms": stats.get_response_time_percentile(0.95),
        "server_cpu_pct": round(cpu[0], 1), "generator_cpu_pct": round(cpu[1], 1),
    }


def set_users(runner, users):
    runner.start(users, spawn_rate=80)
    runner.spawning_greenlet.get(timeout=15)
    if runner.user_count != users:
        raise RuntimeError(f"Expected {users} users, got {runner.user_count}")


def measure(runner, stage, users, duration, server, generator):
    set_users(runner, users)
    gevent.sleep(5)
    runner.stats.reset_all()
    started = monotonic()
    before = cpu_time(server), cpu_time(generator)
    gevent.sleep(duration)
    elapsed = monotonic() - started
    after = cpu_time(server), cpu_time(generator)
    cpu = [(end - start) * 100 / elapsed for start, end in zip(before, after)]
    rows = [record(stage, users, elapsed, runner.stats.total, cpu)]
    rows.extend(record(stage, users, elapsed, entry, cpu)
                for entry in sorted(runner.stats.entries.values(), key=lambda entry: entry.name)
                if entry.num_requests)
    errors = [{"stage": stage, **error.to_dict()} for error in runner.stats.errors.values()]
    return rows, errors


def persist(output, rows, errors):
    output.mkdir(parents=True, exist_ok=True)
    with (output / "locust-stages.csv").open("w", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (output / "locust-errors.json").write_text(json.dumps(errors, ensure_ascii=False, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-pid", required=True, type=int, help="gunicorn master PID")
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args = parser.parse_args()
    server = psutil.Process(args.server_pid).children()
    if len(server) != 2:
        parser.error("Expected a Gunicorn master with two workers.")
    generator = [psutil.Process()]
    random.seed(5505)
    runner = Environment(user_classes=[Guest], host=HOST).create_local_runner()
    rows, errors = [], []

    def run_stage(stage, users, duration):
        stage_rows, stage_errors = measure(runner, stage, users, duration, server, generator)
        rows.extend(stage_rows)
        errors.extend(stage_errors)
        persist(args.output_dir, rows, errors)
        print(stage_rows[0], flush=True)
        return stage_rows

    try:
        for stage, users, duration in STAGES:
            results = run_stage(stage, users, duration)
            if stage == "baseline" and (results[0]["error_pct"] or len(results) != 4):
                raise RuntimeError("Baseline failed. Check the server before increasing load.")
            if stage.startswith("stress") and any(
                row["error_pct"] >= 5 or row["p90_ms"] >= 1000 for row in results
            ):
                break
        set_users(runner, 0)
        gevent.sleep(5)
        run_stage("recovery", 1, 25)
    finally:
        runner.quit()


if __name__ == "__main__":
    main()
