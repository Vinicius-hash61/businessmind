"""Constroi data/retail.db (SQLite) a partir do xlsx: tabela crua `linhas` + views. Nada derivado e armazenado."""
import pathlib, sqlite3, time
import openpyxl

ROOT = pathlib.Path(__file__).resolve().parent.parent
XLSX = ROOT / "data" / "raw" / "online_retail_II.xlsx"
DB = ROOT / "data" / "retail.db"
DB.unlink(missing_ok=True)
con = sqlite3.connect(DB)
con.executescript("""
CREATE TABLE linhas (
  invoice TEXT, stockcode TEXT, descricao TEXT, quantidade INTEGER, data_hora TEXT,
  preco REAL, cliente_id INTEGER, pais TEXT, aba TEXT);
""")
wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
t0 = time.time(); total = 0
for ws in wb.worksheets:
    buf = []
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 0:
            cab = [str(c).strip() for c in row]; assert cab[:8] == ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"], cab
            continue
        inv, sc, desc, q, dt, price, cid, pais = row[:8]
        buf.append((str(inv), str(sc), desc, int(q), dt.strftime("%Y-%m-%d %H:%M:%S"), float(price), None if cid is None else int(cid), pais, ws.title))
        if len(buf) == 50000:
            con.executemany("INSERT INTO linhas VALUES (?,?,?,?,?,?,?,?,?)", buf); total += len(buf); buf = []
    if buf: con.executemany("INSERT INTO linhas VALUES (?,?,?,?,?,?,?,?,?)", buf); total += len(buf)
    print(f"aba '{ws.title}' lida; acumulado {total} linhas ({time.time()-t0:.0f}s)")
con.executescript("""
CREATE INDEX ix_linhas_data ON linhas(data_hora);
CREATE INDEX ix_linhas_cliente ON linhas(cliente_id);
-- Vendas validas: nao cancelamento (fatura 'C...'), quantidade e preco positivos, codigo de produto (comeca com digito;
-- exclui POST, DOT, M, D, BANK CHARGES, AMAZONFEE etc., que sao taxas/ajustes e nao produtos).
-- As duas abas do xlsx se sobrepoem (2010-12-01 a 2010-12-09: 22.523 linhas identicas nas duas; ver scripts/exp_E60b_sobreposicao_abas.py).
-- A tabela `linhas` fica fiel a fonte; esta view descarta, na aba 2, as linhas ate o fim da aba 1 para nao contar duas vezes.
CREATE VIEW linhas_unicas AS
  SELECT rowid AS id, * FROM linhas
  WHERE NOT (aba = 'Year 2010-2011' AND data_hora <= (SELECT MAX(data_hora) FROM linhas WHERE aba = 'Year 2009-2010'));
CREATE VIEW vendas AS
  SELECT id, invoice, stockcode, quantidade, preco, quantidade * preco AS valor,
         data_hora, date(data_hora) AS data, cliente_id, pais
  FROM linhas_unicas
  WHERE invoice NOT LIKE 'C%' AND quantidade > 0 AND preco > 0 AND stockcode GLOB '[0-9]*';
CREATE VIEW devolucoes AS
  SELECT id, invoice, stockcode, -quantidade AS quantidade, preco, -quantidade * preco AS valor,
         data_hora, date(data_hora) AS data, cliente_id, pais
  FROM linhas_unicas WHERE invoice LIKE 'C%' AND quantidade < 0 AND preco > 0 AND stockcode GLOB '[0-9]*';
-- Um registro por cliente identificado (Customer ID nao nulo). Pais: MIN() por haver clientes com mais de um pais.
CREATE VIEW clientes AS
  SELECT cliente_id, MIN(pais) AS pais, MIN(data) AS primeira_compra, MAX(data) AS ultima_compra,
         COUNT(DISTINCT invoice) AS pedidos
  FROM vendas WHERE cliente_id IS NOT NULL GROUP BY cliente_id;
""")
con.commit()
print("linhas:", con.execute("SELECT COUNT(*) FROM linhas").fetchone()[0], "| vendas:", con.execute("SELECT COUNT(*) FROM vendas").fetchone()[0],
      "| clientes:", con.execute("SELECT COUNT(*) FROM clientes").fetchone()[0], "| data de referencia (max):", con.execute("SELECT MAX(data) FROM vendas").fetchone()[0])
con.close(); print(f"banco: {DB.stat().st_size/1e6:.1f} MB")
