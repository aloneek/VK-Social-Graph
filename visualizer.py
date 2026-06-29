from __future__ import annotations

import json
import os
import webbrowser
from abc import ABC, abstractmethod

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
from matplotlib.collections import LineCollection


class Visualizer(ABC):
    @abstractmethod
    def render(self, graph: nx.Graph, title: str = "") -> None:
        pass


# ── Sigma.js v2 (WebGL, интерактивный вывод по умолчанию) ────────────────────

class SigmaVisualizer(Visualizer):
    """Генерирует самодостаточную HTML-страницу на Sigma.js v2 (WebGL).

    Layout вычисляется в Python, браузер получает готовые координаты
    и рендерит граф мгновенно без зависаний.
    """

    _PALETTE = [
        "#e6194b", "#3cb44b", "#ffe119", "#4363d8", "#f58231",
        "#911eb4", "#42d4f4", "#f032e6", "#bfef45", "#fabed4",
        "#469990", "#dcbeff", "#9a6324", "#fffac8", "#800000",
        "#aaffc3", "#808000", "#ffd8b1", "#000075", "#a9a9a9",
    ]

    # Только два CDN-скрипта — оба работают (200 OK)
    _HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<script src="https://cdn.jsdelivr.net/npm/graphology@0.25.4/dist/graphology.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/sigma@2.4.0/build/sigma.min.js"></script>
<style>
  *{{margin:0;padding:0;box-sizing:border-box}}
  body{{background:#0f172a;font-family:system-ui,sans-serif;overflow:hidden}}
  #sigma-container{{width:100vw;height:100vh}}
  #panel{{
    position:fixed;top:16px;right:16px;width:260px;
    background:rgba(15,23,42,.9);backdrop-filter:blur(10px);
    border:1px solid #1e3a5f;border-radius:12px;padding:16px;color:#e2e8f0
  }}
  #panel h2{{font-size:13px;color:#93c5fd;margin-bottom:6px;font-weight:600}}
  #stats{{font-size:11px;color:#475569;margin-bottom:10px}}
  #search{{
    width:100%;background:#1e293b;border:1px solid #334155;
    border-radius:6px;padding:6px 10px;color:#e2e8f0;font-size:12px;outline:none
  }}
  #search::placeholder{{color:#475569}}
  #search:focus{{border-color:#3b82f6}}
  #node-info{{margin-top:12px;font-size:12px;line-height:1.7;min-height:52px;color:#94a3b8}}
  #node-info b{{color:#e2e8f0;font-size:13px;display:block;margin-bottom:3px}}
  .badge{{
    display:inline-block;background:#1e3a5f;border-radius:4px;
    padding:1px 6px;margin-right:4px;font-size:10px;color:#93c5fd
  }}
  #hint{{position:fixed;bottom:14px;left:50%;transform:translateX(-50%);font-size:11px;color:#334155}}
</style>
</head>
<body>
<div id="sigma-container"></div>
<div id="panel">
  <h2>{title}</h2>
  <div id="stats"></div>
  <input id="search" type="text" placeholder="Search by name…" autocomplete="off"/>
  <div id="node-info">Hover over a node</div>
</div>
<div id="hint">Scroll to zoom · Drag to pan</div>
<script>
const DATA = {graph_data};

const graph = new graphology.Graph({{multi:false,type:"undirected"}});
DATA.nodes.forEach(n => graph.addNode(n.id, {{
  x: n.x, y: n.y,
  size: n.size, color: n.color, label: n.label,
  cluster: n.cluster, degree: n.degree, originalColor: n.color,
}}));
DATA.edges.forEach(e => {{ try {{ graph.addEdge(e[0], e[1]); }} catch(_) {{}} }});

document.getElementById("stats").textContent =
  graph.order + " nodes · " + graph.size + " edges";

const renderer = new Sigma(graph, document.getElementById("sigma-container"), {{
  renderEdgeLabels: false,
  defaultEdgeColor: "#1e3a5f",
  defaultEdgeType: "line",
  labelFont: "Arial, Helvetica, sans-serif",
  labelColor: {{ color: "#cbd5e1" }},
  labelSize: 12,
  labelWeight: "normal",
  labelRenderedSizeThreshold: 6,
  zIndex: true,
  minCameraRatio: 0.02,
  maxCameraRatio: 20,
}});

renderer.on("enterNode", ({{ node }}) => {{
  const a = graph.getNodeAttributes(node);
  document.getElementById("node-info").innerHTML =
    "<b>" + a.label + "</b>" +
    "<span class='badge'>degree&nbsp;" + a.degree + "</span>" +
    "<span class='badge'>cluster&nbsp;" + a.cluster + "</span>";
  graph.setNodeAttribute(node, "highlighted", true);
  graph.forEachNode((n, attrs) => {{
    if (n !== node && !graph.hasEdge(node,n) && !graph.hasEdge(n,node))
      graph.setNodeAttribute(n, "color", "#111827");
  }});
  renderer.refresh();
}});
renderer.on("leaveNode", ({{ node }}) => {{
  document.getElementById("node-info").textContent = "Hover over a node";
  graph.setNodeAttribute(node, "highlighted", false);
  graph.forEachNode((n, attrs) => graph.setNodeAttribute(n, "color", attrs.originalColor));
  renderer.refresh();
}});

document.getElementById("search").addEventListener("input", e => {{
  const q = e.target.value.toLowerCase();
  graph.forEachNode((node, attrs) => {{
    graph.setNodeAttribute(node, "hidden", !!q && !attrs.label.toLowerCase().includes(q));
  }});
  renderer.refresh();
}});
</script>
</body>
</html>"""

    def __init__(self, max_nodes: int = 5_000, max_edges: int = 60_000):
        self.max_nodes = max_nodes
        self.max_edges = max_edges

    def render(
        self,
        graph: nx.Graph,
        title: str = "",
        output_path: str = "graph.html",
    ) -> None:
        g = self._trim(graph)
        pos = self._layout(g)

        # Нормализуем координаты к диапазону [-100, 100]
        if pos:
            xs = np.array([pos[n][0] for n in g.nodes()])
            ys = np.array([pos[n][1] for n in g.nodes()])
            xs = (xs - xs.mean()) / (xs.std() + 1e-9) * 100
            ys = (ys - ys.mean()) / (ys.std() + 1e-9) * 100
        else:
            xs = ys = np.zeros(g.number_of_nodes())

        degrees = dict(g.degree())
        nodes_data = []
        for i, nd in enumerate(g.nodes()):
            data = g.nodes[nd]
            cid = data.get("cluster_id", -1)
            color = self._PALETTE[cid % len(self._PALETTE)] if cid >= 0 else "#94a3b8"
            label = data.get("name") or data.get("screen_name") or str(nd)
            deg = degrees[nd]
            nodes_data.append({
                "id": str(nd),
                "x": round(float(xs[i]), 3),
                "y": round(float(ys[i]), 3),
                "size": max(3, min(20, 3 + deg * 0.8)),
                "color": color,
                "label": label,
                "cluster": cid,
                "degree": deg,
            })

        edges_data = [[str(u), str(v)] for u, v in g.edges()]
        if len(edges_data) > self.max_edges:
            import random
            random.seed(42)
            edges_data = random.sample(edges_data, self.max_edges)
            print(f"Рёбра сокращены до {self.max_edges} (исходно: {g.number_of_edges()})")

        graph_json = json.dumps({"nodes": nodes_data, "edges": edges_data},
                                separators=(",", ":"), ensure_ascii=False)
        html = self._HTML.format(
            title=title or "VK Social Graph",
            graph_data=graph_json,
        )

        path = output_path if output_path.endswith(".html") else output_path + ".html"
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)

        print(f"Интерактивный граф → {path}  ({g.number_of_nodes()} узлов, {g.number_of_edges()} рёбер)")
        webbrowser.open(f"file://{os.path.abspath(path)}")

    def _layout(self, graph: nx.Graph) -> dict:
        n = graph.number_of_nodes()
        if n == 0:
            return {}
        iterations = max(50, min(200, 10_000 // max(n, 1)))
        try:
            from fa2 import ForceAtlas2
            fa2 = ForceAtlas2(
                barnesHutOptimize=True, barnesHutTheta=0.5,
                scalingRatio=2.0, gravity=1.0,
                verbose=False,
            )
            print(f"      FA2 layout: {n} узлов, {iterations} итераций…")
            return fa2.forceatlas2_networkx_layout(graph, iterations=iterations)
        except ImportError:
            pass
        # Запасной вариант, если fa2 не установлен
        if n <= 800:
            return nx.spectral_layout(graph)
        return nx.random_layout(graph, seed=42)

    def _trim(self, graph: nx.Graph) -> nx.Graph:
        if self.max_nodes and graph.number_of_nodes() > self.max_nodes:
            keep = sorted(
                graph.nodes(), key=lambda n: graph.degree(n), reverse=True
            )[: self.max_nodes]
            g = graph.subgraph(keep).copy()
            print(f"Граф обрезан до топ-{self.max_nodes} узлов (исходно: {graph.number_of_nodes()})")
            return g
        return graph


# ── Matplotlib (оптимизированный PNG-экспорт) ─────────────────────────────────

class MatplotlibVisualizer(Visualizer):
    """Быстрый статичный рендер для PNG. Использует LineCollection и ax.scatter."""

    def __init__(self, figsize: tuple[int, int] = (16, 11)):
        self.figsize = figsize

    def render(
        self,
        graph: nx.Graph,
        title: str = "",
        output_path: str | None = None,
    ) -> None:
        n = graph.number_of_nodes()
        if n == 0:
            return

        fig, ax = plt.subplots(figsize=self.figsize)
        ax.set_facecolor("#0f172a")
        fig.patch.set_facecolor("#0f172a")

        if n <= 200:
            pos = nx.spring_layout(graph, seed=42, k=2.0 / (n ** 0.5), iterations=30)
        elif n <= 800:
            pos = nx.spectral_layout(graph)
        else:
            pos = nx.random_layout(graph, seed=42)

        xs = np.array([pos[nd][0] for nd in graph.nodes()])
        ys = np.array([pos[nd][1] for nd in graph.nodes()])
        degrees = dict(graph.degree())

        if graph.number_of_edges() <= 5_000:
            segments = [(pos[u], pos[v]) for u, v in graph.edges()]
            ax.add_collection(LineCollection(
                segments, colors="#1e3a5f", linewidths=0.4, alpha=0.6, zorder=1
            ))

        cluster_ids = [graph.nodes[nd].get("cluster_id", -1) for nd in graph.nodes()]
        has_clusters = any(c >= 0 for c in cluster_ids)

        if has_clusters:
            unique = sorted(set(cluster_ids))
            palette = plt.colormaps["tab20"].resampled(max(len(unique), 2))
            id_to_rgba = {cid: palette(i % 20) for i, cid in enumerate(unique)}
            node_colors = np.array([id_to_rgba[c] for c in cluster_ids])
            sc = ax.scatter(xs, ys, s=[max(10, degrees[nd]*20) for nd in graph.nodes()],
                            c=node_colors, alpha=0.85, zorder=2, edgecolors="none")
        else:
            sc = ax.scatter(xs, ys, s=[max(10, degrees[nd]*20) for nd in graph.nodes()],
                            c=[degrees[nd] for nd in graph.nodes()],
                            cmap=plt.colormaps["plasma"], alpha=0.85, zorder=2, edgecolors="none")
            plt.colorbar(sc, ax=ax, label="Степень", fraction=0.02)

        # Подписываем только топ-50 узлов по степени
        top50 = sorted(graph.nodes(), key=lambda nd: degrees[nd], reverse=True)[:50]
        for nd in top50:
            label = graph.nodes[nd].get("name") or graph.nodes[nd].get("screen_name") or str(nd)
            ax.text(pos[nd][0], pos[nd][1], label, fontsize=5,
                    ha="center", va="bottom", color="#e2e8f0", zorder=3)

        if has_clusters:
            handles = [plt.Line2D([0], [0], marker="o", color="w",
                                  markerfacecolor=id_to_rgba[cid], markersize=7,
                                  label=f"Кластер {cid}") for cid in unique[:20]]
            ax.legend(handles=handles, title="Кластеры", loc="upper left",
                      fontsize=6, title_fontsize=7, framealpha=0.5,
                      facecolor="#1e293b", labelcolor="#e2e8f0")

        ax.set_title(title or "VK Social Graph", fontsize=12, color="#e2e8f0", pad=10)
        ax.axis("off")
        ax.set_xlim(xs.min() - 0.05, xs.max() + 0.05)
        ax.set_ylim(ys.min() - 0.05, ys.max() + 0.05)
        plt.tight_layout()

        if output_path:
            plt.savefig(output_path, dpi=150, facecolor=fig.get_facecolor())
            print(f"Изображение графа сохранено → {output_path}")
            plt.close(fig)
        else:
            plt.show()
