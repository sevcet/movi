import json
import os
import sys
import time
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

# --- Konfiguracija ---
TMDB_URL = "https://www.themoviedb.org/movie"
OUTPUT_FILE = "1.json"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}
REQUEST_TIMEOUT = 30  # sekundi


def load_existing_version():
    """Učitava trenutnu verziju iz postojećeg 1.json, ako postoji."""
    if not os.path.exists(OUTPUT_FILE):
        return 0
    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return int(data.get("version", 0))
    except (json.JSONDecodeError, ValueError, OSError):
        return 0


def fetch_movie_list():
    """Preuzima HTML sa TMDB liste filmova i vraća BeautifulSoup objekat."""
    resp = requests.get(TMDB_URL, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "html.parser")


def parse_movies(soup):
    """Parsira filmove iz HTML-a i vraća listu stavki u formatu za 1.json."""
    items = []

    # TMDB lista filmova obično koristi <div class="card v4 tight"> ili slično.
    # Selektori mogu vremenom da se promene; ovde su dati robusni primeri.
    cards = soup.select("div.card.v4.tight") or soup.select("div[class*='card']")

    for card in cards:
        try:
            # Naslov
            title_el = card.select_one("h2 a, div.content h2 a")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)

            # Link do detalja (sadrži TMDB ID)
            href = title_el.get("href", "")
            # href je oblika /movie/123456-slug -> vadimo ID
            parts = href.strip("/").split("/")
            if len(parts) < 2 or parts[0] != "movie":
                continue
            raw_id = parts[1].split("-")[0]
            if not raw_id.isdigit():
                continue
            movie_id = raw_id

            # Godina
            year = None
            date_el = card.select_one("span.release_date, div.content span.release_date")
            if date_el:
                year_text = date_el.get_text(strip=True)
                if year_text[:4].isdigit():
                    year = int(year_text[:4])

            # Opis (overview) – često postoji u kartici
            desc_el = card.select_one("div.overview p, p.overview")
            description = desc_el.get_text(strip=True) if desc_el else "Nema opisa."

            # Žanrovi – u listi kartica često nisu dostupni; ostavljamo prazno ili generički.
            # Ako želite tačne žanrove, potrebno je posebno posetiti stranicu filma.
            genre = "Naučna fantastika, Akcioni, Avanturistički"  # podrazumevano

            # Poster slika – TMDB koristi img sa data-src ili src
            img_el = card.select_one("img")
            image_url = ""
            if img_el:
                # Prioritet: data-src (lazy load), zatim src
                src = img_el.get("data-src") or img_el.get("src", "")
                if src.startswith("/"):
                    src = "https://image.tmdb.org/t/p/original" + src
                image_url = src

            # Embed URL
            embed_url = f"https://vidsrc.to/embed/movie/{movie_id}"

            items.append(
                {
                    "id": movie_id,
                    "title": title,
                    "year": year or datetime.now().year,
                    "genre": genre,
                    "description": description,
                    "imageUrl": image_url,
                    "embedUrl": embed_url,
                    "type": "embed",
                }
            )
        except Exception as e:
            # Ne prekidaj ceo proces zbog jednog neispravnog elementa.
            print(f"Greška pri parsiranju kartice: {e}", file=sys.stderr)
            continue

    return items


def main():
    print("Započinjem scraping TMDB liste filmova...")

    # 1. Učitaj trenutnu verziju
    current_version = load_existing_version()
    new_version = current_version + 1
    print(f"Prethodna verzija: {current_version}, nova verzija: {new_version}")

    # 2. Preuzmi i parsiraj
    soup = fetch_movie_list()
    items = parse_movies(soup)

    if not items:
        # Ako nema nijednog filma, bolje je prekinuti nego prepisati dobar fajl praznim.
        print("GREŠKA: Nije pronađen nijedan film. Prekidam bez upisa.", file=sys.stderr)
        sys.exit(1)

    # 3. Sastavi novi JSON
    new_data = {
        "version": new_version,
        "name": "MyVideoBox Katalog",
        "description": "Automatski generisan katalog",
        "items": items,
    }

    # 4. Upisi u 1.json (prepisuje stari fajl)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(new_data, f, ensure_ascii=False, indent=2)

    print(f"Uspešno upisano {len(items)} filmova u {OUTPUT_FILE} (verzija {new_version}).")


if __name__ == "__main__":
    main()