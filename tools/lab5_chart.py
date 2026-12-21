"""Render the report chart from the measured Locust plateaus."""

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


OUT = Path(__file__).resolve().parents[1] / "docs" / "lab5-evidence"


def main():
    series = defaultdict(list)
    first_failure = None
    with (OUT / "locust-stages.csv").open(newline="") as source:
        for row in csv.DictReader(source):
            if row["stage"] != "recovery":
                point = int(row["users"]), float(row["p90_ms"])
                series[row["route"]].append(point)
                if row["route"] == "Aggregated" and first_failure is None and (
                    float(row["error_pct"]) > 1 or point[1] >= 1_000
                ):
                    first_failure = point, float(row["error_pct"])
    aggregate = series["Aggregated"]
    users = [x for x, _ in aggregate]
    fig, ax = plt.subplots(figsize=(9.2, 4.8), layout="constrained")
    colors = {"Aggregated": "#244686", "Главная": "#BC5B19", "Услуги": "#236D59", "Врачи": "#805A99"}
    for route, values in series.items():
        wide = route == "Aggregated"
        x, y = zip(*values)
        ax.plot(x, y, marker="o" if wide else ".", linewidth=2.7 if wide else 1.25,
                color=colors[route], label="Все страницы" if wide else route)
    ax.axhline(1_000, color="#BB3438", linestyle="--", linewidth=1.2, label="Порог p90 = 1 000 мс")
    if first_failure:
        point, error_pct = first_failure
        ax.annotate(f"{point[0]} пользователей\n{error_pct:.1f}% ошибок", xy=point,
                    xytext=(-8, 28), textcoords="offset points", ha="right", color="#A1262B",
                    arrowprops={"arrowstyle": "-", "color": "#A1262B"})
    ax.set(title="Задержка публичных страниц при росте нагрузки",
           xlabel="Одновременные виртуальные пользователи", ylabel="p90 времени ответа, мс (лог. шкала)",
           yscale="log")
    ax.set_xticks(users, [str(x) for x in users], rotation=35)
    ax.grid(axis="y", alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 0.87), frameon=False, ncols=2)
    fig.savefig(OUT / "response-time.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
