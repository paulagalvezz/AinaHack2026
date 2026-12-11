import difflib
import re
import sqlite3
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from transcripcion import DATA_DIR, divideix_segments, transcriu_video, transcriu_video_sencer

DB_PATH = DATA_DIR / "transcripcions.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id          TEXT PRIMARY KEY,
    titol       TEXT,
    url         TEXT,
    durada      REAL,
    text_sencer TEXT
);
CREATE TABLE IF NOT EXISTS finestres (
    video_id TEXT, id INTEGER, start REAL, end REAL, text TEXT,
    PRIMARY KEY (video_id, id)
);
CREATE TABLE IF NOT EXISTS segments (
    video_id TEXT, id INTEGER, start REAL, end REAL, text TEXT,
    finestra_id INTEGER, paraula_inici INTEGER, paraula_fi INTEGER,
    PRIMARY KEY (video_id, id)
);
CREATE TABLE IF NOT EXISTS frases (
    video_id TEXT, id INTEGER, text TEXT,
    PRIMARY KEY (video_id, id)
);
CREATE TABLE IF NOT EXISTS paraules (
    video_id TEXT, idx INTEGER, w TEXT, start REAL, end REAL,
    finestra_id INTEGER, segment_id INTEGER, frase_id INTEGER,
    PRIMARY KEY (video_id, idx)
);
"""

_RE_NO_PARAULA = re.compile(r"[^\w'·-]")
_RE_FI_FRASE = re.compile(r"(?<=[.!?…])\s+")


def _norm(w: str) -> str:
    return _RE_NO_PARAULA.sub("", w.lower())


@contextmanager
def connecta(db_path: Path = DB_PATH):
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(SCHEMA)
        # Bases de datos creadas antes de añadir la columna url
        if "url" not in {c["name"] for c in con.execute("PRAGMA table_info(videos)")}:
            con.execute("ALTER TABLE videos ADD COLUMN url TEXT")
        yield con
        con.commit()
    finally:
        con.close()


def alinea_frases(finestres: dict, sencera: dict) -> tuple[list[str], list[int]]:
    paraules = [_norm(w["w"]) for s in finestres["segments"] for w in s["words"]]

    frases = [f for f in _RE_FI_FRASE.split(sencera["segments"][0]["text"].strip()) if f]
    paraules_s, frase_de = [], []
    for i, f in enumerate(frases):
        for w in f.split():
            paraules_s.append(_norm(w))
            frase_de.append(i)

    mapa: list[int | None] = [None] * len(paraules)
    for b in difflib.SequenceMatcher(None, paraules, paraules_s, autojunk=False).get_matching_blocks():
        for k in range(b.size):
            mapa[b.a + k] = frase_de[b.b + k]

    # Palabras sin pareja (Whisper las escribió distinto): frase de la vecina emparejada más cercana
    primera = next((f for f in mapa if f is not None), 0)
    ultima = primera
    for i, f in enumerate(mapa):
        mapa[i] = ultima = f if f is not None else ultima
    return frases, mapa


def processa_video(video: str | Path, titol: str | None = None, url: str | None = None,
                   force: bool = False, db_path: Path = DB_PATH) -> str:
    video_id = Path(video).stem
    with connecta(db_path) as con:
        if not force and con.execute("SELECT 1 FROM videos WHERE id = ?", (video_id,)).fetchone():
            if url is not None:
                con.execute("UPDATE videos SET url = ? WHERE id = ?", (url, video_id))
            return video_id

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_finestres = pool.submit(transcriu_video, video, titol)
        f_sencera = pool.submit(transcriu_video_sencer, video, titol)
        finestres, sencera = f_finestres.result(), f_sencera.result()
    petites = divideix_segments(finestres)

    paraules, finestra_de = [], []
    for f in finestres["segments"]:
        for w in f["words"]:
            paraules.append(w)
            finestra_de.append(f["id"])

    if sencera["segments"][0]["text"].strip():
        frases, frase_de = alinea_frases(finestres, sencera)
    else:
        frases, frase_de = [f["text"] for f in finestres["segments"]], finestra_de

    files_segments, segment_de = [], []
    inici = 0
    for s in petites["segments"]:
        fi = inici + len(s["words"]) - 1
        files_segments.append((video_id, s["id"], s["start"], s["end"], s["text"],
                               finestra_de[inici] if s["words"] else None, inici, fi))
        segment_de += [s["id"]] * len(s["words"])
        inici = fi + 1
    assert inici == len(paraules), "divideix_segments ha cambiado las palabras"

    with connecta(db_path) as con:
        for taula in ("videos", "finestres", "segments", "frases", "paraules"):
            con.execute(f"DELETE FROM {taula} WHERE {'id' if taula == 'videos' else 'video_id'} = ?", (video_id,))
        con.execute("INSERT INTO videos (id, titol, url, durada, text_sencer) VALUES (?, ?, ?, ?, ?)",
                    (video_id, finestres["titol"], url, finestres["durada"], sencera["segments"][0]["text"]))
        con.executemany("INSERT INTO finestres VALUES (?, ?, ?, ?, ?)",
                        [(video_id, f["id"], f["start"], f["end"], f["text"]) for f in finestres["segments"]])
        con.executemany("INSERT INTO segments VALUES (?, ?, ?, ?, ?, ?, ?, ?)", files_segments)
        con.executemany("INSERT INTO frases VALUES (?, ?, ?)", [(video_id, i, f) for i, f in enumerate(frases)])
        con.executemany("INSERT INTO paraules VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        [(video_id, i, w["w"], w["start"], w["end"], finestra_de[i], segment_de[i], frase_de[i])
                         for i, w in enumerate(paraules)])
    return video_id


def context_paraula(video_id: str, segment_id: int, posicio: int, db_path: Path = DB_PATH) -> dict:
    with connecta(db_path) as con:
        row = con.execute(
            """SELECT p.idx, p.w, p.start, p.end, f.id AS frase_id, f.text AS frase
               FROM segments s
               JOIN paraules p ON p.video_id = s.video_id AND p.idx = s.paraula_inici + ?
               JOIN frases f ON f.video_id = p.video_id AND f.id = p.frase_id
               WHERE s.video_id = ? AND s.id = ? AND ? BETWEEN 0 AND s.paraula_fi - s.paraula_inici""",
            (posicio, video_id, segment_id, posicio),
        ).fetchone()
    if row is None:
        raise KeyError(f"No hay palabra {posicio} en el segmento {segment_id} de {video_id}")
    return dict(row)


def llista_videos(db_path: Path = DB_PATH) -> list[dict]:
    with connecta(db_path) as con:
        return [dict(r) for r in con.execute("SELECT id, titol, url, durada FROM videos ORDER BY id")]


def carrega_frases(video_id: str, db_path: Path = DB_PATH) -> list[dict]:
    with connecta(db_path) as con:
        return [dict(r) for r in con.execute(
            "SELECT id, text FROM frases WHERE video_id = ? ORDER BY id", (video_id,))]


def carrega_transcripcio(video_id: str, tipus: str = "segments", db_path: Path = DB_PATH) -> dict:
    if tipus not in ("segments", "finestres", "sencera"):
        raise ValueError(f"tipus debe ser 'segments', 'finestres' o 'sencera', no {tipus!r}")

    with connecta(db_path) as con:
        video = con.execute("SELECT id, titol, url, durada, text_sencer FROM videos WHERE id = ?", (video_id,)).fetchone()
        if video is None:
            raise KeyError(f"No hay ningún vídeo {video_id!r} en la base de datos")
        base = {"video_id": video["id"], "titol": video["titol"], "url": video["url"], "durada": video["durada"]}

        if tipus == "sencera":
            return {**base, "segments": [{"id": 0, "start": 0.0, "end": video["durada"],
                                          "text": video["text_sencer"], "words": []}]}

        clau = "segment_id" if tipus == "segments" else "finestra_id"
        files = con.execute(f"SELECT id, start, end, text FROM {tipus} WHERE video_id = ? ORDER BY id",
                            (video_id,)).fetchall()
        paraules = con.execute(f"SELECT {clau} AS clau, w, start, end FROM paraules WHERE video_id = ? ORDER BY idx",
                               (video_id,)).fetchall()

    words_de: dict[int, list[dict]] = {}
    for p in paraules:
        words_de.setdefault(p["clau"], []).append({"w": p["w"], "start": p["start"], "end": p["end"]})

    return {**base, "segments": [{**dict(f), "words": words_de.get(f["id"], [])} for f in files]}
