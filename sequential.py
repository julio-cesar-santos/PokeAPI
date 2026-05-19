import os
import time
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
        print(f"  [ERRO] Pokémon #{pokemon_id}: {e}")
        return False


def run_sequential(num_pokemon: int) -> float:
    start = time.perf_counter()
    for pokemon_id in range(1, num_pokemon + 1):
        fetch_and_save(pokemon_id)
    return time.perf_counter() - start


if __name__ == "__main__":
    for n in [100, 500, 1000]:
        print(f"[Sequential] Baixando {n} pokémon...")
        elapsed = run_sequential(n)
        print(f"[Sequential] {n} pokémon -> {elapsed:.2f}s\n")
