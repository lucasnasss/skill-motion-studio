"""Catálogo manual local de fotografias e trechos da Motion Studio."""
import argparse
import io
import json
import math
import mimetypes
import os
import shutil
import sqlite3
import subprocess
import tempfile
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parents[1] / ".motion-studio" / "ma-2026"
FORMATS = {".jpg", ".jpeg", ".heic", ".mp4", ".webp", ".png"}
PREVIEW_LOCK = threading.Semaphore(1)
FIELDS = "id,name,format,duration,decision,era,event,cohort,students,start,end,keep_audio,issue,revision"


def run(args, timeout=90):
    return subprocess.run(args, check=True, capture_output=True, timeout=timeout,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout


def photo(path, side):
    def resize(source):
        with Image.open(source) as img:
            img.draft("RGB", (side, side))
            img.thumbnail((side, side))
            buf = io.BytesIO()
            ImageOps.exif_transpose(img).convert("RGB").save(buf, "JPEG", quality=78)
            return buf.getvalue()
    if path.suffix.lower() != ".heic":
        return resize(path)
    with tempfile.TemporaryDirectory(prefix="ms-heic-") as scratch:
        output = Path(scratch) / "image.jpg"
        run(["heif-convert", "--quiet", str(path), str(output)])
        return resize(next(iter(sorted(Path(scratch).glob("*.jpg")))))


def video_frame(path, offset):
    return run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(offset), "-i", str(path),
                "-map", "0:v:0", "-frames:v", "1", "-vf",
                "scale=384:384:force_original_aspect_ratio=decrease", "-f", "mjpeg", "pipe:1"])


def preview_clip(path, offset, length):
    return run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(offset), "-i", str(path),
                "-t", str(length), "-map", "0:v:0", "-map", "0:a:0?", "-map_metadata", "-1",
                "-vf", "scale=960:720:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=24",
                "-c:v", "libx264", "-threads", "2", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-crf", "25", "-maxrate", "2M", "-bufsize", "2M", "-c:a", "aac", "-b:a", "96k",
                "-movflags", "empty_moov+frag_keyframe+default_base_moof", "-f", "mp4", "pipe:1"])


def sample_files(root, size):
    groups = {}
    for path in sorted(root.rglob("*")):
        ext = path.suffix.lower()
        if ext in FORMATS and path.is_file() and path.resolve().is_relative_to(root):
            groups.setdefault(ext, []).append(path)
    counts = {ext: 0 for ext in groups}
    # Give infrequent formats a place and reserve extra representation for video/HEIC.
    cycle = [".jpg"] * 6 + [".mp4"] * 2 + [".heic", ".webp", ".jpeg", ".png"]
    while sum(counts.values()) < min(size, sum(map(len, groups.values()))):
        for ext in cycle:
            if ext in groups and counts[ext] < len(groups[ext]):
                counts[ext] += 1
                if sum(counts.values()) == size:
                    break
    chosen = [paths[round(i * (len(paths)-1) / max(1, counts[ext]-1))]
              for ext, paths in groups.items() for i in range(counts[ext])]
    return sorted(chosen)


def import_catalog(project, root, size, all_photos=False):
    if not root.is_dir() or project.is_relative_to(root):
        raise ValueError("Selecione um acervo existente e um projeto fora dele.")
    project.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(project / "catalog.sqlite3")) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS media(
            id INTEGER PRIMARY KEY, path TEXT UNIQUE, name TEXT, format TEXT, duration REAL,
            thumb BLOB, issue TEXT, decision TEXT DEFAULT 'Pendente', era TEXT DEFAULT '',
            event TEXT DEFAULT '', cohort TEXT DEFAULT 'A revisar', students TEXT DEFAULT '',
            start REAL DEFAULT 0, end REAL, keep_audio INTEGER DEFAULT 0, revision INTEGER DEFAULT 0)""")
        existing = {Path(row[0]) for row in db.execute("SELECT path FROM media")}
        if existing and not all_photos:
            print(f"Catálogo existente: {len(existing)} itens. Seleção preservada.")
            return
        if all_photos:
            paths = sorted(p for p in root.rglob("*") if p.suffix.lower() in FORMATS - {".mp4"}
                           and p.is_file() and p.resolve().is_relative_to(root))
        else:
            paths = sample_files(root, size)
        if not paths:
            raise ValueError("Nenhuma mídia compatível na pasta.")
        paths = [p for p in paths if p not in existing]
        for tool in (["heif-convert"] if all_photos else ["ffprobe", "ffmpeg", "heif-convert"]):
            if not shutil.which(tool):
                raise ValueError(f"Ferramenta local ausente: {tool}")
        errors = 0
        for path in paths:
            ext = path.suffix[1:].upper()
            duration, thumb, issue = None, None, ""
            try:
                if ext == "MP4":
                    duration = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", str(path)]))
                    if not math.isfinite(duration) or duration <= 0:
                        raise ValueError("Duração inválida")
                    thumb = video_frame(path, min(1, duration / 3))
                else:
                    thumb = photo(path, 384)
                if not thumb or len(thumb) > 96 * 1024:
                    raise ValueError("Miniatura inválida")
            except (OSError, ValueError, StopIteration, subprocess.SubprocessError):
                issue = "Prévia indisponível. Confira o arquivo e o decodificador local."
                errors += 1
            db.execute("INSERT INTO media(path,name,format,duration,thumb,issue,end) VALUES(?,?,?,?,?,?,?) ON CONFLICT(path) DO NOTHING",
                       (str(path), path.name, ext, duration, thumb, issue, min(8, duration) if duration else None))
            if all_photos:
                db.commit()
        print(f"{len(paths)} itens importados. {errors} avisos de prévia.")


class Gallery(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, data, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        return self.headers.get("Host") == self.server.hostport

    def connect(self):
        db = sqlite3.connect(self.server.db)
        db.row_factory = sqlite3.Row
        return db

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        addr = urlsplit(self.path)
        static = {"/": "index.html", "/gallery.css": "gallery.css", "/gallery.js": "gallery.js"}
        try:
            if addr.path in static:
                p = HERE / static[addr.path]
                return self.reply(p.read_bytes(), mimetypes.guess_type(p.name)[0] + "; charset=utf-8")
            with closing(self.connect()) as db:
                if addr.path == "/items":
                    rows = db.execute(f"SELECT {FIELDS} FROM media ORDER BY id")
                    return self.reply(json.dumps([dict(r) for r in rows]).encode())
                op, ident = addr.path.strip("/").split("/")
                row = db.execute("SELECT * FROM media WHERE id=?", (int(ident),)).fetchone()
            if not row:
                return self.send_error(404)
            path = Path(row["path"])
            if op == "thumb" and row["thumb"]:
                return self.reply(row["thumb"], "image/jpeg")
            with PREVIEW_LOCK:
                if op == "photo" and row["format"] != "MP4":
                    return self.reply(photo(path, 1600), "image/jpeg")
                if op == "clip" and row["duration"]:
                    query = parse_qs(addr.query)
                    offset = float(query.get("from", ["0"])[0])
                    length = float(query.get("length", ["12"])[0])
                    if not (0 <= offset < row["duration"] and 0 < length <= 12):
                        return self.send_error(400)
                    data = preview_clip(path, offset, min(length, row["duration"] - offset))
                    return self.reply(data, "video/mp4")
            self.send_error(404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except (OSError, ValueError, StopIteration, subprocess.SubprocessError):
            self.send_error(400, "Previa indisponivel")

    def do_POST(self):
        if not self.local() or self.headers.get("Origin") != "http://" + self.server.hostport:
            return self.send_error(403)
        try:
            if self.path != "/review" or self.headers.get("Content-Type") != "application/json":
                return self.send_error(404)
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size < 8192:
                return self.send_error(400)
            d = json.loads(self.rfile.read(size))
            if d["decision"] not in ("Pendente","Aprovado","Rejeitado") or d["cohort"] not in (
                    "A revisar","MA","Misturada","Outra turma"):
                raise ValueError()
            if any(not isinstance(d[k], str) or len(d[k]) > 240 for k in ("era","event","students")):
                raise ValueError()
            with closing(self.connect()) as db, db:
                row = db.execute("SELECT duration,format FROM media WHERE id=?", (d["id"],)).fetchone()
                if not row:
                    return self.send_error(404)
                start, end, keep = 0, None, False
                if row["format"] == "MP4":
                    if row["duration"]:
                        start, end = float(d["start"]), float(d["end"])
                        if not 0 <= start < end <= row["duration"]:
                            raise ValueError()
                    elif d["decision"] == "Aprovado":
                        raise ValueError()
                    keep = d["keep_audio"] is True
                update = db.execute("""UPDATE media SET decision=?,era=?,event=?,cohort=?,students=?,
                         start=?,end=?,keep_audio=?,revision=revision+1 WHERE id=? AND revision=?""",
                         (d["decision"],d["era"],d["event"],d["cohort"],d["students"],start,end,keep,
                          d["id"],d["revision"]))
                if not update.rowcount:
                    return self.send_error(409)
            self.reply(b'{"ok":true}')
        except (ValueError, KeyError, TypeError, sqlite3.InterfaceError):
            self.send_error(400, "Campos invalidos")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=DEFAULT)
    sub = parser.add_subparsers(dest="action", required=True)
    imp = sub.add_parser("import")
    imp.add_argument("source", type=Path)
    selection = imp.add_mutually_exclusive_group()
    selection.add_argument("--sample", type=int, choices=range(50,101), default=72)
    selection.add_argument("--all-photos", action="store_true")
    server = sub.add_parser("serve")
    server.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    project = args.project.resolve()
    if args.action == "import":
        import_catalog(project, args.source.resolve(), args.sample, args.all_photos)
    else:
        db = project / "catalog.sqlite3"
        if not db.is_file():
            parser.error("Importe uma amostra primeiro.")
        with ThreadingHTTPServer(("127.0.0.1", args.port), Gallery) as http:
            http.db = db
            http.hostport = f"127.0.0.1:{http.server_port}"
            print("Galeria em http://" + http.hostport, flush=True)
            http.serve_forever()


if __name__ == "__main__":
    main()
