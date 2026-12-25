import json, os, re, smtplib, time, unicodedata, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import parsedate_to_datetime

UFS = dict(x.split(":") for x in ("AC:do Acre,AL:de Alagoas,AP:do Amapá,AM:do Amazonas,BA:da Bahia,CE:do Ceará,"
 "ES:do Espírito Santo,GO:de Goiás,MA:do Maranhão,MT:de Mato Grosso,MS:de Mato Grosso do Sul,MG:de Minas Gerais,"
 "PA:do Pará,PB:da Paraíba,PR:do Paraná,PE:de Pernambuco,PI:do Piauí,RJ:do Rio de Janeiro,RN:do Rio Grande do Norte,"
 "RS:do Rio Grande do Sul,RO:de Rondônia,RR:de Roraima,SC:de Santa Catarina,SP:de São Paulo,SE:de Sergipe,TO:do Tocantins").split(","))

# Situação salarial (revise sempre): "sim" >= R$ 20 mil, "nao" abaixo; o resto é "a confirmar"
SALARIO = {"TCU":"sim","CGU":"sim","TCE-SP":"sim","TCE-RJ":"sim","TCE-GO":"nao","CGE-CE":"nao"}

# Ordem importa: a primeira fase que casar vence
FASES = [("Banca", r"\bbanca\b|organizadora (definida|contratada|escolhida)"),
 ("Termo de referência", r"termo de referencia|projeto basico"),
 ("Comissão", r"comissao"),
 ("Autorização", r"autoriza"),
 ("Orçamento ou lei", r"\bploa\b|\bloa\b|orcament|projeto de lei|cria\w* (\d+ )?(cargos|vagas)"),
 ("Anúncio ou estudo", r"anuncia|confirma|previst|estud|novo concurso|deve (sair|abrir|publicar)|adiad|suspens")]
POS = r"inscric|gabarito|resultado|convoca|nomea|homolog|local de prova|edital (e )?(publicado|divulgado|aberto)"

def norm(t):
    return unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()

def orgaos():
    yield "TCU", "Tribunal de Contas da União", r"\btcu\b|tribunal de contas da uniao"
    yield "CGU", "Controladoria-Geral da União", r"\bcgu\b|controladoria.geral da uniao"
    for uf, est in UFS.items():
        u, e = uf.lower(), norm(est) + (r"(?! do sul)" if uf == "MT" else r"\b")
        yield f"TCE-{uf}", f"Tribunal de Contas do Estado {est}", rf"\btce[\s\-/]?{u}\b|tribunal de contas (do estado )?{e}"
        yield f"CGE-{uf}", f"Controladoria-Geral do Estado {est}", rf"\bcge[\s\-/]?{u}\b|controladoria.geral (do estado )?{e}"
    yield "TCDF", "Tribunal de Contas do Distrito Federal", r"\btc.?df\b|tribunal de contas do distrito federal"
    yield "CGDF", "Controladoria-Geral do Distrito Federal", r"\bcg.?df\b|controladoria.geral do distrito federal"
    for uf in ("BA", "GO", "PA"):
        yield f"TCM-{uf}", f"Tribunal de Contas dos Municípios {UFS[uf]}", rf"\btcm[\s\-/]?{uf.lower()}\b|tribunal de contas dos municipios {norm(UFS[uf])}\b"

def fase(titulo):
    t = norm(titulo)
    if re.search(POS, t): return None
    return next((n for n, r in FASES if re.search(r, t)), None)

def buscar(sigla, nome):
    q = f'("{sigla}" OR "{sigla.replace("-", " ")}" OR "{nome}") concurso when:14d'
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": "pt-BR", "gl": "BR", "ceid": "BR:pt-419"})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return ET.fromstring(r.read()).findall(".//item")

def avisar(texto):
    tk, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tk and chat:
        for i in range(0, len(texto), 3900):
            corpo = urllib.parse.urlencode({"chat_id": chat, "text": texto[i:i+3900]}).encode()
            urllib.request.urlopen(f"https://api.telegram.org/bot{tk}/sendMessage", corpo, timeout=30)
    user, senha = os.getenv("EMAIL_USER"), os.getenv("EMAIL_PASS")
    if user and senha:
        m = EmailMessage()
        m["Subject"], m["From"], m["To"] = "Concursos de controle: novidades", user, user
        m.set_content(texto)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(user, senha); s.send_message(m)
    if not ((tk and chat) or (user and senha)):
        print("Nenhum canal de alerta configurado.\n" + texto)

def main():
    try: dados = json.load(open("dados.json", encoding="utf-8"))
    except FileNotFoundError: dados = {"itens": []}
    vistos = {i["chave"] for i in dados["itens"]}
    novos, falhas, lista = [], [], list(orgaos())
    for sigla, nome, padrao in lista:
        try: itens = buscar(sigla, nome)
        except Exception as ex:
            falhas.append(sigla); print(sigla, ex); continue
        for it in itens:
            titulo = it.findtext("title", "")
            f = fase(titulo)
            chave = sigla + "|" + norm(titulo.rsplit(" - ", 1)[0])
            if not f or chave in vistos or not re.search(padrao, norm(titulo)): continue
            vistos.add(chave)
            novos.append({"chave": chave, "orgao": sigla, "fase": f, "titulo": titulo, "link": it.findtext("link"),
                "data": parsedate_to_datetime(it.findtext("pubDate")).isoformat(), "salario": SALARIO.get(sigla, "confirmar")})
        time.sleep(1)
    if len(falhas) == len(lista): raise SystemExit("Todas as buscas falharam")
    # Um alerta por órgão e fase a cada 7 dias, para a mesma notícia não repetir
    corte = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    ja = {(i["orgao"], i["fase"]) for i in dados["itens"] if i.get("avisado", "") > corte}
    linhas = []
    for n in sorted(novos, key=lambda x: x["data"], reverse=True):
        k = (n["orgao"], n["fase"])
        if n["salario"] == "nao" or k in ja: continue
        ja.add(k); n["avisado"] = datetime.now(timezone.utc).isoformat()
        nota = "" if n["salario"] == "sim" else " (salário a confirmar)"
        linhas.append(f'{n["orgao"]} | {n["fase"]}{nota}\n{n["titulo"]}\n{n["link"]}')
    if linhas: avisar("\n\n".join(linhas))
    dados = {"atualizado": datetime.now(timezone.utc).isoformat(), "falhas": falhas,
             "itens": sorted(novos + dados["itens"], key=lambda x: x["data"], reverse=True)[:1500]}
    json.dump(dados, open("dados.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__": main()
