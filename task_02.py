from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict, Counter
import re
import requests
import matplotlib.pyplot as plt


def fetch_text(url: str) -> str | None:
    try:
        resp = requests.get(url, timeout=25)
        resp.raise_for_status()
        return resp.text
    except requests.RequestException:
        return None


WORD_RE = re.compile(r"\b[a-zA-Z']+\b")

def tokenize(text: str) -> list[str]:
    return [w.lower() for w in WORD_RE.findall(text)]

def map_step(word: str) -> tuple[str, int]:
    return word, 1

def shuffle_step(pairs: list[tuple[str, int]]) -> dict[str, list[int]]:
    buckets: dict[str, list[int]] = defaultdict(list)
    for k, v in pairs:
        buckets[k].append(v)
    return buckets

def reduce_step(item: tuple[str, list[int]]) -> tuple[str, int]:
    key, values = item
    return key, sum(values)

def map_reduce(text: str) -> Counter:
    words = tokenize(text)
    if not words:
        return Counter()

    with ThreadPoolExecutor() as ex:
        mapped = list(ex.map(map_step, words))

    grouped = shuffle_step(mapped)

    with ThreadPoolExecutor() as ex:
        reduced = dict(ex.map(reduce_step, grouped.items()))

    return Counter(reduced)


# Візуалізація
def visualize_top_words(freqs: Counter, top_n: int = 10) -> None:
    top = freqs.most_common(top_n)
    if not top:
        print("Немає даних для візуалізації.")
        return

    words, counts = zip(*top)
    plt.figure(figsize=(10, 5))
    plt.barh(words, counts)
    plt.gca().invert_yaxis()
    plt.xlabel("Frequency")
    plt.title(f"Top {top_n} Most Frequent Words")
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    url = "https://gutenberg.org/cache/epub/1342/pg1342.txt"

    print(f"Downloading: {url}")
    text = fetch_text(url)
    if not text:
        print("Помилка: не вдалося отримати текст.")
        raise SystemExit(1)

    freqs = map_reduce(text)
    print(f"Унікальних слів: {len(freqs):,}")

    # Показати ТОП-10
    for w, c in freqs.most_common(10):
        print(f"{w:>15} : {c}")

    visualize_top_words(freqs, top_n=10)
