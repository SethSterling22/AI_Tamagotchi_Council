#!/usr/bin/env python3
"""AI Council · comparación de motores en un nodo: Ollama frente a llama.cpp, y modelos candidatos.

Mide en ESTE equipo (pensado para Ocelote, Pi 4 de 4 GB), con el mismo archivo GGUF en los dos motores:
  1. qwen3:1.7b en Ollama y en llama.cpp: lectura del prompt, generación y RAM.
  2. Caché de prefijo en ambos, guardar/restaurar la caché de llama.cpp en disco y caché KV en q8_0.
  3. LFM3-1.7B y qwen3:4b en llama.cpp, y una respuesta en español de cada uno para comparar.
  4. Decodificación especulativa: qwen3:0.6b como borrador de qwen3:1.7b y de qwen3:4b.
  5. (Aparte) Cuantizaciones: el mismo modelo con más o menos bits (velocidad, RAM y 5 pruebas de calidad).
No cambia la configuración de Ollama: solo descarga sus modelos de la RAM antes de medir llama.cpp.
Solo usa la biblioteca estándar de Python. Los textos de prueba son inventados (nada clínico).

Uso, en dos fases:
  python3 bench_motor.py preparar        # en primer plano: pide sudo, instala, descarga (~4 GB)
  nohup python3 bench_motor.py medir > ~/council-bench/medir.log 2>&1 &
  tail -f ~/council-bench/medir.log      # compila llama.cpp (~30-40 min) y mide (~40 min) (est.)
Al final imprime un bloque «RESULTADOS» para pegar y lo guarda en ~/council-bench/resultados_<fase>.jsonl.

Cuantizaciones (después de `preparar`, que deja compilado llama.cpp y los GGUF de Ollama y LFM3):
  python3 bench_motor.py preparar-cuant  # descarga ~8,5 GB de Hugging Face; comprueba antes el espacio libre
  nohup python3 bench_motor.py medir-cuant > ~/council-bench/cuant.log 2>&1 &   # ~3 h (est.)
  CUANT=lfm3,0.6b limita las variantes a las que contienen alguno de esos textos.

Variables opcionales: SKIP_4B=1 SKIP_LFM3=1 SKIP_SPEC=1 SKIP_LLAMACPP=1 THREADS=4 BENCH_DIR=~/council-bench
  MODEL_SMALL=qwen3:1.7b MODEL_BIG=qwen3:4b MODEL_DRAFT=qwen3:0.6b OLLAMA_URL=http://127.0.0.1:11434
Para borrar todo después:  rm -rf ~/council-bench ; ollama rm qwen3:4b qwen3:0.6b
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

DIR = os.path.expanduser(os.environ.get("BENCH_DIR", "~/council-bench"))
MODELS, SLOTS, SRC = os.path.join(DIR, "models"), os.path.join(DIR, "slots"), os.path.join(DIR, "llama.cpp")
BIN = os.path.join(SRC, "build", "bin")
OLL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
PORT = 18080
URL = f"http://127.0.0.1:{PORT}"
T = int(os.environ.get("THREADS") or os.cpu_count() or 4)
SMALL, BIG, DRAFT = (os.environ.get("MODEL_SMALL", "qwen3:1.7b"), os.environ.get("MODEL_BIG", "qwen3:4b"),
                     os.environ.get("MODEL_DRAFT", "qwen3:0.6b"))
LFM3_REPO, LFM3_QUANT = "LiquidAI/LFM3-1.7B-GGUF", "Q4_K_M"
skip = lambda k: os.environ.get(k) == "1"
RESULTS = []

PIZARRA = ("Pizarra del proyecto «Cenas de la semana». Objetivo: planear cinco cenas rápidas para dos personas, con un "
        "presupuesto moderado y sin repetir ingredientes principales. Restricciones: una cena sin carne, una con pescado, "
        "ninguna que tarde más de 30 minutos. Ideas ya propuestas: pasta con verduras asadas, tortilla de patatas, ensalada "
        "templada de lentejas, arroz salteado con huevo, salmón al horno con limón. Dudas abiertas: si hay horno todos los "
        "días, qué verduras están de temporada, cuánto cuesta el salmón y cómo ordenar las compras por tienda. ")
BASE = PIZARRA * 3
TAIL_A = "Lista numerada de 60 ideas de cenas rápidas para dos personas:\n1."
TAIL_B = "Lista numerada de 60 ingredientes que conviene tener en la despensa:\n1."
CHAT = [{"role": "system", "content": "Eres Ocelote, el constructor del AI Council. Hablas siempre en español."},
        {"role": "user", "content": "Haz una lista corta de compras para tres cenas rápidas: pasta, tortilla y ensalada. "
                                    "Agrupa por tipo de alimento."}]


# Cuantizaciones: (etiqueta, repositorio de Hugging Face, cuantización, archivo en MODELS). Sin repositorio = el GGUF
# ya lo dejó `preparar` (el de Ollama o el LFM3 Q4_K_M), así se comparan con lo medido antes.
QUANTS = [
    ("LFM3-1.7B QAD-Q4_0", LFM3_REPO, "QAD-Q4_0", "lfm3-1.7b-qad-q4_0"),
    ("LFM3-1.7B Q4_K_M", None, None, "lfm3-1.7b"),
    ("LFM3-1.7B Q6_K", LFM3_REPO, "Q6_K", "lfm3-1.7b-q6_k"),
    ("LFM3-1.7B Q8_0", LFM3_REPO, "Q8_0", "lfm3-1.7b-q8_0"),
    ("qwen3:1.7b Q3_K_M", "unsloth/Qwen3-1.7B-GGUF", "Q3_K_M", "qwen3-1.7b-q3_k_m"),
    ("qwen3:1.7b Q4_0", "unsloth/Qwen3-1.7B-GGUF", "Q4_0", "qwen3-1.7b-q4_0"),
    ("qwen3:1.7b Q4_K_M (Ollama)", None, None, "qwen3-1.7b"),
    ("qwen3:1.7b Q8_0", "unsloth/Qwen3-1.7B-GGUF", "Q8_0", "qwen3-1.7b-q8_0"),
    ("qwen3:0.6b Q3_K_M", "unsloth/Qwen3-0.6B-GGUF", "Q3_K_M", "qwen3-0.6b-q3_k_m"),
    ("qwen3:0.6b Q4_K_M", "unsloth/Qwen3-0.6B-GGUF", "Q4_K_M", "qwen3-0.6b-q4_k_m"),
    ("qwen3:0.6b (Ollama)", None, None, "qwen3-0.6b"),
]
SYS = CHAT[0]["content"]
# (nombre, petición, comprobación automática): «json» = JSON válido con need search|none; «tres» = exactamente
# tres viñetas; otro texto = la respuesta debe contenerlo. None = solo se lee a ojo.
CALIDAD = [
    ("compras", CHAT[1]["content"], None),
    ("resumen", f"{PIZARRA}\nResume la pizarra en exactamente tres viñetas cortas.", "tres"),
    ("json", f"{PIZARRA}\n¿Hace falta buscar algo en internet para avanzar? Responde SOLO con JSON, sin más texto: "
             '{"need": "search" o "none", "query": "texto corto"}', "json"),
    ("riesgo", f"{PIZARRA}\nEres Erizo, el crítico. Di en una sola frase el mayor riesgo del plan.", None),
    ("cuenta", "El salmón cuesta 18 € el kilo y cada ración lleva 150 g. ¿Cuánto cuesta el salmón de dos raciones? "
               "Responde solo con la cifra en euros.", "5,4"),
]


def prompt(tag, tail=TAIL_A):
    return f"[{tag}]\n{BASE}\n{tail}"  # una etiqueta distinta al principio evita reutilizar la caché


# ---------------------------------------------------------------- utilidades
def log(s):
    print(s, flush=True)


def http(method, url, body=None, timeout=3600):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    try:
        return json.loads(raw) if raw else {}
    except ValueError:
        return {"_text": raw.decode("utf-8", "replace")}


def run(cmd, **kw):
    log("$ " + " ".join(cmd))
    return subprocess.run(cmd, check=True, **kw)


def row(**kw):
    RESULTS.append(kw)
    log("   → " + json.dumps(kw, ensure_ascii=False))


def step(name, fn):
    """Un paso que falla no detiene los demás: se anota y se sigue."""
    log(f"\n== {name}")
    t0 = time.time()
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        log(f"   ✗ falló: {e!r}")
        RESULTS.append({"paso": name, "error": repr(e)[:300]})
    log(f"   ({time.time() - t0:.0f} s)")


def meminfo():
    d = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":", 1)
        d[k] = int(v.split()[0]) // 1024
    return d


def gguf(name):
    return os.path.join(MODELS, name.replace(":", "-").replace("/", "_") + ".gguf")


def is_gguf(path):
    try:
        with open(path, "rb") as f:
            return f.read(4) == b"GGUF"
    except OSError:
        return False


# ---------------------------------------------------------------- fase 1: preparar
def prepare_quant():
    os.makedirs(MODELS, exist_ok=True)
    for label, repo, quant, name in quants():
        dst = os.path.join(MODELS, name + ".gguf")
        if repo:
            hf_download(repo, quant, dst)
        elif not is_gguf(dst):
            log(f"aviso: falta {dst}, que deja «preparar»; «{label}» fallará al medir")
    log("\nListo. Ahora:  nohup python3 bench_motor.py medir-cuant > ~/council-bench/cuant.log 2>&1 &")


def quants():
    want = [w.strip().lower() for w in os.environ.get("CUANT", "").split(",") if w.strip()]
    return [q for q in QUANTS if not want or any(w in q[0].lower() for w in want)]


def prepare():
    os.makedirs(MODELS, exist_ok=True)
    os.makedirs(SLOTS, exist_ok=True)
    if not skip("SKIP_LLAMACPP"):
        missing = [c for c in ("git", "cmake", "g++", "make") if not shutil.which(c)]
        if missing:
            log(f"Faltan {', '.join(missing)}: los instalo (pide la contraseña de sudo).")
            run(["sudo", "apt-get", "update"])
            run(["sudo", "apt-get", "install", "-y", "git", "cmake", "build-essential"])
        if not os.path.isdir(SRC):
            run(["git", "clone", "--depth", "1", "https://github.com/ggml-org/llama.cpp", SRC])
    names = [SMALL] + ([] if skip("SKIP_SPEC") else [DRAFT]) + ([] if skip("SKIP_4B") else [BIG])
    for m in names:
        run(["ollama", "pull", m])
        if skip("SKIP_LLAMACPP"):
            continue
        dst = gguf(m)
        if is_gguf(dst):
            log(f"{dst} ya existe")
            continue
        blob = next((ln.split(None, 1)[1].strip() for ln in subprocess.run(["ollama", "show", "--modelfile", m],
                     capture_output=True, text=True, check=True).stdout.splitlines() if ln.startswith("FROM ")), None)
        if not blob or not blob.startswith("/"):
            raise RuntimeError(f"no encuentro el archivo GGUF de {m} en Ollama")
        if os.access(blob, os.R_OK):
            os.symlink(blob, dst)  # mismo archivo que usa Ollama: sin copiar
        else:
            run(["sudo", "cp", blob, dst])
            run(["sudo", "chown", f"{os.getuid()}:{os.getgid()}", dst])
        if not is_gguf(dst):
            raise RuntimeError(f"{dst} no parece un GGUF")
    if not skip("SKIP_LFM3") and not skip("SKIP_LLAMACPP"):
        download_lfm3()
    log("\nListo. Ahora:  nohup python3 bench_motor.py medir > ~/council-bench/medir.log 2>&1 &")


def hf_file(repo, quant):
    """Archivo GGUF de `repo` que termina exactamente en -<quant>.gguf (Q4_0 no coge QAD-Q4_0 si hay los dos)."""
    tree = http("GET", f"https://huggingface.co/api/models/{repo}/tree/main", timeout=60)
    files = [(f["path"], f.get("size") or 0) for f in tree if f["path"].endswith(".gguf")]
    hits = sorted((f for f in files if f[0].lower().endswith(f"-{quant.lower()}.gguf")), key=lambda f: len(f[0]))
    if not hits:
        raise RuntimeError(f"no hay {quant} en {repo}; archivos: {[f[0] for f in files]}")
    return hits[0]


def download_lfm3():
    hf_download(LFM3_REPO, LFM3_QUANT, gguf("lfm3-1.7b"))


def hf_download(repo, quant, dst):
    if is_gguf(dst):
        log(f"{dst} ya existe")
        return
    name, size = hf_file(repo, quant)
    free = shutil.disk_usage(MODELS).free
    if size and free < size + (1 << 30):  # deja 1 GB de margen
        raise RuntimeError(f"no cabe {name}: pesa {size >> 20} MB y quedan {free >> 20} MB libres")
    url = f"https://huggingface.co/{repo}/resolve/main/{name}"
    log(f"Descargando {url} ({size >> 20} MB)")
    if os.environ.get("DRY_DOWNLOAD") == "1":
        log("   (DRY_DOWNLOAD=1: no descargo)")
        return
    part, got, mark = dst + ".part", 0, 0
    with urllib.request.urlopen(url, timeout=120) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while chunk := r.read(1 << 20):
            f.write(chunk)
            got += len(chunk)
            if got - mark >= 100 << 20:
                mark = got
                log(f"   {got >> 20} / {total >> 20} MB")
    os.replace(part, dst)
    if not is_gguf(dst):
        raise RuntimeError(f"{dst} no parece un GGUF")


# ---------------------------------------------------------------- Ollama
def ollama_gen(model, p, n=128):
    r = http("POST", f"{OLL}/api/generate", {"model": model, "prompt": p, "raw": True, "stream": False,
                                             "options": {"num_ctx": 2048, "num_predict": n, "temperature": 0, "seed": 1}})
    pe, pd = r.get("prompt_eval_count", 0), r.get("prompt_eval_duration", 0) / 1e9
    ec, ed = r.get("eval_count", 0), r.get("eval_duration", 0) / 1e9
    return {"prompt_n": pe, "prompt_s": round(pd, 1), "prompt_tps": round(pe / pd, 1) if pd else None,
            "gen_n": ec, "gen_tps": round(ec / ed, 2) if ed else None, "carga_s": round(r.get("load_duration", 0) / 1e9, 1)}


def ollama_unload():
    for m in http("GET", f"{OLL}/api/ps").get("models", []):
        http("POST", f"{OLL}/api/generate", {"model": m["name"], "keep_alive": 0})
    for _ in range(30):
        if not http("GET", f"{OLL}/api/ps").get("models"):
            return
        time.sleep(1)


def rss_mb(name):
    # Por línea de órdenes y no por `comm`: el proceso que carga el modelo en Ollama («ollama runner») no siempre
    # se llama igual, y en Ocelote contar solo `comm == "ollama"` dio 41 MB con el modelo cargado.
    out = subprocess.run(["ps", "-eo", "rss=,args="], capture_output=True, text=True).stdout
    rows = (ln.split(None, 1) for ln in out.splitlines())
    return round(sum(int(r[0]) for r in rows if len(r) > 1 and name in r[1] and "bench_motor" not in r[1]) / 1024)


def bench_ollama():
    ollama_unload()
    base = meminfo()["MemAvailable"]
    first = ollama_gen(SMALL, prompt("o-calentar"), 16)
    cold = ollama_gen(SMALL, prompt("o-frio"))
    cached = ollama_gen(SMALL, prompt("o-frio", TAIL_B))
    row(motor="ollama", modelo=SMALL, carga_s=first["carga_s"], prompt_n=cold["prompt_n"], prompt_tps=cold["prompt_tps"],
        gen_tps=cold["gen_tps"], prompt_s_frio=cold["prompt_s"], prompt_s_con_cache=cached["prompt_s"],
        rss_mb=rss_mb("ollama"), ram_usada_mb=base - meminfo()["MemAvailable"])
    ollama_unload()


# ---------------------------------------------------------------- llama.cpp
def build():
    if all(os.path.exists(os.path.join(BIN, b)) for b in ("llama-server", "llama-bench")):
        log("llama.cpp ya compilado")
    else:
        jobs = 2 if meminfo()["MemTotal"] < 3000 else min(T, 3)  # compilar con 4 hilos puede agotar 4 GB
        run(["cmake", "-S", SRC, "-B", os.path.join(SRC, "build"), "-DCMAKE_BUILD_TYPE=Release"])
        run(["cmake", "--build", os.path.join(SRC, "build"), "-j", str(jobs), "--target", "llama-server", "llama-bench"])
    commit = subprocess.run(["git", "-C", SRC, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    ver = subprocess.run([os.path.join(BIN, "llama-server"), "--version"], capture_output=True, text=True)
    row(paso="llama.cpp", commit=commit, version=(ver.stdout + ver.stderr).strip().splitlines()[-1:])


def llama_bench(path, label, p=512, n=128, reps=2):
    out = subprocess.run([os.path.join(BIN, "llama-bench"), "-m", path, "-p", str(p), "-n", str(n), "-t", str(T),
                          "-r", str(reps), "-o", "json"], capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    pp = next((d["avg_ts"] for d in data if d.get("n_prompt") and not d.get("n_gen")), None)
    tg = next((d["avg_ts"] for d in data if d.get("n_gen") and not d.get("n_prompt")), None)
    row(motor="llama-bench", modelo=label, prompt_tps=round(pp, 1) if pp else None, gen_tps=round(tg, 2) if tg else None)


class Server:
    def __init__(self, path, *extra):
        self.cmd = [os.path.join(BIN, "llama-server"), "-m", path, "-c", "2048", "-np", "1", "-t", str(T), "--host", "127.0.0.1",
                    "--port", str(PORT), "--slot-save-path", SLOTS, "--metrics", *extra]
        self.logf = os.path.join(DIR, "server.log")

    def __enter__(self):
        log("$ " + " ".join(self.cmd))
        self.p = subprocess.Popen(self.cmd, stdout=open(self.logf, "w"), stderr=subprocess.STDOUT)
        t0 = time.time()
        while time.time() - t0 < 900:
            if self.p.poll() is not None:
                raise RuntimeError("llama-server terminó: " + " | ".join(open(self.logf).read().splitlines()[-5:]))
            try:
                if http("GET", f"{URL}/health", timeout=5).get("status") == "ok":
                    self.load_s = round(time.time() - t0, 1)
                    return self
            except Exception:  # noqa: BLE001  todavía cargando (503) o sin abrir el puerto
                pass
            time.sleep(1)
        raise RuntimeError("llama-server no arrancó en 15 min")

    def __exit__(self, *a):
        self.p.terminate()
        try:
            self.p.wait(30)
        except subprocess.TimeoutExpired:
            self.p.kill()

    def rss(self):
        for line in open(f"/proc/{self.p.pid}/status"):
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) // 1024

    def gen(self, p, n=128):
        r = http("POST", f"{URL}/completion", {"prompt": p, "n_predict": n, "temperature": 0, "cache_prompt": True, "id_slot": 0})
        t = r.get("timings", {})
        return {"prompt_n": t.get("prompt_n"), "prompt_s": round((t.get("prompt_ms") or 0) / 1000, 1),
                "prompt_tps": round(t.get("prompt_per_second") or 0, 1), "gen_n": t.get("predicted_n"),
                "gen_tps": round(t.get("predicted_per_second") or 0, 2), "cache_n": t.get("cache_n", r.get("tokens_cached"))}

    def ask(self, messages, n=300, temperature=0.0):
        r = http("POST", f"{URL}/v1/chat/completions", {"messages": messages, "max_tokens": n, "temperature": temperature,
                                                        "chat_template_kwargs": {"enable_thinking": False}})
        msg = (r.get("choices") or [{}])[0].get("message", {})
        text = msg.get("content") or ""
        t = r.get("timings", {})
        return {"piensa": ("<think>" in text) or bool(msg.get("reasoning_content")), "tokens": t.get("predicted_n"),
                "gen_tps": round(t.get("predicted_per_second") or 0, 2), "texto": text.strip()[:600]}

    def chat(self, label):
        row(respuesta=label, **self.ask(CHAT, temperature=0.1))

    def spec_metrics(self):
        txt = http("GET", f"{URL}/metrics").get("_text", "")
        vals = {ln.split()[0].split(":")[-1]: float(ln.split()[-1]) for ln in txt.splitlines()
                if ln.startswith("llamacpp:spec_decode")}
        return vals


def bench_llamacpp_small():
    ollama_unload()
    path = gguf(SMALL)
    llama_bench(path, SMALL)
    with Server(path) as s:
        s.gen(prompt("l-calentar"), 16)
        cold = s.gen(prompt("l-frio"))
        cached = s.gen(prompt("l-frio", TAIL_B))
        row(motor="llama-server", modelo=SMALL, carga_s=s.load_s, prompt_n=cold["prompt_n"], prompt_tps=cold["prompt_tps"],
            gen_tps=cold["gen_tps"], prompt_s_frio=cold["prompt_s"], prompt_s_con_cache=cached["prompt_s"],
            cache_n=cached["cache_n"], rss_mb=s.rss(), libre_mb=meminfo()["MemAvailable"])
        saved = http("POST", f"{URL}/slots/0?action=save", {"filename": "pizarra.bin"})
        s.chat(SMALL)
    size = os.path.getsize(os.path.join(SLOTS, "pizarra.bin")) >> 20
    with Server(path) as s:  # reiniciar = lo que pasa al cambiar de modelo: la caché en RAM se pierde
        rest = http("POST", f"{URL}/slots/0?action=restore", {"filename": "pizarra.bin"})
        after = s.gen(prompt("l-frio", TAIL_A))
        row(prueba="guardar/restaurar caché", modelo=SMALL, n_guardados=saved.get("n_saved"), archivo_mb=size,
            guardar_ms=(saved.get("timings") or {}).get("save_ms"), n_restaurados=rest.get("n_restored"),
            restaurar_ms=(rest.get("timings") or {}).get("restore_ms"), prompt_s_tras_restaurar=after["prompt_s"],
            prompt_n_tras_restaurar=after["prompt_n"])
    with Server(path, "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0") as s:
        s.gen(prompt("q-calentar"), 16)
        r = s.gen(prompt("q-frio"))
        row(motor="llama-server kv q8_0", modelo=SMALL, prompt_tps=r["prompt_tps"], gen_tps=r["gen_tps"], rss_mb=s.rss())


def bench_other(path, label, bench_args=(512, 128, 2)):
    ollama_unload()
    llama_bench(path, label, *bench_args)
    with Server(path) as s:
        s.gen(prompt("x-calentar"), 16)
        r = s.gen(prompt("x-frio"))
        row(motor="llama-server", modelo=label, carga_s=s.load_s, prompt_n=r["prompt_n"], prompt_tps=r["prompt_tps"],
            gen_tps=r["gen_tps"], rss_mb=s.rss(), libre_mb=meminfo()["MemAvailable"])
        s.chat(label)


def bench_spec(target, label):
    ollama_unload()
    with Server(gguf(target), "-md", gguf(DRAFT)) as s:
        s.gen(prompt("s-calentar"), 16)
        r = s.gen(prompt("s-frio"))
        row(motor="llama-server + borrador", modelo=label, borrador=DRAFT, gen_tps=r["gen_tps"], rss_mb=s.rss(),
            metricas=s.spec_metrics())


def grade(check, text):
    """Comprobación automática de una respuesta de CALIDAD: True/False, o None si solo se puede leer a ojo."""
    if check is None:
        return None
    if check == "json":
        try:
            d = json.loads(text[text.find("{"):text.rfind("}") + 1])
        except ValueError:
            return False
        return isinstance(d, dict) and d.get("need") in ("search", "none")
    if check == "tres":
        bullets = [ln for ln in text.splitlines() if re.match(r"\s*([-*•]|\d+[.)])\s", ln)]  # «**Título**» no cuenta
        return len(bullets) == 3
    return check in text.replace(".", ",")


def bench_quant(label, path):
    if not is_gguf(path):
        raise RuntimeError(f"falta {path}: ejecuta antes «preparar-cuant»")
    ollama_unload()
    llama_bench(path, label, 256, 64, 2)
    with Server(path) as s:
        for name, text, check in CALIDAD:
            r = s.ask([{"role": "system", "content": SYS}, {"role": "user", "content": text}])
            row(cuant=label, prueba=name, ok=grade(check, r["texto"]), **r)
        row(cuant=label, archivo_mb=os.path.getsize(path) >> 20, rss_mb=s.rss(), carga_s=s.load_s)


def system_info():
    m = meminfo()
    board = open("/proc/device-tree/model").read().strip("\x00\n") if os.path.exists("/proc/device-tree/model") else ""
    temp = thr = None
    if shutil.which("vcgencmd"):
        temp = subprocess.run(["vcgencmd", "measure_temp"], capture_output=True, text=True).stdout.strip()
        thr = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True).stdout.strip()
    try:
        ov = http("GET", f"{OLL}/api/version", timeout=5).get("version")
    except Exception:  # noqa: BLE001
        ov = None
    row(paso="sistema", placa=board, ram_mb=m["MemTotal"], libre_mb=m["MemAvailable"], temp=temp, throttled=thr,
        ollama=ov, hilos=T, fecha=time.strftime("%Y-%m-%d %H:%M"))


def measure():
    step("sistema", system_info)
    step(f"Ollama · {SMALL}", bench_ollama)
    if not skip("SKIP_LLAMACPP"):
        step("compilar llama.cpp", build)
        step(f"llama.cpp · {SMALL}", bench_llamacpp_small)
        if not skip("SKIP_LFM3"):
            step("llama.cpp · LFM3-1.7B", lambda: bench_other(gguf("lfm3-1.7b"), "LFM3-1.7B"))
        if not skip("SKIP_4B"):
            step(f"llama.cpp · {BIG}", lambda: bench_other(gguf(BIG), BIG, (256, 64, 1)))
        if not skip("SKIP_SPEC"):
            step(f"especulativa · {SMALL}", lambda: bench_spec(SMALL, SMALL))
            if not skip("SKIP_4B"):
                step(f"especulativa · {BIG}", lambda: bench_spec(BIG, BIG))
    step("sistema al terminar", system_info)
    report("medir")


def measure_quant():
    step("sistema", system_info)
    step("compilar llama.cpp", build)
    for label, _, _, name in quants():
        step(f"cuantización · {label}", lambda l=label, n=name: bench_quant(l, os.path.join(MODELS, n + ".gguf")))
    step("sistema al terminar", system_info)
    report("medir-cuant")


def report(phase):
    out = os.path.join(DIR, f"resultados_{phase}.jsonl")
    with open(out, "w") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in RESULTS)
    log("\n=== RESULTADOS (pega desde esta línea) ===")
    for r in RESULTS:
        log(json.dumps(r, ensure_ascii=False))
    log("=== FIN RESULTADOS ===")
    log(f"(también en {out})")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "preparar":
        prepare()
    elif cmd == "medir":
        os.makedirs(SLOTS, exist_ok=True)
        measure()
    elif cmd == "preparar-cuant":
        prepare_quant()
    elif cmd == "medir-cuant":
        os.makedirs(SLOTS, exist_ok=True)
        measure_quant()
    else:
        sys.exit(__doc__)
