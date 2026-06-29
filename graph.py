from collections.abc import Iterable

import community as community_louvain
import networkx as nx


class SocialGraph:
    """Граф социальных связей: хранит узлы-пользователи и рёбра-дружбу."""

    def __init__(self):
        """Создаёт пустой неориентированный граф."""
        self.graph = nx.Graph()

    def add_user(self, user: dict) -> None:
        uid = user["id"]
        if uid not in self.graph:
            self.graph.add_node(
                uid,
                name=(
                    f"{user.get('first_name', '')} {user.get('last_name', '')}".strip()
                    or user.get("screen_name", "")
                    or str(user["id"])
                ),
                screen_name=user.get("screen_name", ""),
            )

    def add_friendship(self, uid1: int, uid2: int) -> None:
        """Добавляет ребро между двумя пользователями."""
        self.graph.add_edge(uid1, uid2)

    def build_from_vk_user(self, vk_user, root_id: int | str) -> list[dict]:
        """Строит граф 1-го уровня: корневой узел + все его друзья. Возвращает список друзей."""
        root = vk_user.get_user_info(root_id)
        root_id = root["id"]
        self.add_user(root)

        friends = vk_user.get_friends(root_id)
        for friend in friends:
            if friend.get("deactivated"):
                continue
            self.add_user(friend)
            self.add_friendship(root_id, friend["id"])

        return friends

    def add_second_level_from(
        self, fof_pairs: Iterable[tuple[dict, list[dict]]]
    ) -> int:
        """Принимает пары (друг, его_друзья) и добавляет новые узлы/рёбра.

        Возвращает количество добавленных рёбер.
        """
        new_edges = 0
        for friend, their_friends in fof_pairs:
            fid = friend["id"]
            for f2 in their_friends:
                if f2.get("deactivated"):
                    continue
                self.add_user(f2)
                if not self.graph.has_edge(fid, f2["id"]):
                    self.add_friendship(fid, f2["id"])
                    new_edges += 1
        return new_edges

    def find_clusters(self, resolution: float = 1.0) -> dict[int, int]:
        """Запускает Louvain только на связных узлах; изолированные получают cluster_id = -1.

        Изолированные узлы (закрытые профили 2-го уровня) исключаются, чтобы
        Louvain не создавал сотни кластеров-одиночек.
        resolution > 1 → больше мелких кластеров; < 1 → меньше крупных.
        """
        isolated = set(nx.isolates(self.graph))
        active = self.graph.subgraph(
            [n for n in self.graph.nodes() if n not in isolated]
        )

        partition: dict[int, int] = {}
        if active.number_of_nodes() > 0:
            partition = community_louvain.best_partition(
                active, resolution=resolution
            )

        # Изолированные узлы отображаются серым (cluster_id = -1)
        for node in isolated:
            partition[node] = -1

        nx.set_node_attributes(self.graph, partition, "cluster_id")
        return partition

    def get_cluster_stats(self) -> dict[int, dict]:
        """Размер каждого кластера и топ-5 узлов по центральности степени."""
        centrality = nx.degree_centrality(self.graph)

        clusters: dict[int, list[int]] = {}
        for node, data in self.graph.nodes(data=True):
            cid = data.get("cluster_id", -1)
            clusters.setdefault(cid, []).append(node)

        stats: dict[int, dict] = {}
        for cid, nodes in sorted(clusters.items()):
            top5 = sorted(nodes, key=lambda n: centrality[n], reverse=True)[:5]
            stats[cid] = {
                "size": len(nodes),
                "top_nodes": [
                    {
                        "id": n,
                        "name": self.graph.nodes[n].get("name", str(n)),
                        "centrality": round(centrality[n], 4),
                    }
                    for n in top5
                ],
            }
        return stats

    def stats(self) -> dict:
        """Возвращает базовую статистику графа: узлы, рёбра, плотность, средняя степень."""
        g = self.graph
        return {
            "nodes": g.number_of_nodes(),
            "edges": g.number_of_edges(),
            "density": nx.density(g),
            "avg_degree": (
                sum(d for _, d in g.degree()) / g.number_of_nodes()
                if g.number_of_nodes()
                else 0
            ),
        }
