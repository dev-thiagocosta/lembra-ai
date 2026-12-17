"""Nucleo do LembraAi: tarefas, parser de linguagem natural e IA opcional."""
import json
import os
import re
import sys
import unicodedata
import urllib.request
import uuid
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
RAIZ = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else BASE
DADOS = RAIZ / "dados.json"

PADRAO = {
    "update_url": "https://github.com/dev-thiagocosta/lembra-ai/releases/latest/download/manifest.json",
    "openai_api_key": "",
    "openai_model": "gpt-4o-mini",
    "usar_ia": True,
    "nome": "",
    "lembrete_antes_min": 0,
    "lembrete_som": True,
    "lembrete_repetir_min": 5,
}


def carregar_config():
    config = dict(PADRAO)
    for caminho in (BASE / "config.json", RAIZ / "config.json"):
        if caminho.exists():
            try:
                config.update({k: v for k, v in
                               json.loads(caminho.read_text(encoding="utf-8")).items()
                               if v not in ("", None)})
            except Exception:
                pass
    return config


def salvar_config(config):
    (RAIZ / "config.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


def carregar_dados():
    if DADOS.exists():
        try:
            dados = json.loads(DADOS.read_text(encoding="utf-8"))
            dados.setdefault("tarefas", [])
            dados.setdefault("xp", 0)
            dados.setdefault("streak", 0)
            dados.setdefault("ultimo_dia", "")
            return dados
        except Exception:
            pass
    return {"tarefas": [], "xp": 0, "streak": 0, "ultimo_dia": ""}


def salvar_dados(dados):
    DADOS.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))


DIAS_SEMANA = {"segunda": 0, "terca": 1, "quarta": 2, "quinta": 3,
               "sexta": 4, "sabado": 5, "domingo": 6}


def interpretar(texto, agora=None):
    """Parser local em portugues: 'pagar boleto amanha as 9h #financeiro !alta'."""
    agora = agora or datetime.now()
    original = texto.strip()
    norm = sem_acento(original).lower()
    vencimento = None
    prioridade = "normal"
    categoria = ""

    m = re.search(r"#(\w+)", original)
    if m:
        categoria = m.group(1).title()
    if any(p in norm for p in ("urgente", "!alta", "prioridade alta")):
        prioridade = "alta"
    elif "!baixa" in norm:
        prioridade = "baixa"

    m = re.search(r"em (\d+)\s*(min|minutos?|h|horas?|dias?)", norm)
    if m:
        qtd, unidade = int(m.group(1)), m.group(2)
        if unidade.startswith("min"):
            vencimento = agora + timedelta(minutes=qtd)
        elif unidade.startswith("h"):
            vencimento = agora + timedelta(hours=qtd)
        else:
            vencimento = agora + timedelta(days=qtd)

    hora = None
    m = re.search(r"(?:as|às)?\s*(\d{1,2})[:h](\d{2})?\b", norm)
    if m and int(m.group(1)) <= 23:
        hora = (int(m.group(1)), int(m.group(2) or 0))

    if vencimento is None:
        dia = None
        if "depois de amanha" in norm:
            dia = agora + timedelta(days=2)
        elif "amanha" in norm:
            dia = agora + timedelta(days=1)
        elif "hoje" in norm:
            dia = agora
        else:
            m = re.search(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?", norm)
            if m:
                ano = int(m.group(3)) if m.group(3) else agora.year
                if ano < 100:
                    ano += 2000
                try:
                    dia = agora.replace(day=int(m.group(1)), month=int(m.group(2)), year=ano)
                except ValueError:
                    dia = None
            if dia is None:
                for nome, indice in DIAS_SEMANA.items():
                    if nome in norm:
                        delta = (indice - agora.weekday()) % 7 or 7
                        dia = agora + timedelta(days=delta)
                        break
        if dia is not None or hora is not None:
            dia = dia or agora
            h, mi = hora or (9, 0)
            vencimento = dia.replace(hour=h, minute=mi, second=0, microsecond=0)
            if vencimento <= agora and "hoje" not in norm and hora is not None and dia.date() == agora.date():
                vencimento += timedelta(days=1)

    titulo = original
    titulo = re.sub(r"#\w+", "", titulo)
    titulo = re.sub(r"!(alta|baixa)", "", titulo, flags=re.I)
    titulo = re.sub(r"\b(hoje|amanhã|amanha|depois de amanhã|depois de amanha|urgente)\b",
                    "", titulo, flags=re.I)
    titulo = re.sub(r"\bem \d+\s*(min|minutos?|h|horas?|dias?)\b", "", titulo, flags=re.I)
    titulo = re.sub(r"\b(às|as)?\s*\d{1,2}[:h]\d{0,2}\b", "", titulo, flags=re.I)
    titulo = re.sub(r"\b(segunda|terça|terca|quarta|quinta|sexta|sábado|sabado|domingo)(-feira)?\b",
                    "", titulo, flags=re.I)
    titulo = re.sub(r"\s+", " ", titulo).strip(" -–—")
    if titulo:
        titulo = titulo[0].upper() + titulo[1:]
    return {
        "id": uuid.uuid4().hex[:12],
        "titulo": titulo or original,
        "vencimento": vencimento.isoformat(timespec="minutes") if vencimento else "",
        "prioridade": prioridade,
        "categoria": categoria,
        "feita": False,
        "criada_em": agora.isoformat(timespec="minutes"),
        "lembrete_enviado": "",
        "subtarefas": [],
    }


def interpretar_ia(texto, config):
    chave = (config.get("openai_api_key") or "").strip()
    if not chave:
        raise ValueError("Chave da OpenAI nao configurada.")
    agora = datetime.now()
    prompt = (
        f"Agora e {agora.strftime('%Y-%m-%d %H:%M')} ({agora.strftime('%A')}). "
        "Interprete o pedido de lembrete/tarefa e responda SOMENTE JSON valido com: "
        "titulo (curto, imperativo), vencimento (ISO 'AAAA-MM-DDTHH:MM' ou vazio), "
        "prioridade (alta|normal|baixa), categoria (uma palavra ou vazio), "
        "subtarefas (lista de ate 4 passos curtos, ou vazia). Nao invente data se nao houver pista."
    )
    corpo = json.dumps({
        "model": config.get("openai_model") or "gpt-4o-mini",
        "messages": [{"role": "system", "content": prompt},
                     {"role": "user", "content": texto}],
        "response_format": {"type": "json_object"},
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions", data=corpo,
        headers={"Authorization": f"Bearer {chave}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        dados = json.loads(resp.read().decode("utf-8"))
    bruto = json.loads(dados["choices"][0]["message"]["content"])
    tarefa = interpretar(texto)
    if bruto.get("titulo"):
        tarefa["titulo"] = str(bruto["titulo"]).strip()
    if bruto.get("vencimento"):
        tarefa["vencimento"] = str(bruto["vencimento"]).strip()[:16]
    if bruto.get("prioridade") in ("alta", "normal", "baixa"):
        tarefa["prioridade"] = bruto["prioridade"]
    if bruto.get("categoria"):
        tarefa["categoria"] = str(bruto["categoria"]).strip().title()
    if isinstance(bruto.get("subtarefas"), list):
        tarefa["subtarefas"] = [str(s) for s in bruto["subtarefas"][:4]]
    return tarefa


def quando_texto(vencimento):
    if not vencimento:
        return "Sem data"
    try:
        dt = datetime.fromisoformat(vencimento)
    except ValueError:
        return vencimento
    hoje = datetime.now().date()
    if dt.date() == hoje:
        return f"Hoje {dt:%H:%M}"
    if dt.date() == hoje + timedelta(days=1):
        return f"Amanhã {dt:%H:%M}"
    if dt.date() < hoje:
        return f"Atrasada · {dt:%d/%m %H:%M}"
    return dt.strftime("%a %d/%m %H:%M").title()
