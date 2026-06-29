import argparse
import sys

from dotenv import load_dotenv
from tqdm import tqdm

from vk_api import VKUser
from graph import SocialGraph
from visualizer import MatplotlibVisualizer, SigmaVisualizer
from exporter import GephiExporter


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Построитель графа социальных связей ВКонтакте")
    parser.add_argument("user_id", help="ID или screen_name пользователя ВКонтакте (например, 1 или durov)")
    parser.add_argument(
        "--depth",
        type=int,
        choices=[1, 2],
        default=2,
        help="Глубина графа: 1 = только друзья, 2 = друзья друзей (по умолчанию: 2)",
    )
    parser.add_argument(
        "--export",
        metavar="FILE.gexf",
        help="Экспортировать граф в .gexf для Gephi",
    )
    parser.add_argument(
        "--save-png",
        metavar="FILE.png",
        help="Сохранить граф в PNG",
    )
    parser.add_argument(
        "--no-cluster",
        action="store_true",
        help="Пропустить кластеризацию (быстрее, без цветов кластеров)",
    )
    parser.add_argument(
        "--resolution",
        type=float,
        default=1.0,
        metavar="R",
        help="Разрешение Louvain: >1 = больше мелких кластеров, <1 = меньше крупных (по умолчанию: 1.0)",
    )
    return parser.parse_args()


def print_cluster_stats(stats: dict) -> None:
    print(f"\nНайдено кластеров: {len(stats)}")
    for cid, info in stats.items():
        top_names = ", ".join(n["name"] for n in info["top_nodes"])
        print(f"  Кластер {cid:>2}: {info['size']:>4} узлов | топ: {top_names}")


def main() -> None:
    load_dotenv()
    args = parse_args()
    vk = VKUser()
    sg = SocialGraph()

    # ── Уровень 1: прямые друзья ──────────────────────────────────────────────
    print(f"[1/4] Загружаем друзей {args.user_id!r}...")
    level1_friends = sg.build_from_vk_user(vk, args.user_id)
    active_l1 = [f for f in level1_friends if not f.get("deactivated")]

    root_id = list(sg.graph.nodes)[0]
    root_name = sg.graph.nodes[root_id].get("name", str(root_id))
    title = f"Граф друзей {root_name}"

    s = sg.stats()
    print(
        f"      {s['nodes']} узлов, {s['edges']} рёбер "
        f"({len(active_l1)} активных друзей)"
    )

    # ── Уровень 2: друзья друзей ──────────────────────────────────────────────
    if args.depth == 2:
        print(f"[2/4] Загружаем друзей друзей ({len(active_l1)} запросов)…")
        fof_gen = vk.get_friends_of_friends(root_id)
        new_edges = sg.add_second_level_from(
            tqdm(fof_gen, total=len(active_l1), desc="  L2", unit="user")
        )
        s = sg.stats()
        print(
            f"      {s['nodes']} узлов, {s['edges']} рёбер "
            f"(+{new_edges} новых рёбер со 2-го уровня)"
        )
    else:
        print("[2/4] Пропущено (--depth 1)")

    # ── Кластеризация ─────────────────────────────────────────────────────────
    if not args.no_cluster:
        n_active = sg.graph.number_of_nodes() - sum(
            1 for n in sg.graph.nodes() if sg.graph.degree(n) == 0
        )
        print(f"[3/4] Кластеризация Louvain на {n_active} связных узлах…")
        sg.find_clusters(resolution=args.resolution)
        cluster_stats = sg.get_cluster_stats()
        print_cluster_stats(cluster_stats)
    else:
        print("[3/4] Пропущено (--no-cluster)")

    # ── Вывод ─────────────────────────────────────────────────────────────────
    print("[4/4] Рендерим результат…")

    if args.export:
        GephiExporter().render(sg.graph, title=title, output_path=args.export)

    if args.save_png:
        MatplotlibVisualizer().render(sg.graph, title=title, output_path=args.save_png)

    if not args.export:
        SigmaVisualizer().render(
            sg.graph, title=title, output_path=f"{args.user_id}_graph.html"
        )


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        sys.exit(1)
