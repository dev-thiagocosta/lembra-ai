"""
LembraAi — TO-DO com IA que lembra voce de fazer as coisas.
Visual azul, minimalista e gamificado (XP + sequencia), icones de linha.
Minimiza para a bandeja, notifica no horario, atualiza sozinho via GitHub.
"""
import hashlib
import json
import os
import subprocess
import sys
import threading
import traceback
import urllib.request
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QSize, QByteArray, Signal, QObject, QDateTime
from PySide6.QtGui import QGuiApplication, QIcon, QPixmap, QPainter, QColor, QAction
from PySide6.QtWidgets import (
    QApplication, QWidget, QFrame, QLabel, QPushButton, QLineEdit,
    QHBoxLayout, QVBoxLayout, QScrollArea, QDialog, QComboBox, QCheckBox,
    QProgressBar, QSystemTrayIcon, QMenu, QDateTimeEdit,
)

import core

BASE = Path(__file__).resolve().parent
RAIZ = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else BASE
VERSAO = "1.2.0"
AZUL = "#0ea5e9"
AZUL_ESCURO = "#0284c7"

ESTILO = """
QFrame#container {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 24px;
}
QLabel { color: #0f172a; font-family: "Segoe UI"; background: transparent; }
QLabel#titulo { font-size: 20px; font-weight: 800; color: #0c4a6e; }
QLabel#status { color: #64748b; font-size: 12px; }
QLabel#secao { color: #0284c7; font-size: 11px; font-weight: 800; letter-spacing: 1px; }
QLabel#tarefa { font-size: 14px; font-weight: 600; }
QLabel#meta { color: #64748b; font-size: 11px; }
QLabel#xp { color: #ff9600; font-size: 13px; font-weight: 800; }
QLabel#streak { color: #ff4b4b; font-size: 13px; font-weight: 800; }
QPushButton {
    color: #0284c7; background: #ffffff;
    border: 2px solid #e2e8f0; border-bottom: 4px solid #cbd5e1;
    border-radius: 14px; padding: 8px 14px;
    font-family: "Segoe UI"; font-size: 13px; font-weight: 700;
}
QPushButton:hover { background: #eff6ff; }
QPushButton:pressed { border-bottom: 2px solid #cbd5e1; }
QPushButton:disabled { color: #a8b8c6; }
QPushButton#primario {
    background: #0ea5e9; color: #ffffff;
    border: 2px solid #0ea5e9; border-bottom: 4px solid #0284c7;
}
QPushButton#primario:hover { background: #38bdf8; }
QPushButton#icone { background: transparent; border: none; padding: 6px; }
QPushButton#icone:hover { background: rgba(14,165,233,18); border-radius: 10px; }
QPushButton#chip { padding: 5px 12px; border-radius: 999px; font-size: 12px; }
QPushButton#chipAtivo {
    padding: 5px 12px; border-radius: 999px; font-size: 12px;
    background: #0ea5e9; color: #ffffff; border: 2px solid #0ea5e9;
}
QLineEdit {
    color: #0f172a; background: #ffffff;
    border: 2px solid #e2e8f0; border-radius: 14px;
    padding: 10px 14px; font-family: "Segoe UI"; font-size: 14px;
    selection-background-color: #0ea5e9;
}
QLineEdit:focus { border: 2px solid #0ea5e9; }
QComboBox {
    color: #0f172a; background: #ffffff;
    border: 2px solid #e2e8f0; border-radius: 12px;
    padding: 8px 12px; font-family: "Segoe UI"; font-size: 13px;
}
QComboBox QAbstractItemView {
    color: #0f172a; background: #ffffff; border: 1px solid #cbd5e1;
    selection-background-color: rgba(14,165,233,28);
}
QCheckBox { color: #0f172a; font-family: "Segoe UI"; font-size: 13px; background: transparent; }
QFrame#cartao {
    background: #ffffff; border: 2px solid #e2e8f0;
    border-bottom: 4px solid #e2e8f0; border-radius: 16px;
}
QFrame#cartaoAtrasado {
    background: #fff5f5; border: 2px solid #ffd7d7;
    border-bottom: 4px solid #ffd7d7; border-radius: 16px;
}
QProgressBar {
    background: #e2e8f0; border: none; border-radius: 6px;
    height: 12px; color: transparent;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #58cc02, stop:1 #7ee02e);
    border-radius: 6px;
}
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #bae6fd; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


def icone(nome, cor="#0284c7", tamanho=18):
    tracos = {
        "check": '<path d="m5 13 4 4L19 7"/>',
        "plus": '<path d="M12 5v14M5 12h14"/>',
        "sparkles": '<path d="M12 3l1.8 4.6L18 9l-4.2 1.4L12 15l-1.8-4.6L6 9l4.2-1.4z"/><path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9z"/>',
        "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9 17 7M7 17l-2.1 2.1"/>',
        "x": '<path d="M6 6l12 12M18 6 6 18"/>',
        "bell": '<path d="M6 9a6 6 0 0 1 12 0c0 5 2 6 2 6H4s2-1 2-6"/><path d="M10 20a2 2 0 0 0 4 0"/>',
        "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
        "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
        "flame": '<path d="M12 3c1 3-2 4.5-2 7a4 4 0 0 0 8 0c0-1-.5-2-1-3 2 1.5 3 3.5 3 6a8 8 0 1 1-16 0c0-5 5-7 8-10z"/>',
        "star": '<path d="m12 3 2.7 5.6 6.1.8-4.5 4.2 1.1 6-5.4-3-5.4 3 1.1-6L3.2 9.4l6.1-.8z"/>',
        "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/>',
        "snooze": '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M5 3 2 6M19 3l3 3"/>',
        "refresh": '<path d="M20 12a8 8 0 1 1-2.34-5.66M20 4v5h-5"/>',
        "list": '<path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01"/>',
        "trophy": '<path d="M8 4h8v5a4 4 0 0 1-8 0z"/><path d="M8 5H5a3 3 0 0 0 3 4M16 5h3a3 3 0 0 1-3 4M12 13v4M8 21h8M10 17h4l.5 4h-5z"/>',
    }
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
           f'fill="none" stroke="{cor}" stroke-width="1.9" '
           f'stroke-linecap="round" stroke-linejoin="round">{tracos[nome]}</svg>')
    try:
        from PySide6.QtSvg import QSvgRenderer
        render = QSvgRenderer(QByteArray(svg.encode()))
        pix = QPixmap(tamanho * 2, tamanho * 2)
        pix.fill(Qt.transparent)
        pintor = QPainter(pix)
        render.render(pintor)
        pintor.end()
        return QIcon(pix)
    except Exception:
        return QIcon()


def mascote(tamanho=54):
    """Corujinha azul desenhada em SVG, mascote do app."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
    <ellipse cx="50" cy="56" rx="38" ry="40" fill="#0ea5e9"/>
    <ellipse cx="50" cy="70" rx="24" ry="24" fill="#e0f2fe"/>
    <circle cx="35" cy="44" r="13" fill="#ffffff"/>
    <circle cx="65" cy="44" r="13" fill="#ffffff"/>
    <circle cx="36" cy="46" r="6" fill="#0f172a"/>
    <circle cx="64" cy="46" r="6" fill="#0f172a"/>
    <circle cx="38" cy="44" r="2" fill="#ffffff"/>
    <circle cx="66" cy="44" r="2" fill="#ffffff"/>
    <path d="M42 58h16l-8 9z" fill="#ff9600"/>
    <path d="M20 30c6-8 14-12 22-12M80 30c-6-8-14-12-22-12" stroke="#0284c7"
          stroke-width="6" fill="none" stroke-linecap="round"/>
    </svg>"""
    try:
        from PySide6.QtSvg import QSvgRenderer
        render = QSvgRenderer(QByteArray(svg.encode()))
        pix = QPixmap(tamanho * 2, tamanho * 2)
        pix.fill(Qt.transparent)
        pintor = QPainter(pix)
        render.render(pintor)
        pintor.end()
        return pix
    except Exception:
        return QPixmap()


class Ponte(QObject):
    tarefa_ia = Signal(dict)
    erro_ia = Signal(str)
    atualizacao = Signal(str, int)


class Toast(QWidget):
    def __init__(self, titulo, detalhe, ao_clicar, ao_adiar=None, ao_concluir=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self._ao_clicar = ao_clicar
        frame = QFrame(self)
        frame.setObjectName("container")
        frame.setStyleSheet(ESTILO)
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)
        sino = QLabel()
        sino.setPixmap(icone("bell", AZUL, 26).pixmap(26, 26))
        layout.addWidget(sino)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        t = QLabel(titulo)
        t.setObjectName("tarefa")
        t.setWordWrap(True)
        d = QLabel(detalhe)
        d.setObjectName("status")
        d.setWordWrap(True)
        textos.addWidget(t)
        textos.addWidget(d)
        layout.addLayout(textos, 1)
        if ao_concluir:
            btn_ok = QPushButton("Concluir")
            btn_ok.setObjectName("primario")
            btn_ok.setIcon(icone("check", "#ffffff"))
            btn_ok.clicked.connect(lambda: (self.close(), ao_concluir()))
            layout.addWidget(btn_ok)
        if ao_adiar:
            btn = QPushButton("Adiar 10 min")
            btn.setIcon(icone("snooze"))
            btn.clicked.connect(lambda: (self.close(), ao_adiar()))
            layout.addWidget(btn)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        self.resize(440, 104)
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.move(area.right() - self.width() - 18, area.bottom() - self.height() - 18)
        QTimer.singleShot(30000, self.close)

    def mousePressEvent(self, _evento):
        self.close()
        self._ao_clicar()


class App(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.config = core.carregar_config()
        self.dados = core.carregar_dados()
        self.filtro = "hoje"
        self.toast = None
        self._arrasto = None

        self.ponte = Ponte()
        self.ponte.tarefa_ia.connect(self._adicionar_tarefa)
        self.ponte.erro_ia.connect(lambda e: self.status.setText(e))
        self.ponte.atualizacao.connect(self._progresso_atualizacao)

        self._montar()
        self._iniciar_bandeja()
        self._posicionar()
        self._atualizar_lista()

        self.relogio = QTimer(self)
        self.relogio.setInterval(20000)
        self.relogio.timeout.connect(self._verificar_lembretes)
        self.relogio.start()
        QTimer.singleShot(1500, self._verificar_lembretes)

    # ---------- interface ----------
    def _montar(self):
        self.container = QFrame(self)
        self.container.setObjectName("container")
        self.container.setStyleSheet(ESTILO)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.container)
        layout = QVBoxLayout(self.container)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)

        topo = QHBoxLayout()
        topo.setSpacing(12)
        foto = QLabel()
        foto.setPixmap(mascote(52))
        topo.addWidget(foto)
        textos = QVBoxLayout()
        textos.setSpacing(1)
        titulo = QLabel("LembraAí")
        titulo.setObjectName("titulo")
        self.status = QLabel("O que você precisa lembrar?")
        self.status.setObjectName("status")
        textos.addWidget(titulo)
        textos.addWidget(self.status)
        topo.addLayout(textos, 1)
        self.lbl_streak = QLabel()
        self.lbl_streak.setObjectName("streak")
        self.lbl_xp = QLabel()
        self.lbl_xp.setObjectName("xp")
        topo.addWidget(self.lbl_streak)
        topo.addWidget(self.lbl_xp)
        btn_config = QPushButton()
        btn_config.setObjectName("icone")
        btn_config.setIcon(icone("settings", "#64748b"))
        btn_config.setToolTip("Configurações")
        btn_config.setCursor(Qt.PointingHandCursor)
        btn_config.clicked.connect(self.abrir_configuracoes)
        topo.addWidget(btn_config)
        btn_fechar = QPushButton()
        btn_fechar.setObjectName("icone")
        btn_fechar.setIcon(icone("x", "#64748b"))
        btn_fechar.setToolTip("Minimizar para a bandeja")
        btn_fechar.setCursor(Qt.PointingHandCursor)
        btn_fechar.clicked.connect(self.minimizar_bandeja)
        topo.addWidget(btn_fechar)
        layout.addLayout(topo)

        self.progresso_dia = QProgressBar()
        self.progresso_dia.setRange(0, 100)
        self.progresso_dia.setTextVisible(False)
        layout.addWidget(self.progresso_dia)
        self.lbl_progresso = QLabel("")
        self.lbl_progresso.setObjectName("meta")
        layout.addWidget(self.lbl_progresso)

        entrada = QHBoxLayout()
        entrada.setSpacing(8)
        self.campo = QLineEdit()
        self.campo.setPlaceholderText("Ex.: pagar boleto amanhã às 9h #financeiro")
        self.campo.returnPressed.connect(self.adicionar)
        entrada.addWidget(self.campo, 1)
        self.btn_ia = QPushButton("IA")
        self.btn_ia.setIcon(icone("sparkles", "#a560e8"))
        self.btn_ia.setToolTip("Interpretar e quebrar em passos com IA")
        self.btn_ia.setCursor(Qt.PointingHandCursor)
        self.btn_ia.clicked.connect(self.adicionar_com_ia)
        entrada.addWidget(self.btn_ia)
        btn_add = QPushButton("Adicionar")
        btn_add.setObjectName("primario")
        btn_add.setIcon(icone("plus", "#ffffff"))
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.clicked.connect(self.adicionar)
        entrada.addWidget(btn_add)
        layout.addLayout(entrada)

        detalhes = QHBoxLayout()
        detalhes.setSpacing(8)
        self.chk_data = QCheckBox("Data e horário")
        self.chk_data.setChecked(False)
        self.campo_data = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600))
        self.campo_data.setCalendarPopup(True)
        self.campo_data.setDisplayFormat("dd/MM/yyyy HH:mm")
        self.campo_data.setEnabled(False)
        self.chk_data.toggled.connect(self.campo_data.setEnabled)
        detalhes.addWidget(self.chk_data)
        detalhes.addWidget(self.campo_data, 1)
        self.campo_prioridade = QComboBox()
        self.campo_prioridade.addItems(["Normal", "Alta", "Baixa"])
        self.campo_prioridade.setToolTip("Prioridade")
        detalhes.addWidget(self.campo_prioridade)
        self.campo_categoria = QLineEdit()
        self.campo_categoria.setPlaceholderText("Categoria")
        self.campo_categoria.setFixedWidth(120)
        detalhes.addWidget(self.campo_categoria)
        self.campo_repetir = QComboBox()
        self.campo_repetir.addItems(["Não repete", "Todo dia", "Toda semana", "Todo mês"])
        self.campo_repetir.setToolTip("Repetição")
        detalhes.addWidget(self.campo_repetir)
        layout.addLayout(detalhes)

        rapidos = QHBoxLayout()
        rapidos.setSpacing(6)
        for rotulo, dias, hora in [("Hoje 18h", 0, 18), ("Amanhã 9h", 1, 9),
                                   ("Amanhã 18h", 1, 18), ("Próx. semana", 7, 9)]:
            chip = QPushButton(rotulo)
            chip.setObjectName("chip")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _c=False, d=dias, h=hora: self._data_rapida(d, h))
            rapidos.addWidget(chip)
        rapidos.addStretch(1)
        self.campo_busca = QLineEdit()
        self.campo_busca.setPlaceholderText("Buscar tarefa…")
        self.campo_busca.setFixedWidth(190)
        self.campo_busca.textChanged.connect(lambda _t: self._atualizar_lista())
        rapidos.addWidget(self.campo_busca)
        layout.addLayout(rapidos)

        chips = QHBoxLayout()
        chips.setSpacing(6)
        self.chips = {}
        for chave, rotulo, nome_icone in [("hoje", "Hoje", "calendar"),
                                          ("proximas", "Próximas", "clock"),
                                          ("todas", "Todas", "list"),
                                          ("feitas", "Feitas", "trophy")]:
            chip = QPushButton(rotulo)
            chip.setIcon(icone(nome_icone))
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _c=False, k=chave: self._filtrar(k))
            self.chips[chave] = chip
            chips.addWidget(chip)
        chips.addStretch(1)
        layout.addLayout(chips)

        self.area_lista = QScrollArea()
        self.area_lista.setWidgetResizable(True)
        self.lista = QWidget()
        self.lista_layout = QVBoxLayout(self.lista)
        self.lista_layout.setContentsMargins(2, 2, 6, 2)
        self.lista_layout.setSpacing(8)
        self.lista_layout.addStretch(1)
        self.area_lista.setWidget(self.lista)
        layout.addWidget(self.area_lista, 1)

        rodape = QHBoxLayout()
        self.btn_atualizar = QPushButton("Buscar atualização")
        self.btn_atualizar.setIcon(icone("refresh"))
        self.btn_atualizar.setCursor(Qt.PointingHandCursor)
        self.btn_atualizar.clicked.connect(self.buscar_atualizacao)
        rodape.addWidget(self.btn_atualizar)
        rodape.addStretch(1)
        versao = QLabel(f"v{VERSAO}")
        versao.setObjectName("meta")
        rodape.addWidget(versao)
        layout.addLayout(rodape)
        self.barra_atualizacao = QProgressBar()
        self.barra_atualizacao.setRange(0, 100)
        self.barra_atualizacao.setTextVisible(False)
        self.barra_atualizacao.hide()
        layout.addWidget(self.barra_atualizacao)

    def _posicionar(self):
        area = QGuiApplication.primaryScreen().availableGeometry()
        largura, altura = 620, min(820, area.height() - 32)
        self.resize(largura, altura)
        self.move(area.right() - largura - 18, area.bottom() - altura - 18)

    def mousePressEvent(self, evento):
        if evento.button() == Qt.LeftButton and evento.position().y() < 90:
            self._arrasto = evento.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, evento):
        if self._arrasto is not None:
            self.move(evento.globalPosition().toPoint() - self._arrasto)

    def mouseReleaseEvent(self, _evento):
        self._arrasto = None

    # ---------- tarefas ----------
    def _filtrar(self, chave):
        self.filtro = chave
        self._atualizar_lista()

    def adicionar(self):
        texto = self.campo.text().strip()
        if not texto:
            return
        self.campo.clear()
        self._adicionar_tarefa(core.interpretar(texto))

    def adicionar_com_ia(self):
        texto = self.campo.text().strip()
        if not texto:
            return
        if not (self.config.get("openai_api_key") or "").strip():
            self.status.setText("Configure a chave da OpenAI no botão de engrenagem.")
            self.abrir_configuracoes()
            return
        self.campo.clear()
        self.status.setText("A IA está organizando isso para você…")
        self.btn_ia.setEnabled(False)

        def trabalho():
            try:
                self.ponte.tarefa_ia.emit(core.interpretar_ia(texto, self.config))
            except Exception:
                self.ponte.erro_ia.emit("A IA não respondeu. Adicionei do jeito simples.")
                self.ponte.tarefa_ia.emit(core.interpretar(texto))
        threading.Thread(target=trabalho, daemon=True).start()

    def _data_rapida(self, dias, hora):
        alvo = datetime.now() + timedelta(days=dias)
        alvo = alvo.replace(hour=hora, minute=0, second=0, microsecond=0)
        self.chk_data.setChecked(True)
        self.campo_data.setDateTime(QDateTime(alvo))

    def _aplicar_detalhes(self, tarefa):
        if self.chk_data.isChecked():
            tarefa["vencimento"] = self.campo_data.dateTime().toPython() \
                .isoformat(timespec="minutes")
            tarefa["lembrete_enviado"] = ""
        prioridade = self.campo_prioridade.currentText().lower()
        if prioridade != "normal":
            tarefa["prioridade"] = prioridade
        if self.campo_categoria.text().strip():
            tarefa["categoria"] = self.campo_categoria.text().strip().title()
        repetir = {"Todo dia": "diaria", "Toda semana": "semanal",
                   "Todo mês": "mensal"}.get(self.campo_repetir.currentText(), "")
        if repetir:
            tarefa["repeticao"] = repetir
        return tarefa

    def _adicionar_tarefa(self, tarefa):
        tarefa = self._aplicar_detalhes(tarefa)
        self.btn_ia.setEnabled(True)
        self.dados["tarefas"].append(tarefa)
        core.salvar_dados(self.dados)
        quando = core.quando_texto(tarefa.get("vencimento", ""))
        self.status.setText(f"Anotado: {tarefa['titulo']} · {quando}")
        self._atualizar_lista()

    def _concluir(self, tarefa):
        tarefa["feita"] = True
        if tarefa.get("repeticao") and tarefa.get("vencimento"):
            base = datetime.fromisoformat(tarefa["vencimento"])
            if tarefa["repeticao"] == "diaria":
                proxima = base + timedelta(days=1)
            elif tarefa["repeticao"] == "semanal":
                proxima = base + timedelta(days=7)
            else:
                mes = base.month % 12 + 1
                ano = base.year + (base.month // 12)
                proxima = base.replace(year=ano, month=mes)
            nova = dict(tarefa)
            nova.update({"id": core.uuid.uuid4().hex[:12], "feita": False,
                         "vencimento": proxima.isoformat(timespec="minutes"),
                         "lembrete_enviado": ""})
            self.dados["tarefas"].append(nova)
        hoje = datetime.now().date().isoformat()
        if self.dados.get("ultimo_dia") != hoje:
            ontem = (datetime.now().date() - timedelta(days=1)).isoformat()
            self.dados["streak"] = self.dados.get("streak", 0) + 1 \
                if self.dados.get("ultimo_dia") == ontem else 1
            self.dados["ultimo_dia"] = hoje
        ganho = 20 if tarefa.get("prioridade") == "alta" else 10
        self.dados["xp"] = self.dados.get("xp", 0) + ganho
        core.salvar_dados(self.dados)
        self.status.setText(f"Boa! +{ganho} XP. Continue assim.")
        self._atualizar_lista()

    def _excluir(self, tarefa):
        self.dados["tarefas"] = [t for t in self.dados["tarefas"] if t["id"] != tarefa["id"]]
        core.salvar_dados(self.dados)
        self._atualizar_lista()

    def _adiar(self, tarefa, minutos=10):
        tarefa["vencimento"] = (datetime.now() + timedelta(minutes=minutos)) \
            .isoformat(timespec="minutes")
        tarefa["lembrete_enviado"] = ""
        core.salvar_dados(self.dados)
        self.status.setText(f"Adiado: {tarefa['titulo']} para daqui a {minutos} min.")
        self._atualizar_lista()

    def _visiveis(self):
        hoje = datetime.now().date()
        tarefas = list(self.dados["tarefas"])
        if self.filtro == "feitas":
            tarefas = [t for t in tarefas if t.get("feita")]
        elif self.filtro == "hoje":
            tarefas = [t for t in tarefas if not t.get("feita") and (
                not t.get("vencimento") or
                datetime.fromisoformat(t["vencimento"]).date() <= hoje)]
        elif self.filtro == "proximas":
            tarefas = [t for t in tarefas if not t.get("feita") and t.get("vencimento") and
                       datetime.fromisoformat(t["vencimento"]).date() > hoje]
        else:
            tarefas = [t for t in tarefas if not t.get("feita")]
        busca = self.campo_busca.text().strip().lower() if hasattr(self, "campo_busca") else ""
        if busca:
            tarefas = [t for t in tarefas if busca in t["titulo"].lower()
                       or busca in (t.get("categoria") or "").lower()]
        return sorted(tarefas, key=lambda t: (t.get("vencimento") or "9999",
                                              t.get("criada_em", "")))

    def _atualizar_lista(self):
        for chave, chip in self.chips.items():
            chip.setObjectName("chipAtivo" if chave == self.filtro else "chip")
            chip.setStyleSheet(ESTILO)
        self.lbl_streak.setText(f"{self.dados.get('streak', 0)} dias")
        self.lbl_xp.setText(f"{self.dados.get('xp', 0)} XP")
        hoje = datetime.now().date()
        do_dia = [t for t in self.dados["tarefas"] if t.get("vencimento") and
                  datetime.fromisoformat(t["vencimento"]).date() <= hoje]
        feitas = [t for t in do_dia if t.get("feita")]
        pct = int(100 * len(feitas) / len(do_dia)) if do_dia else 0
        self.progresso_dia.setValue(pct)
        self.lbl_progresso.setText(
            f"{len(feitas)} de {len(do_dia)} tarefas de hoje concluídas" if do_dia
            else "Nenhuma tarefa para hoje. Aproveite ou adicione uma.")

        while self.lista_layout.count() > 1:
            item = self.lista_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        visiveis = self._visiveis()
        if not visiveis:
            vazio = QLabel("Nada por aqui. Escreva acima o que você precisa lembrar.")
            vazio.setObjectName("status")
            vazio.setWordWrap(True)
            self.lista_layout.insertWidget(0, vazio)
            return
        for indice, tarefa in enumerate(visiveis):
            self.lista_layout.insertWidget(indice, self._cartao(tarefa))

    def _cartao(self, tarefa):
        atrasada = bool(tarefa.get("vencimento")) and not tarefa.get("feita") and \
            datetime.fromisoformat(tarefa["vencimento"]) < datetime.now()
        cartao = QFrame()
        cartao.setObjectName("cartaoAtrasado" if atrasada else "cartao")
        cartao.setStyleSheet(ESTILO)
        layout = QHBoxLayout(cartao)
        layout.setContentsMargins(14, 10, 10, 10)
        layout.setSpacing(10)
        btn_check = QPushButton()
        btn_check.setFixedSize(34, 34)
        btn_check.setCursor(Qt.PointingHandCursor)
        if tarefa.get("feita"):
            btn_check.setIcon(icone("check", "#58cc02", 20))
            btn_check.setEnabled(False)
        else:
            btn_check.setIcon(icone("check", "#bae6fd", 20))
            btn_check.clicked.connect(lambda _c=False, t=tarefa: self._concluir(t))
        layout.addWidget(btn_check)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        titulo = QLabel(tarefa["titulo"])
        titulo.setObjectName("tarefa")
        titulo.setWordWrap(True)
        if tarefa.get("feita"):
            titulo.setStyleSheet("color:#a8b8c6; text-decoration: line-through;")
        textos.addWidget(titulo)
        meta_partes = [core.quando_texto(tarefa.get("vencimento", ""))]
        if tarefa.get("categoria"):
            meta_partes.append(tarefa["categoria"])
        if tarefa.get("prioridade") == "alta":
            meta_partes.append("Prioridade alta")
        if tarefa.get("repeticao"):
            meta_partes.append({"diaria": "Todo dia", "semanal": "Toda semana",
                                "mensal": "Todo mês"}[tarefa["repeticao"]])
        meta = QLabel(" · ".join(meta_partes))
        meta.setObjectName("meta")
        meta.setStyleSheet("color:#ff4b4b;" if atrasada else "")
        textos.addWidget(meta)
        for indice_passo, passo in enumerate(tarefa.get("subtarefas", [])):
            feito = passo.startswith("[x] ")
            sub = QPushButton(("✓ " if feito else "○ ") + passo.replace("[x] ", ""))
            sub.setObjectName("icone")
            sub.setCursor(Qt.PointingHandCursor)
            sub.setStyleSheet("text-align:left; color:#64748b; font-size:12px;")
            sub.clicked.connect(
                lambda _c=False, t=tarefa, i=indice_passo: self._alternar_passo(t, i))
            textos.addWidget(sub)
        layout.addLayout(textos, 1)
        if not tarefa.get("feita"):
            btn_editar = QPushButton()
            btn_editar.setObjectName("icone")
            btn_editar.setIcon(icone("settings", "#94a3b8"))
            btn_editar.setToolTip("Editar data, horário e detalhes")
            btn_editar.setCursor(Qt.PointingHandCursor)
            btn_editar.clicked.connect(lambda _c=False, t=tarefa: self.editar_tarefa(t))
            layout.addWidget(btn_editar)
            if atrasada:
                btn_remarcar = QPushButton("Amanhã")
                btn_remarcar.setObjectName("chip")
                btn_remarcar.setCursor(Qt.PointingHandCursor)
                btn_remarcar.clicked.connect(lambda _c=False, t=tarefa: self._remarcar_amanha(t))
                layout.addWidget(btn_remarcar)
            btn_adiar = QPushButton()
            btn_adiar.setObjectName("icone")
            btn_adiar.setIcon(icone("snooze", "#64748b"))
            btn_adiar.setToolTip("Adiar 10 minutos")
            btn_adiar.setCursor(Qt.PointingHandCursor)
            btn_adiar.clicked.connect(lambda _c=False, t=tarefa: self._adiar(t))
            layout.addWidget(btn_adiar)
        btn_excluir = QPushButton()
        btn_excluir.setObjectName("icone")
        btn_excluir.setIcon(icone("trash", "#94a3b8"))
        btn_excluir.setToolTip("Excluir")
        btn_excluir.setCursor(Qt.PointingHandCursor)
        btn_excluir.clicked.connect(lambda _c=False, t=tarefa: self._excluir(t))
        layout.addWidget(btn_excluir)
        return cartao

    def _alternar_passo(self, tarefa, indice):
        passo = tarefa["subtarefas"][indice]
        tarefa["subtarefas"][indice] = passo[4:] if passo.startswith("[x] ") else "[x] " + passo
        core.salvar_dados(self.dados)
        self._atualizar_lista()

    def _remarcar_amanha(self, tarefa):
        alvo = datetime.now() + timedelta(days=1)
        tarefa["vencimento"] = alvo.replace(hour=9, minute=0).isoformat(timespec="minutes")
        tarefa["lembrete_enviado"] = ""
        core.salvar_dados(self.dados)
        self.status.setText(f"Remarcada para amanhã 9h: {tarefa['titulo']}")
        self._atualizar_lista()

    def editar_tarefa(self, tarefa):
        dlg = QDialog(self, Qt.Dialog | Qt.WindowStaysOnTopHint)
        dlg.setWindowTitle("Editar tarefa — LembraAí")
        dlg.resize(520, 460)
        dlg.setStyleSheet(ESTILO + "QDialog{background:#f8fafc;}")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(10)
        titulo = QLabel("Editar tarefa")
        titulo.setObjectName("titulo")
        lay.addWidget(titulo)
        campo_titulo = QLineEdit(tarefa["titulo"])
        lay.addWidget(campo_titulo)
        chk = QCheckBox("Data e horário")
        chk.setChecked(bool(tarefa.get("vencimento")))
        lay.addWidget(chk)
        campo_data = QDateTimeEdit()
        campo_data.setCalendarPopup(True)
        campo_data.setDisplayFormat("dd/MM/yyyy HH:mm")
        if tarefa.get("vencimento"):
            campo_data.setDateTime(QDateTime(datetime.fromisoformat(tarefa["vencimento"])))
        else:
            campo_data.setDateTime(QDateTime.currentDateTime().addSecs(3600))
        campo_data.setEnabled(chk.isChecked())
        chk.toggled.connect(campo_data.setEnabled)
        lay.addWidget(campo_data)
        campo_prioridade = QComboBox()
        campo_prioridade.addItems(["Normal", "Alta", "Baixa"])
        campo_prioridade.setCurrentText(tarefa.get("prioridade", "normal").title())
        lay.addWidget(campo_prioridade)
        campo_categoria = QLineEdit(tarefa.get("categoria", ""))
        campo_categoria.setPlaceholderText("Categoria")
        lay.addWidget(campo_categoria)
        campo_repetir = QComboBox()
        campo_repetir.addItems(["Não repete", "Todo dia", "Toda semana", "Todo mês"])
        campo_repetir.setCurrentText({"diaria": "Todo dia", "semanal": "Toda semana",
                                      "mensal": "Todo mês"}.get(tarefa.get("repeticao", ""),
                                                                "Não repete"))
        lay.addWidget(campo_repetir)
        botoes = QHBoxLayout()
        btn_salvar = QPushButton("Salvar")
        btn_salvar.setObjectName("primario")
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(dlg.close)

        def salvar():
            tarefa["titulo"] = campo_titulo.text().strip() or tarefa["titulo"]
            tarefa["vencimento"] = campo_data.dateTime().toPython() \
                .isoformat(timespec="minutes") if chk.isChecked() else ""
            tarefa["lembrete_enviado"] = ""
            tarefa["prioridade"] = campo_prioridade.currentText().lower()
            tarefa["categoria"] = campo_categoria.text().strip().title()
            tarefa["repeticao"] = {"Todo dia": "diaria", "Toda semana": "semanal",
                                   "Todo mês": "mensal"}.get(campo_repetir.currentText(), "")
            core.salvar_dados(self.dados)
            self.status.setText(f"Atualizada: {tarefa['titulo']} · "
                                f"{core.quando_texto(tarefa['vencimento'])}")
            self._atualizar_lista()
            dlg.close()
        btn_salvar.clicked.connect(salvar)
        botoes.addWidget(btn_salvar)
        botoes.addWidget(btn_cancelar)
        botoes.addStretch(1)
        lay.addLayout(botoes)
        self.dialogo_editar = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    # ---------- lembretes ----------
    def _tocar_som(self):
        if not self.config.get("lembrete_som", True):
            return
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            QApplication.beep()

    def _disparar_lembrete(self, tarefa, detalhe="Chegou a hora. Toque para abrir o LembraAí."):
        tarefa["lembrete_enviado"] = datetime.now().isoformat(timespec="seconds")
        core.salvar_dados(self.dados)
        self._tocar_som()
        QApplication.alert(self, 0)
        self.toast = Toast(
            tarefa["titulo"], detalhe, self.mostrar_da_bandeja,
            ao_adiar=lambda t=tarefa: self._adiar(t),
            ao_concluir=lambda t=tarefa: self._concluir(t))
        self.toast.show()
        self.toast.raise_()
        self.toast.activateWindow()
        if getattr(self, "bandeja", None) is not None:
            self.bandeja.showMessage("LembraAí", tarefa["titulo"],
                                     QSystemTrayIcon.Information, 10000)

    def _verificar_lembretes(self):
        agora = datetime.now()
        antes = int(self.config.get("lembrete_antes_min", 0) or 0)
        repetir = int(self.config.get("lembrete_repetir_min", 5) or 0)
        for tarefa in self.dados["tarefas"]:
            if tarefa.get("feita") or not tarefa.get("vencimento"):
                continue
            vencimento = datetime.fromisoformat(tarefa["vencimento"])
            disparo = vencimento - timedelta(minutes=antes)
            if agora < disparo:
                continue
            ultimo = tarefa.get("lembrete_enviado", "")
            if ultimo:
                try:
                    if repetir <= 0 or datetime.fromisoformat(ultimo) + timedelta(minutes=repetir) > agora:
                        continue
                except ValueError:
                    pass
            detalhe = (f"Faltam {antes} min. Toque para abrir o LembraAí."
                       if antes and agora < vencimento
                       else "Chegou a hora. Toque para abrir o LembraAí.")
            self._disparar_lembrete(tarefa, detalhe)
            break

    # ---------- bandeja ----------
    def _iniciar_bandeja(self):
        self.bandeja = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.bandeja = QSystemTrayIcon(QIcon(mascote(32)), self)
        self.bandeja.setToolTip("LembraAí")
        menu = QMenu()
        for rotulo, acao in [("Abrir", self.mostrar_da_bandeja),
                             ("Configurações", self.abrir_configuracoes),
                             ("Buscar atualização", self.buscar_atualizacao),
                             ("Sair", QApplication.quit)]:
            item = QAction(rotulo, self)
            item.triggered.connect(acao)
            menu.addAction(item)
        self.bandeja.setContextMenu(menu)
        self.bandeja.activated.connect(
            lambda motivo: self.mostrar_da_bandeja()
            if motivo in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        self.bandeja.show()

    def minimizar_bandeja(self):
        self.hide()
        if getattr(self, "bandeja", None) is not None:
            self.bandeja.showMessage(
                "LembraAí", "Estou na bandeja e te lembro na hora certa.",
                QSystemTrayIcon.Information, 3000)

    def mostrar_da_bandeja(self):
        self.show()
        self.raise_()
        self.activateWindow()
        self.campo.setFocus()

    def closeEvent(self, evento):
        evento.ignore()
        self.minimizar_bandeja()

    # ---------- configuracoes ----------
    def abrir_configuracoes(self):
        dlg = QDialog(self, Qt.Dialog | Qt.WindowStaysOnTopHint)
        dlg.setWindowTitle("Configurações — LembraAí")
        dlg.resize(540, 620)
        dlg.setStyleSheet(ESTILO + "QDialog{background:#f8fafc;}")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(10)
        titulo = QLabel("Inteligência artificial (OpenAI)")
        titulo.setObjectName("titulo")
        lay.addWidget(titulo)
        ajuda = QLabel("Com a chave, o botão IA entende pedidos em linguagem natural, "
                       "sugere data, prioridade, categoria e quebra a tarefa em passos. "
                       "A chave fica salva só neste computador.")
        ajuda.setObjectName("status")
        ajuda.setWordWrap(True)
        lay.addWidget(ajuda)
        lay.addWidget(QLabel("Chave da OpenAI"))
        campo_chave = QLineEdit(self.config.get("openai_api_key", ""))
        campo_chave.setEchoMode(QLineEdit.Password)
        campo_chave.setPlaceholderText("sk-...")
        lay.addWidget(campo_chave)
        lay.addWidget(QLabel("Modelo"))
        campo_modelo = QComboBox()
        campo_modelo.setEditable(True)
        campo_modelo.addItems(["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"])
        campo_modelo.setCurrentText(self.config.get("openai_model", "gpt-4o-mini"))
        lay.addWidget(campo_modelo)
        lay.addWidget(QLabel("Lembrete no dispositivo"))
        linha_antes = QHBoxLayout()
        linha_antes.addWidget(QLabel("Avisar antes (min)"))
        campo_antes = QComboBox()
        campo_antes.addItems(["0", "5", "10", "15", "30", "60"])
        campo_antes.setCurrentText(str(self.config.get("lembrete_antes_min", 0)))
        linha_antes.addWidget(campo_antes, 1)
        lay.addLayout(linha_antes)
        linha_repetir = QHBoxLayout()
        linha_repetir.addWidget(QLabel("Repetir a cada (min, 0 = não repetir)"))
        campo_repetir = QComboBox()
        campo_repetir.addItems(["0", "5", "10", "15", "30"])
        campo_repetir.setCurrentText(str(self.config.get("lembrete_repetir_min", 5)))
        linha_repetir.addWidget(campo_repetir, 1)
        lay.addLayout(linha_repetir)
        chk_som = QCheckBox("Tocar som ao lembrar")
        chk_som.setChecked(bool(self.config.get("lembrete_som", True)))
        lay.addWidget(chk_som)
        btn_teste = QPushButton("Testar lembrete agora")
        btn_teste.setIcon(icone("bell"))
        btn_teste.clicked.connect(lambda: self._disparar_lembrete(
            {"titulo": "Teste de lembrete", "lembrete_enviado": ""},
            "Se você viu e ouviu isto, o lembrete está ativo neste dispositivo."))
        lay.addWidget(btn_teste)
        chk = QCheckBox("Usar IA ao adicionar com o botão IA")
        chk.setChecked(bool(self.config.get("usar_ia", True)))
        lay.addWidget(chk)
        botoes = QHBoxLayout()
        btn_salvar = QPushButton("Salvar")
        btn_salvar.setObjectName("primario")
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(dlg.close)

        def salvar():
            self.config["openai_api_key"] = campo_chave.text().strip()
            self.config["openai_model"] = campo_modelo.currentText().strip() or "gpt-4o-mini"
            self.config["usar_ia"] = chk.isChecked()
            self.config["lembrete_antes_min"] = int(campo_antes.currentText())
            self.config["lembrete_repetir_min"] = int(campo_repetir.currentText())
            self.config["lembrete_som"] = chk_som.isChecked()
            try:
                core.salvar_config(self.config)
                self.status.setText("Configurações salvas.")
            except Exception:
                self.status.setText("Não consegui salvar as configurações.")
            dlg.close()
        btn_salvar.clicked.connect(salvar)
        botoes.addWidget(btn_salvar)
        botoes.addWidget(btn_cancelar)
        botoes.addStretch(1)
        lay.addLayout(botoes)
        self.dialogo_config = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()
        campo_chave.setFocus()

    # ---------- atualizacao ----------
    def buscar_atualizacao(self):
        self.mostrar_da_bandeja()
        self.btn_atualizar.setEnabled(False)
        self.barra_atualizacao.setRange(0, 0)
        self.barra_atualizacao.show()
        self.status.setText("Buscando atualização…")

        def trabalho():
            resultado = self.verificar_atualizacao(
                progresso=lambda texto, pct: self.ponte.atualizacao.emit(texto, pct))
            if resultado.get("atualizado"):
                self.ponte.atualizacao.emit(
                    f"Você já está na versão mais recente (v{VERSAO}).", 100)
            elif resultado.get("ok"):
                self.ponte.atualizacao.emit(
                    f"Atualização v{resultado.get('nova_versao')} baixada. "
                    "O app vai fechar, aplicar e reabrir sozinho.", 100)
            else:
                self.ponte.atualizacao.emit(
                    "Não consegui atualizar: " + str(resultado.get("motivo", "erro")), 100)
        threading.Thread(target=trabalho, daemon=True).start()

    def _progresso_atualizacao(self, texto, pct):
        self.status.setText(texto)
        if pct >= 100:
            self.barra_atualizacao.setRange(0, 100)
            self.barra_atualizacao.setValue(100)
            self.btn_atualizar.setEnabled(True)
            QTimer.singleShot(2500, self.barra_atualizacao.hide)
        elif pct > 0:
            self.barra_atualizacao.setRange(0, 100)
            self.barra_atualizacao.setValue(pct)

    def verificar_atualizacao(self, progresso=None):
        url = (self.config.get("update_url") or "").strip()
        if not url:
            return {"ok": False, "motivo": "update_url nao configurada"}
        if progresso:
            progresso("Consultando a versão mais recente…", 25)
        try:
            with urllib.request.urlopen(url, timeout=15) as resp:
                manifesto = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            return {"ok": False, "motivo": f"falha ao consultar manifesto: {exc}"}
        nova = str(manifesto.get("versao", ""))

        def chave(v):
            return tuple(int(x) if x.isdigit() else 0 for x in v.replace("-", ".").split("."))
        if not nova or chave(nova) <= chave(VERSAO):
            return {"ok": True, "atualizado": True, "versao": VERSAO}
        destino = RAIZ / "atualizacoes"
        destino.mkdir(exist_ok=True)
        arquivo = destino / f"lembra-ai-{nova}.zip"
        if progresso:
            progresso(f"Baixando a v{nova}…", 55)
        try:
            urllib.request.urlretrieve(manifesto["zip_url"], arquivo)
            esperado = str(manifesto.get("sha256", "")).lower()
            if esperado and hashlib.sha256(arquivo.read_bytes()).hexdigest() != esperado:
                return {"ok": False, "motivo": "sha256 do pacote nao confere"}
            staging = destino / f"staging-{nova}"
            if staging.exists():
                import shutil
                shutil.rmtree(staging)
            staging.mkdir(parents=True)
            with zipfile.ZipFile(arquivo) as zf:
                for nome in zf.namelist():
                    alvo = (staging / nome).resolve()
                    if not str(alvo).startswith(str(staging.resolve())):
                        return {"ok": False, "motivo": "pacote com caminho invalido"}
                zf.extractall(staging)
            filhos = list(staging.iterdir())
            origem = filhos[0] if len(filhos) == 1 and filhos[0].is_dir() else staging
        except Exception as exc:
            return {"ok": False, "motivo": f"falha ao baixar pacote: {exc}"}
        if progresso:
            progresso("Aplicando a atualização…", 90)
        atualizador = destino / "atualizar.ps1"
        atualizador.write_text(
            "param([int]$PidAntigo,[string]$Origem,[string]$Destino)\n"
            "try { Wait-Process -Id $PidAntigo -Timeout 30 -ErrorAction SilentlyContinue } catch {}\n"
            "Start-Sleep -Milliseconds 800\n"
            "$preservar = @('config.json','dados.json','atualizacoes')\n"
            "Get-ChildItem -LiteralPath $Origem -Force | ForEach-Object {\n"
            "  if ($preservar -notcontains $_.Name) {\n"
            "    Copy-Item -LiteralPath $_.FullName -Destination $Destino -Recurse -Force\n"
            "  }\n"
            "}\n"
            "$exe = Join-Path $Destino 'LembraAi.exe'\n"
            "if (Test-Path $exe) { Start-Process $exe }\n",
            encoding="utf-8")
        subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-WindowStyle", "Hidden", "-File", str(atualizador),
             "-PidAntigo", str(os.getpid()), "-Origem", str(origem),
             "-Destino", str(RAIZ)],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        QTimer.singleShot(600, QApplication.quit)
        return {"ok": True, "atualizado": False, "nova_versao": nova}


if __name__ == "__main__":
    if "--teste-parser" in sys.argv:
        for exemplo in ("pagar boleto amanhã às 9h #financeiro",
                        "ligar para o cliente em 30 min urgente",
                        "revisar proposta sexta 14:30"):
            print(core.interpretar(exemplo))
        sys.exit(0)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    janela = App()
    janela.show()
    sys.exit(app.exec())
