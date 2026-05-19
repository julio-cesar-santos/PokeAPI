import os
import time
import threading
import multiprocessing
from concurrent.futures import ThreadPoolExecutor

import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.io as pio

pio.templates.default = "plotly_dark"

OUTPUT_DIR     = "pokemon_images"
RESULTS_DIR    = "results"
POKEMON_COUNTS = [100, 500, 1000]   
WORKER_COUNTS  = [2, 4, 8]          
NUM_RUNS       = 10                 

os.makedirs(OUTPUT_DIR,  exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)


def fetch_and_save(pokemon_id: int) -> bool:
    try:
        api_url  = f"https://pokeapi.co/api/v2/pokemon/{pokemon_id}"
        response = requests.get(api_url, timeout=15)
        response.raise_for_status()

        image_url = response.json()["sprites"]["front_default"]
        if not image_url:
            return False

        img_response = requests.get(image_url, timeout=15)
        img_response.raise_for_status()

        filepath = os.path.join(OUTPUT_DIR, f"pokemon_{pokemon_id}.png")
        with open(filepath, "wb") as f:
            f.write(img_response.content)

        return True

    except Exception as e:
        print(f"  [AVISO] Pokémon #{pokemon_id}: {e}")
        return False

def run_sequential(num_pokemon: int) -> float:
    start = time.perf_counter()
    for pid in range(1, num_pokemon + 1):
        fetch_and_save(pid)
    return time.perf_counter() - start


def run_threading(num_pokemon: int, num_threads: int) -> float:
    ids = list(range(1, num_pokemon + 1))
    start = time.perf_counter()

    for i in range(0, len(ids), num_threads):
        batch = [
            threading.Thread(target=fetch_and_save, args=(pid,))
            for pid in ids[i : i + num_threads]
        ]
        for t in batch: t.start()
        for t in batch: t.join()

    return time.perf_counter() - start


def run_multiprocessing(num_pokemon: int, num_processes: int) -> float:
    ids   = list(range(1, num_pokemon + 1))
    start = time.perf_counter()
    with multiprocessing.Pool(processes=num_processes) as pool:
        pool.map(fetch_and_save, ids)
    return time.perf_counter() - start


def run_concurrent_futures(num_pokemon: int, num_workers: int) -> float:
    ids   = list(range(1, num_pokemon + 1))
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=num_workers) as executor:
        list(executor.map(fetch_and_save, ids))
    return time.perf_counter() - start


def benchmark(num_pokemon: int, runs: int = NUM_RUNS) -> pd.DataFrame:
    records = []

    print(f"  Benchmark: {num_pokemon} pokémon  |  {runs} execuções por config")

    print(f"\n  [1/4] Sequential")
    for r in range(runs):
        t = run_sequential(num_pokemon)
        records.append(dict(method="Sequential", workers=1,
                            num_pokemon=num_pokemon, run=r+1, time=t))
        print(f"        run {r+1:02d}/{runs}: {t:.2f}s")

    for w in WORKER_COUNTS:
        print(f"\n  [2/4] Threading  |  threads={w}")
        for r in range(runs):
            t = run_threading(num_pokemon, w)
            records.append(dict(method="Threading", workers=w,
                                num_pokemon=num_pokemon, run=r+1, time=t))
            print(f"        run {r+1:02d}/{runs}: {t:.2f}s")

    for w in WORKER_COUNTS:
        print(f"\n  [3/4] Multiprocessing  |  processes={w}")
        for r in range(runs):
            t = run_multiprocessing(num_pokemon, w)
            records.append(dict(method="Multiprocessing", workers=w,
                                num_pokemon=num_pokemon, run=r+1, time=t))
            print(f"        run {r+1:02d}/{runs}: {t:.2f}s")

    for w in WORKER_COUNTS:
        print(f"\n  [4/4] concurrent.futures  |  workers={w}")
        for r in range(runs):
            t = run_concurrent_futures(num_pokemon, w)
            records.append(dict(method="concurrent.futures", workers=w,
                                num_pokemon=num_pokemon, run=r+1, time=t))
            print(f"        run {r+1:02d}/{runs}: {t:.2f}s")

    return pd.DataFrame(records)

PALETTE = {
    "Sequential":          "#ef4444",   
    "Threading":           "#3b82f6",   
    "Multiprocessing":     "#22c55e",   
    "concurrent.futures":  "#f59e0b",   
}

def build_summary(df: pd.DataFrame) -> pd.DataFrame:
    agg = (
        df.groupby(["method", "workers", "num_pokemon"])["time"]
          .agg(mean_time="mean", std_time="std")
          .reset_index()
    )
    def label(row):
        if row["method"] == "Sequential":
            return "Sequential"
        return f"{row['method']} – {int(row['workers'])}w"
    agg["series"] = agg.apply(label, axis=1)
    agg["color"]  = agg["method"].map(PALETTE)
    return agg

def chart_grouped_bar(summary: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    seen = set()
    for _, row in summary.iterrows():
        name       = row["series"]
        show_leg   = name not in seen
        seen.add(name)
        fig.add_trace(go.Bar(
            name=name,
            x=[str(int(row["num_pokemon"]))],
            y=[row["mean_time"]],
            error_y=dict(type="data", array=[row["std_time"]], visible=True),
            marker_color=row["color"],
            legendgroup=name,
            showlegend=show_leg,
        ))
    fig.update_layout(
        barmode="group",
        title="<b>Tempo médio de download por método e tamanho de dataset</b>",
        xaxis_title="Número de Pokémon",
        yaxis_title="Tempo (s)",
        legend_title="Método",
        height=540,
    )
    return fig

def chart_scalability_lines(summary: pd.DataFrame) -> go.Figure:
    parallel = summary[summary["method"] != "Sequential"]
    seq      = summary[summary["method"] == "Sequential"]

    fig = make_subplots(
        rows=1, cols=3,
        subplot_titles=[f"{n} Pokémon" for n in POKEMON_COUNTS],
        shared_yaxes=True,
    )
    LABELS = {
        "Threading":          "threading",
        "Multiprocessing":    "multiprocessing",
        "concurrent.futures": "concurrent.futures",
    }
    for col, n in enumerate(POKEMON_COUNTS, start=1):
        base = seq[seq["num_pokemon"] == n]["mean_time"].values
        if len(base):
            fig.add_trace(go.Scatter(
                x=WORKER_COUNTS, y=[base[0]] * 3,
                mode="lines", line=dict(dash="dash", color=PALETTE["Sequential"]),
                name="Sequential", showlegend=(col == 1),
                legendgroup="Sequential",
            ), row=1, col=col)
        for method in ["Threading", "Multiprocessing", "concurrent.futures"]:
            sub = (parallel[(parallel["method"] == method) &
                            (parallel["num_pokemon"] == n)]
                   .sort_values("workers"))
            if sub.empty:
                continue
            fig.add_trace(go.Scatter(
                x=sub["workers"], y=sub["mean_time"],
                mode="lines+markers",
                name=LABELS[method], showlegend=(col == 1),
                legendgroup=method,
                line=dict(color=PALETTE[method]),
                error_y=dict(type="data", array=sub["std_time"].tolist(),
                             visible=True),
            ), row=1, col=col)

    fig.update_xaxes(title_text="Workers", tickvals=WORKER_COUNTS)
    fig.update_yaxes(title_text="Tempo (s)", row=1, col=1)
    fig.update_layout(
        title="<b>Escalabilidade: Workers × Tempo por tamanho de dataset</b>",
        height=500, legend_title="Método",
    )
    return fig

def chart_speedup_heatmap(summary: pd.DataFrame) -> go.Figure:
    panels = []
    for n in POKEMON_COUNTS:
        seq_t = summary[(summary["method"] == "Sequential") &
                        (summary["num_pokemon"] == n)]["mean_time"].values
        if not len(seq_t):
            continue
        par = summary[(summary["method"] != "Sequential") &
                      (summary["num_pokemon"] == n)].copy()
        par["speedup"] = seq_t[0] / par["mean_time"]
        pivot = par.pivot(index="method", columns="workers", values="speedup")
        panels.append((n, pivot))

    fig = make_subplots(
        rows=1, cols=len(panels),
        subplot_titles=[f"{n} Pokémon" for n, _ in panels],
    )
    for idx, (n, pivot) in enumerate(panels, start=1):
        max_val = float(pivot.values.max())
        fig.add_trace(go.Heatmap(
            z=pivot.values,
            x=[str(c) for c in pivot.columns],
            y=pivot.index.tolist(),
            colorscale="RdYlGn",
            zmin=0.5, zmax=max_val + 0.5,
            text=[[f"{v:.2f}×" for v in row] for row in pivot.values],
            texttemplate="%{text}",
            showscale=(idx == len(panels)),
            colorbar=dict(title="Speedup"),
        ), row=1, col=idx)

    fig.update_xaxes(title_text="Workers")
    fig.update_yaxes(title_text="Método", row=1, col=1)
    fig.update_layout(
        title="<b>Speedup em relação ao baseline sequencial</b>",
        height=400,
    )
    return fig

def chart_boxplot(df: pd.DataFrame, num_pokemon: int) -> go.Figure:
    sub = df[df["num_pokemon"] == num_pokemon].copy()
    sub["label"] = sub.apply(
        lambda r: "Sequential"
        if r["method"] == "Sequential"
        else f"{r['method']}\n{int(r['workers'])}w",
        axis=1,
    )
    fig = px.box(
        sub, x="label", y="time", color="method",
        color_discrete_map=PALETTE,
        points="all",
        title=f"<b>Distribuição do tempo – {num_pokemon} Pokémon (10 runs)</b>",
        labels={"time": "Tempo (s)", "label": "Método / Workers"},
    )
    fig.update_layout(height=500, showlegend=False)
    return fig

def chart_best_config(summary: pd.DataFrame) -> go.Figure:
    best = (
        summary.sort_values("mean_time")
               .groupby(["method", "num_pokemon"])
               .first()
               .reset_index()
    )
    fig = go.Figure()
    for method, color in PALETTE.items():
        m = best[best["method"] == method].sort_values("num_pokemon")
        fig.add_trace(go.Scatter(
            x=m["num_pokemon"], y=m["mean_time"],
            mode="lines+markers",
            name=method,
            line=dict(color=color, width=2),
            marker=dict(size=9),
            error_y=dict(type="data", array=m["std_time"].tolist(),
                         visible=True),
        ))
    fig.update_layout(
        title="<b>Melhor configuração por método × Tamanho do dataset</b>",
        xaxis_title="Número de Pokémon",
        yaxis_title="Tempo (s)",
        xaxis=dict(tickvals=POKEMON_COUNTS),
        legend_title="Método",
        height=480,
    )
    return fig

def save_all(df: pd.DataFrame, summary: pd.DataFrame):
    csv_path = os.path.join(RESULTS_DIR, "benchmark_results.csv")
    df.to_csv(csv_path, index=False)
    print(f"\n  CSV salvo  -> {csv_path}")

    charts = {
        "chart1_grouped_bar.html":       chart_grouped_bar(summary),
        "chart2_scalability_lines.html": chart_scalability_lines(summary),
        "chart3_speedup_heatmap.html":   chart_speedup_heatmap(summary),
        "chart4_boxplot_100.html":       chart_boxplot(df, 100),
        "chart4_boxplot_500.html":       chart_boxplot(df, 500),
        "chart4_boxplot_1000.html":      chart_boxplot(df, 1000),
        "chart5_best_config.html":       chart_best_config(summary),
    }
    for fname, fig in charts.items():
        path = os.path.join(RESULTS_DIR, fname)
        fig.write_html(path)
        print(f"  Gráfico    -> {path}")

if __name__ == "__main__":
    multiprocessing.set_start_method("spawn", force=True)

    all_frames = []
    for n in POKEMON_COUNTS:
        frame = benchmark(n)
        all_frames.append(frame)

    df_all  = pd.concat(all_frames, ignore_index=True)
    summary = build_summary(df_all)

    print("  TABELA RESUMO  (média ± desvio padrão, segundos)")
    tbl = summary[["method", "workers", "num_pokemon",
                   "mean_time", "std_time"]].copy()
    tbl.columns = ["Método", "Workers", "Pokémon", "Média (s)", "Desvio (s)"]
    tbl["Média (s)"]  = tbl["Média (s)"].round(2)
    tbl["Desvio (s)"] = tbl["Desvio (s)"].round(3)
    print(tbl.to_string(index=False))

    print("\n\nSalvando")
    save_all(df_all, summary)

    print("\nTudo pronto! Abra os arquivos em results/ para ver os gráficos.")
