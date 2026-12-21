import glob
import json
import os
import re
import sys

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")


def level_of(path):
    m = re.search(r"level_(\d+)\.json$", path)
    return int(m.group(1)) if m else -1


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    files = sorted(glob.glob(os.path.join(RESULTS_DIR, "level_*.json")), key=level_of)
    if not files:
        print("No result files found in", RESULTS_DIR)
        sys.exit(1)

    print("| VUs | HTTP-запросов | Среднее, мс | p95, мс | RPS | Ошибки |")
    print("| --- | --- | --- | --- | --- | --- |")

    total_reqs = 0
    total_errors = 0

    for f in files:
        with open(f, encoding="utf-8") as fh:
            data = json.load(fh)
        metrics = data["metrics"]

        vus = level_of(f)
        reqs = int(metrics["http_reqs"]["count"])
        rps = metrics["http_reqs"]["rate"]
        dur = metrics["http_req_duration"]
        avg = dur["avg"]
        p95 = dur["p(95)"]
        fail_rate = metrics["http_req_failed"]["value"]
        errors = int(round(reqs * fail_rate))

        total_reqs += reqs
        total_errors += errors

        print(f"| {vus} | {reqs} | {avg:.2f} | {p95:.2f} | {rps:.2f} | {errors} |")

    print()
    print(f"Всего HTTP-запросов: {total_reqs}, ошибок: {total_errors}")


if __name__ == "__main__":
    main()
