# VK Social Graph

Инструмент для построения, кластеризации и интерактивной визуализации графа социальных связей ВКонтакте.

## Возможности

- **2-уровневый обход** — друзья пользователя и друзья его друзей
- **Кластеризация Louvain** — автоматическое выявление сообществ
- **ForceAtlas2 layout** — расстановка узлов силовым алгоритмом (Python, `fa2`)
- **Интерактивная визуализация** — Sigma.js v2 / WebGL, zoom/pan, поиск, hover
- **Экспорт в Gephi** — `.gexf` с атрибутами узлов (имя, кластер, степень)
- **Экспорт в PNG** — статичный снимок через Matplotlib

## Архитектура

```
vk_api.py       VKClient (HTTP + rate-limit) → VKUser (friends.get, users.get)
graph.py        SocialGraph — строит граф, кластеризация Louvain, статистика
visualizer.py   Visualizer (ABC) → SigmaVisualizer (HTML/WebGL)
                              → MatplotlibVisualizer (PNG)
exporter.py     GephiExporter(Visualizer) → .gexf
main.py         CLI точка входа
```

## Установка

```bash
git clone <repo-url>
cd vk-social-graph
pip install -r requirements.txt
```

## Настройка токена

Получи сервисный ключ на [vk.com/dev](https://vk.com/dev) → Мои приложения → Настройки → Сервисный ключ.

Создай файл `.env` в корне проекта:

```
VK_TOKEN=ваш_токен_здесь
```

## Запуск

```bash
# Интерактивный граф в браузере (2 уровня + кластеризация)
python main.py durov

# Только прямые друзья
python main.py durov --depth 1

# Сохранить PNG
python main.py durov --save-png graph.png

# Экспорт в Gephi
python main.py durov --export graph.gexf

# Тонкая настройка кластеризации
python main.py durov --resolution 0.7   # меньше, крупнее кластеры
python main.py durov --resolution 1.5   # больше, мельче кластеры

# Без кластеризации (быстро)
python main.py durov --no-cluster
```

## Стек технологий

| Компонент | Библиотека | Зачем |
|-----------|-----------|-------|
| VK API | `requests` | HTTP-запросы, rate-limit throttle |
| Граф | `networkx` | структура данных, метрики |
| Кластеризация | `python-louvain` | алгоритм Louvain (модулярность) |
| Layout | `fa2` | ForceAtlas2, O(n log n) Barnes-Hut |
| Визуализация | Sigma.js v2 (CDN) | WebGL-рендер, интерактивность |
| PNG-экспорт | `matplotlib` | статичное изображение |
| Gephi-экспорт | `networkx` | формат GEXF |
| Прогресс | `tqdm` | прогресс-бар при обходе 2-го уровня |
| Конфиг | `python-dotenv` | токен из `.env` |

## Структура проекта

```
.
├── main.py           # CLI: аргументы, оркестрация pipeline
├── vk_api.py         # VKClient + VKUser — работа с VK API
├── graph.py          # SocialGraph — построение графа и кластеризация
├── visualizer.py     # SigmaVisualizer + MatplotlibVisualizer
├── exporter.py       # GephiExporter — экспорт в .gexf
├── requirements.txt
├── .env              # токен (не коммитить!)
└── .gitignore
```

## Алгоритмы

### Louvain (кластеризация)
Жадная оптимизация модулярности графа. Узлы без рёбер (приватные профили) получают `cluster_id = -1` и отображаются серым. Параметр `--resolution` масштабирует размер кластеров.

### ForceAtlas2 (layout)
Силовой алгоритм: узлы отталкиваются, рёбра притягивают. Оптимизация Barnes-Hut снижает сложность с O(n²) до O(n log n). Число итераций адаптируется к размеру графа.

### Rate limiting
`VKClient._call()` соблюдает задержку 0.34 с между запросами (лимит VK: 3 req/sec). При обходе 2-го уровня добавляется дополнительный `sleep(delay)`.

## Ограничения VK API

- `friends.get` работает только для открытых профилей
- Закрытые профили второго уровня возвращают пустой список друзей
- Сервисный ключ имеет ограниченный доступ — для полного доступа нужен OAuth токен пользователя
