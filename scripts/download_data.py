"""Baixa o UCI Online Retail II (CC BY 4.0) e imprime tamanho + SHA-256. Fonte: https://archive.ics.uci.edu/dataset/502/online+retail+ii"""
import hashlib, pathlib, urllib.request, zipfile

RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"
URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
RAW.mkdir(parents=True, exist_ok=True)
z = RAW / "online_retail_ii.zip"
if not z.exists():
    z.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=300).read())
print(f"{z.name}: {z.stat().st_size/1e6:.2f} MB sha256={hashlib.sha256(z.read_bytes()).hexdigest()}\nfonte={URL}")
with zipfile.ZipFile(z) as zf:
    zf.extractall(RAW)
    print("extraido:", [(i.filename, i.file_size) for i in zf.infolist()])
