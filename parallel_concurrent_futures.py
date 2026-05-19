import os
import time
from concurrent.futures import ThreadPoolExecutor
import requests

OUTPUT_DIR = "pokemon_images"
os.makedirs(OUTPUT_DIR, exist_ok=True)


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
        print(f"  [ERRO] concurrent.futures Pokémon #{pokemon_id}: {e}")
        return False


def run_concurrent_futures(num_pokemon: int, num_workers: int) -> float:
    ids   = list(range(1, num_pokemon + 1))
    start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=num_workers) as executor:
        list(executor.map(fetch_and_save, ids))

    return time.perf_counter() - start


if __name__ == "__main__":
    for n in [100, 500, 1000]:
        for w in [2, 4, 8]:
            print(f"[ConcurrentFutures] {n} pokémon | {w} workers ...")
            elapsed = run_concurrent_futures(n, w)
            print(f"[ConcurrentFutures] {n} pokémon | {w} workers -> {elapsed:.2f}s\n")
