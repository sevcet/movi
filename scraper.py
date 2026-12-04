import json
import os
import sys
import requests

# --- Konfiguracija ---
API_KEY = os.environ.get("TMDB_API_KEY")
if not API_KEY:
    print("GREŠKA: TMDB_API_KEY nije postavljen.")
    sys.exit(1)

OUTPUT_FILE = "movie.json"
BASE_URL = "https://api.themoviedb.org/3"
IMAGE_BASE_URL = "https://image.tmdb.org/t/p/original"
EMBED_BASE_URL = "https://vidsrc.to/embed/movie"

# OVDE PODEŠAVAŠ KOLIKO FILMOVA ŽELIŠ
# 1 stranica = 20 filmova. 
# Ako staviš 5, dobićeš 100 filmova. Ako staviš 10, dobićeš 200 filmova.
MAX_PAGES = 5 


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


def fetch_popular_movies(max_pages):
    """Preuzima popularne filmove preko TMDB API-ja kroz više stranica."""
    all_movies = []
    
    # Ovde pravimo petlju koja prolazi kroz stranice (1, 2, 3...)
    for page in range(1, max_pages + 1):
        print(f"Preuzimam stranicu {page}...")
        url = f"{BASE_URL}/movie/popular"
        params = {"api_key": API_KEY, "language": "en-US", "page": page}
        
        try:
            resp = requests.get(url, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json().get("results", [])
            
            # Ako TMDB iz nekog razloga vrati prazno, prekidamo petlju
            if not data:
                break
                
            all_movies.extend(data)
        except Exception as e:
            print(f"Došlo je do greške na stranici {page}: {e}")
            # Nastavljamo dalje čak i ako jedna stranica pukne
            continue
            
    return all_movies


def parse_movies(movies_data):
    """Pretvara sirove podatke sa API-ja u format za 1.json."""
    items = []
    for movie in movies_data:
        movie_id = str(movie.get("id"))
        
        items.append({
            "id": movie_id,
            "title": movie.get("title", "Nepoznat naslov"),
            "year": int(movie.get("release_date", "0000")[:4]) if movie.get("release_date") else None,
            "genre": "Naučna fantastika, Akcioni, Avanturistički",
            "description": movie.get("overview", "Nema opisa."),
            "imageUrl": f"{IMAGE_BASE_URL}{movie['poster_path']}" if movie.get("poster_path") else "",
            "embedUrl": f"{EMBED_BASE_URL}/{movie_id}",
            "type": "embed"
        })
    return items


def main():
    print("Započinjem preuzimanje sa TMDB API-ja...")

    # 1. Učitaj trenutnu verziju
    current_version = load_existing_version()
    new_version = current_version + 1
    print(f"Prethodna verzija: {current_version}, nova verzija: {new_version}")

    # 2. Preuzmi i parsiraj
    raw_movies = fetch_popular_movies(MAX_PAGES)
    items = parse_movies(raw_movies)

    if not items:
        print("GREŠKA: Nije pronađen nijedan film. Prekidam bez upisa.", file=sys.stderr)
        sys.exit(1)

    # 3. Sastavi novi JSON
    new_data = {
        "version": new_version,
        "name": "MyVideoBox Katalog",
        "description": "Automatski generisan katalog",
        "items": items,
    }

    # 4. Upisi u 1.json
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(new_data, f, ensure_ascii=False, indent=2)

    print(f"Uspešno upisano {len(items)} filmova u {OUTPUT_FILE} (verzija {new_version}).")


if __name__ == "__main__":
    main()
