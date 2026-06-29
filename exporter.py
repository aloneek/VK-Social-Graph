import networkx as nx

from visualizer import Visualizer


class GephiExporter(Visualizer):
    """Экспортирует социальный граф в .gexf-файл для Gephi."""

    def render(
        self,
        graph: nx.Graph,
        title: str = "",
        output_path: str = "graph.gexf",
    ) -> None:
        path = output_path if output_path.endswith(".gexf") else output_path + ".gexf"

        # Работаем с копией, чтобы не мутировать исходный граф
        g = graph.copy()
        degrees = dict(g.degree())

        for node in g.nodes():
            attrs = g.nodes[node]
            # Проверяем наличие всех трёх обязательных атрибутов с правильными типами
            if not attrs.get("name"):
                attrs["name"] = attrs.get("screen_name", str(node))
            attrs["degree"] = int(degrees[node])
            if "cluster_id" not in attrs:
                attrs["cluster_id"] = -1

        nx.write_gexf(g, path)
        print(
            f"Граф экспортирован в {path} "
            f"({g.number_of_nodes()} узлов, {g.number_of_edges()} рёбер)"
        )
