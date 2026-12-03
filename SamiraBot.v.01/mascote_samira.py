import asyncio
from collections import deque
import ctypes
import json
import os
import re
import subprocess
import tempfile
import threading
import time
import tkinter as tk
from tkinter import filedialog, ttk
import uuid
import requests

try:
    from PIL import Image, ImageTk
    TEM_PIL = True
    FILTRO_LANCZOS = getattr(Image, "Resampling", Image).LANCZOS
except ImportError:
    TEM_PIL = False
    FILTRO_LANCZOS = None

try:
    import edge_tts
    TEM_EDGE_TTS = True
except ImportError:
    TEM_EDGE_TTS = False

# ============================================================
# CONFIGURAÇÕES (100% CONECTADO AO SEU ANYTHINGLLM)
# ============================================================
API_KEY = "COLOQUE_SUA_CHAVE_AQUI"
URL_BASE = "http://localhost:3001/api/v1"
WORKSPACE_SLUG_PADRAO = "meu-workspace"

# Voz neural feminina natural (requer: py -m pip install edge-tts)
# Outras opções: "pt-BR-ThalitaNeural" ou "pt-BR-GiovannaNeural"
VOZ_NEURAL = "pt-BR-FranciscaNeural"

TAMANHO_MASCOTE = 155
TAMANHO_AVATAR = 40
TAMANHO_AVATAR_HOME = 90
PASTA_BASE = os.path.dirname(os.path.abspath(__file__))
PASTA_SPRITES = os.path.join(PASTA_BASE, "sprites")
COR_TRANSPARENTE = "#010203"
EXTENSOES_IMAGEM = (".png", ".webp", ".jpg", ".jpeg", ".gif", ".bmp")

REGRAS_EXPRESSOES = {
    "parada": ("piscando", "02_", "normal", "01_", "parada"),
    "pensando": ("pensativa", "03_", "pensando"),
    "animada": ("animada", "04_"),
    "irritada": ("irritada", "06_"),
    "triste": ("triste", "07_"),
    "assustada": ("assustada", "08_"),
    "abraco_coracao": ("abraco", "abraço", "09_"),
    "oferecendo_coracao": ("oferecendo", "10_"),
    "joinha": ("joinha", "11_", "falando"),
}

# Paleta Dark Índigo / Neon (combinando com as sprites da SamiraBot)
COR_BG = "#0c0e18"
COR_SIDEBAR = "#111424"
COR_SUPERFICIE = "#161a2e"
COR_ELEVADO = "#1f2542"
COR_HOVER = "#283054"
COR_BORDA = "#2c3457"
COR_CODIGO_BG = "#080a12"
COR_CODIGO_TOPO = "#181d33"
COR_AZUL = "#7dd3fc"
COR_ROXO = "#8b5cf6"
COR_ROXO_HOVER = "#7c3aed"
COR_PERIGO = "#dc2626"
COR_PERIGO_HOVER = "#b91c1c"
COR_TEXTO = "#e6e9f4"
COR_TEXTO_SUAVE = "#8e98b8"

ATALHOS_INICIO = [
    ("📚 Consultar meus sistemas", "Quais sistemas e padrões principais da minha biblioteca você tem disponíveis para usar hoje?"),
    ("🐛 Revisar script do meu jogo", "Analise o código anexado. Resuma o que ele faz e aponte possíveis bugs ou melhorias simples em GML moderno, sem remover variáveis usadas em outros scripts."),
    ("🎮 Criar mecânica no meu padrão", "Usando os sistemas e regras da minha biblioteca, me ajude a planejar uma mecânica nova em 1 objeto por vez, sem eventos vazios."),
]


def aplicar_barra_escura_windows(janela):
    """Pinta a barra de título nativa do Windows 10/11 de escuro mantendo Tela Cheia/Minimizar."""
    try:
        janela.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(janela.winfo_id())
        valor = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(valor), ctypes.sizeof(valor))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(valor), ctypes.sizeof(valor))
    except Exception:
        pass


def remover_fundo_branco_externo(img):
    """Remove fundo branco externo caso algum PNG não esteja transparente."""
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()

    cantos = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    tem_borda_branca = any(r > 235 and g > 235 and b > 235 and a > 200 for r, g, b, a in cantos)
    if not tem_borda_branca:
        return img

    visitado = set()
    fila = deque()
    for x in range(w):
        fila.append((x, 0))
        fila.append((x, h - 1))
    for y in range(h):
        fila.append((0, y))
        fila.append((w - 1, y))

    while fila:
        x, y = fila.popleft()
        if (x, y) in visitado:
            continue
        visitado.add((x, y))
        r, g, b, a = px[x, y]
        if a < 40 or (r > 235 and g > 235 and b > 235):
            px[x, y] = (0, 0, 0, 0)
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in visitado:
                    fila.append((nx, ny))

    return img


def preparar_sprite_flutuante(caminho, tamanho):
    img = Image.open(caminho).convert("RGBA")
    img.thumbnail((tamanho, tamanho), FILTRO_LANCZOS)
    img = remover_fundo_branco_externo(img)

    fundo = Image.new("RGBA", (tamanho, tamanho), (1, 2, 3, 255))
    pos_x = (tamanho - img.width) // 2
    pos_y = (tamanho - img.height) // 2

    pixels = list(img.getdata())
    limpa = [(1, 2, 3, 255) if a < 128 else (r, g, b, 255) for r, g, b, a in pixels]
    img_limpa = Image.new("RGBA", img.size)
    img_limpa.putdata(limpa)

    fundo.paste(img_limpa, (pos_x, pos_y))
    return ImageTk.PhotoImage(fundo)


def preparar_avatar_chat(caminho, tamanho, cor_fundo_hex):
    img = Image.open(caminho).convert("RGBA")
    img.thumbnail((tamanho, tamanho), FILTRO_LANCZOS)
    img = remover_fundo_branco_externo(img)

    cor_rgb = tuple(int(cor_fundo_hex[i:i + 2], 16) for i in (1, 3, 5))
    fundo = Image.new("RGBA", (tamanho, tamanho), cor_rgb + (255,))
    pos_x = (tamanho - img.width) // 2
    pos_y = (tamanho - img.height) // 2
    fundo.paste(img, (pos_x, pos_y), img)
    return ImageTk.PhotoImage(fundo)


def limpar_texto_para_voz(texto):
    texto = re.sub(r"```[\s\S]*?```", " Veja o código na tela. ", texto)
    texto = re.sub(r"`([^`]+)`", r"\1", texto)
    texto = re.sub(r"[#*_~>]", "", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto


def aplicar_cores_gml(widget_texto, codigo):
    """Destaque de sintaxe GML dentro do card de código."""
    widget_texto.tag_config("func", foreground="#7dd3fc")
    widget_texto.tag_config("kw", foreground="#c084fc", font=("Consolas", 10, "bold"))
    widget_texto.tag_config("num", foreground="#fb923c")
    widget_texto.tag_config("str", foreground="#86efac")
    widget_texto.tag_config("com", foreground="#6b7280", font=("Consolas", 10, "italic"))

    regras = [
        ("func", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        (
            "kw",
            r"\b(if|else|for|while|repeat|do|until|switch|case|default|break|continue|"
            r"return|var|globalvar|function|constructor|new|with|true|false|noone|"
            r"undefined|self|other|global|enum|exit|and|or|not|div|mod|delete)\b",
        ),
        ("num", r"\b\d+(?:\.\d+)?\b"),
        ("str", r'"[^"\\]*(?:\\.[^"\\]*)*"|\'[^\'\\]*(?:\\.[^\'\\]*)*\''),
        ("com", r"//[^\n]*|/\*[\s\S]*?\*/"),
    ]

    for tag, padrao in regras:
        for match in re.finditer(padrao, codigo):
            widget_texto.tag_add(tag, f"1.0+{match.start()}c", f"1.0+{match.end()}c")

    widget_texto.tag_raise("str")
    widget_texto.tag_raise("com")


class MascoteSamira:
    def __init__(self):
        os.makedirs(PASTA_SPRITES, exist_ok=True)

        self.expressao = "parada"
        self.workspace_slug = WORKSPACE_SLUG_PADRAO
        self.workspace_nome = "SamiraBot"

        # Controle de conversas (barra lateral estilo Gemini)
        self.conversas = {}
        self.ordem_conversas = []
        self.conversa_atual_id = None
        self.sidebar_visivel = True

        # Controle seguro de geração e cancelamento
        self.ocupada = False
        self.req_id = 0
        self.resp_ativa = None
        self.inicio_req = 0.0

        # Controle de voz (Edge TTS neural + fallback SAPI offline)
        self.voz_ativa = True
        self.evento_parar_voz = threading.Event()
        self.processo_voz = None

        self.arquivo_anexado = None
        self.blocos_codigo = []
        self.chat_vazio = True
        self.fixado_topo = False
        self.tick_anim = 0
        self.alternador_coracao = False
        self.sprites = {}
        self.avatares = {}
        self.avatares_grandes = {}
        self.diagnostico_sprites = ""

        # --- JANELA FLUTUANTE DO MASCOTE ---
        self.root = tk.Tk()
        self.root.title("SamiraBot")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", COR_TRANSPARENTE)
        self.root.configure(bg=COR_TRANSPARENTE)

        largura_tela = self.root.winfo_screenwidth()
        altura_tela = self.root.winfo_screenheight()
        pos_x = largura_tela - TAMANHO_MASCOTE - 35
        pos_y = altura_tela - TAMANHO_MASCOTE - 90
        self.root.geometry(f"{TAMANHO_MASCOTE}x{TAMANHO_MASCOTE + 10}+{pos_x}+{pos_y}")

        self.canvas = tk.Canvas(
            self.root,
            width=TAMANHO_MASCOTE,
            height=TAMANHO_MASCOTE + 10,
            bg=COR_TRANSPARENTE,
            highlightthickness=0,
            cursor="hand2",
        )
        self.canvas.pack()

        self._clique_x = 0
        self._clique_y = 0
        self._arrastou = False
        self.canvas.bind("<ButtonPress-1>", self._ao_pressionar)
        self.canvas.bind("<B1-Motion>", self._ao_arrastar)
        self.canvas.bind("<ButtonRelease-1>", self._ao_soltar)
        self.canvas.bind("<Button-3>", self._abrir_menu)

        self._montar_menu_mascote()

        # --- JANELA DE CHAT ESTILO GEMINI COM BARRA LATERAL ---
        self.chat_win = tk.Toplevel(self.root)
        self.chat_win.title("SamiraBot — Biblioteca GML")
        self.chat_win.configure(bg=COR_BG)
        self.chat_win.geometry("920x720")
        self.chat_win.minsize(620, 520)
        self.chat_win.protocol("WM_DELETE_WINDOW", self.esconder_chat)

        self._configurar_estilo_scrollbar()
        self._montar_interface_chat()
        self.carregar_sprites()
        self.nova_conversa(inicial=True)
        self.definir_expressao("parada", "Conectando ao AnythingLLM...", "#fbbf24")
        self.chat_win.withdraw()

        threading.Thread(target=self._verificar_workspace_anythingllm, daemon=True).start()
        self._loop_animacao()

    def _verificar_workspace_anythingllm(self):
        headers = {"Authorization": f"Bearer {API_KEY}", "accept": "application/json"}
        try:
            r = requests.get(f"{URL_BASE}/workspaces", headers=headers, timeout=5)
            if r.status_code == 200:
                lista = r.json().get("workspaces", [])
                escolhido = None
                for ws in lista:
                    nome = (ws.get("name") or "").lower()
                    slug = (ws.get("slug") or "").lower()
                    if "samira" in nome or "samira" in slug:
                        escolhido = ws
                        break
                if not escolhido and lista:
                    escolhido = lista[0]

                if escolhido:
                    self.workspace_slug = escolhido.get("slug", WORKSPACE_SLUG_PADRAO)
                    self.workspace_nome = escolhido.get("name", "SamiraBot")
                    voz_info = "Voz Neural" if TEM_EDGE_TTS else "Voz Windows"
                    self.root.after(
                        0,
                        lambda: self.definir_expressao(
                            "parada",
                            f"Conectada • {self.workspace_nome} • {voz_info}",
                            "#4ade80",
                        ),
                    )
                    return

            self.root.after(
                0,
                lambda: self.definir_expressao("parada", "AnythingLLM • verifique a API Key", "#fbbf24"),
            )
        except Exception:
            self.root.after(
                0,
                lambda: self.definir_expressao("assustada", "Abra o AnythingLLM para conectar", "#f87171"),
            )

    def _montar_menu_mascote(self):
        self.menu = tk.Menu(
            self.root,
            tearoff=0,
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            activebackground=COR_ROXO,
            activeforeground="#ffffff",
        )
        self.menu.add_command(label="Abrir / Esconder Chat", command=self.alternar_chat)

        sub_exp = tk.Menu(
            self.menu,
            tearoff=0,
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            activebackground=COR_ROXO,
            activeforeground="#ffffff",
        )
        nomes_bonitos = [
            ("Piscando (Parada)", "parada"),
            ("Pensativa", "pensando"),
            ("Animada", "animada"),
            ("Joinha", "joinha"),
            ("Irritada", "irritada"),
            ("Triste", "triste"),
            ("Assustada", "assustada"),
            ("Abraço Coração", "abraco_coracao"),
            ("Oferecendo Coração", "oferecendo_coracao"),
        ]
        for rotulo, chave in nomes_bonitos:
            sub_exp.add_command(label=rotulo, command=lambda c=chave: self.definir_expressao(c))
        self.menu.add_cascade(label="Testar Expressão", menu=sub_exp)
        self.menu.add_command(label="Recarregar Imagens", command=self.carregar_sprites)
        self.menu.add_separator()
        self.menu.add_command(label="Sair da SamiraBot", command=self.sair)

    def _configurar_estilo_scrollbar(self):
        estilo = ttk.Style(self.chat_win)
        try:
            estilo.theme_use("clam")
        except tk.TclError:
            pass
        estilo.configure(
            "Samira.Vertical.TScrollbar",
            gripcount=0,
            background="#313a5e",
            darkcolor="#313a5e",
            lightcolor="#313a5e",
            troughcolor=COR_BG,
            bordercolor=COR_BG,
            arrowcolor=COR_BG,
            arrowsize=0,
            width=8,
        )
        estilo.map(
            "Samira.Vertical.TScrollbar",
            background=[("active", "#4a568a"), ("pressed", COR_ROXO)],
        )
        estilo.configure(
            "Samira.Horizontal.TScrollbar",
            gripcount=0,
            background="#313a5e",
            darkcolor="#313a5e",
            lightcolor="#313a5e",
            troughcolor=COR_CODIGO_BG,
            bordercolor=COR_CODIGO_BG,
            arrowcolor=COR_CODIGO_BG,
            arrowsize=0,
            width=7,
        )

    def _montar_interface_chat(self):
        # Filete neon roxo no topo dando identidade à janela
        tk.Frame(self.chat_win, bg=COR_ROXO, height=2).pack(side="top", fill="x")

        corpo = tk.Frame(self.chat_win, bg=COR_BG)
        corpo.pack(side="top", fill="both", expand=True)

        # --- BARRA LATERAL ESQUERDA ESTILO GEMINI ---
        self.sidebar = tk.Frame(corpo, bg=COR_SIDEBAR, width=220)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        tk.Frame(corpo, bg=COR_BORDA, width=1).pack(side="left", fill="y")

        btn_nova_sidebar = tk.Button(
            self.sidebar,
            text="＋  Nova conversa",
            command=self.nova_conversa,
            bg=COR_ROXO,
            fg="#ffffff",
            activebackground=COR_ROXO_HOVER,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=12,
            pady=10,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        btn_nova_sidebar.pack(fill="x", padx=12, pady=(14, 12))

        tk.Label(
            self.sidebar,
            text="CONVERSAS RECENTES",
            fg=COR_TEXTO_SUAVE,
            bg=COR_SIDEBAR,
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill="x", padx=14, pady=(4, 6))

        self.lista_conversas_frame = tk.Frame(self.sidebar, bg=COR_SIDEBAR)
        self.lista_conversas_frame.pack(fill="both", expand=True, padx=8)

        # Rodapé da sidebar indicando status da voz
        rodape_side = tk.Frame(self.sidebar, bg="#0d101d", padx=12, pady=10)
        rodape_side.pack(side="bottom", fill="x")
        txt_voz = "🎙 Voz Neural (Francisca)" if TEM_EDGE_TTS else "🎙 Voz Windows (instale edge-tts)"
        tk.Label(
            rodape_side,
            text=txt_voz,
            fg=COR_AZUL if TEM_EDGE_TTS else COR_TEXTO_SUAVE,
            bg="#0d101d",
            font=("Segoe UI", 8),
            anchor="w",
        ).pack(fill="x")

        # --- ÁREA PRINCIPAL DIREITA ---
        painel_principal = tk.Frame(corpo, bg=COR_BG)
        painel_principal.pack(side="left", fill="both", expand=True)

        # 1) CABEÇALHO
        topo = tk.Frame(painel_principal, bg=COR_SUPERFICIE, padx=16, pady=10)
        topo.pack(side="top", fill="x")

        btn_menu_side = tk.Button(
            topo,
            text="☰",
            command=self.alternar_sidebar,
            bg=COR_ELEVADO,
            fg=COR_TEXTO,
            activebackground=COR_HOVER,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=8,
            pady=4,
            font=("Segoe UI", 10),
            cursor="hand2",
        )
        btn_menu_side.pack(side="left", padx=(0, 10))

        self.lbl_avatar = tk.Label(topo, bg=COR_SUPERFICIE)
        self.lbl_avatar.pack(side="left", padx=(0, 10))

        bloco_nome = tk.Frame(topo, bg=COR_SUPERFICIE)
        bloco_nome.pack(side="left")

        linha_titulo = tk.Frame(bloco_nome, bg=COR_SUPERFICIE)
        linha_titulo.pack(anchor="w")

        tk.Label(
            linha_titulo,
            text="SamiraBot",
            fg="#ffffff",
            bg=COR_SUPERFICIE,
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left")

        tk.Label(
            linha_titulo,
            text="  📚 Biblioteca GML",
            fg=COR_AZUL,
            bg=COR_SUPERFICIE,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        linha_status = tk.Frame(bloco_nome, bg=COR_SUPERFICIE)
        linha_status.pack(anchor="w")

        self.lbl_ponto = tk.Label(linha_status, text="●", fg="#4ade80", bg=COR_SUPERFICIE, font=("Segoe UI", 8))
        self.lbl_ponto.pack(side="left", padx=(0, 4))

        self.lbl_status = tk.Label(
            linha_status, text="Pronta", fg=COR_TEXTO_SUAVE, bg=COR_SUPERFICIE, font=("Segoe UI", 8)
        )
        self.lbl_status.pack(side="left")

        self.btn_fixar = tk.Button(
            topo,
            text="📌",
            command=self.alternar_fixar,
            bg=COR_ELEVADO,
            fg=COR_TEXTO_SUAVE,
            activebackground=COR_HOVER,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=8,
            pady=6,
            font=("Segoe UI", 8),
            cursor="hand2",
        )
        self.btn_fixar.pack(side="right", padx=(6, 0))

        self.btn_voz = tk.Button(
            topo,
            text="🔊 Voz",
            command=self.alternar_voz,
            bg="#2b214d",
            fg="#d8b4fe",
            activebackground="#3b2d69",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=10,
            pady=6,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )
        self.btn_voz.pack(side="right")

        tk.Frame(painel_principal, bg=COR_BORDA, height=1).pack(side="top", fill="x")

        # 2) RODAPÉ COM INPUT (EMPACOTADO ANTES DO CHAT PARA NUNCA SUMIR)
        rodape_outer = tk.Frame(painel_principal, bg=COR_BG, padx=18, pady=12)
        rodape_outer.pack(side="bottom", fill="x")

        self.bar_anexo = tk.Frame(rodape_outer, bg=COR_BG)
        self.lbl_anexo = tk.Label(
            self.bar_anexo,
            text="",
            bg="#1b2644",
            fg=COR_AZUL,
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=4,
        )
        self.lbl_anexo.pack(side="left")

        btn_rem_anexo = tk.Button(
            self.bar_anexo,
            text="✕",
            command=self.remover_anexo,
            bg="#1b2644",
            fg="#f87171",
            activebackground="#2c3a63",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=6,
            pady=4,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )
        btn_rem_anexo.pack(side="left", padx=(1, 0))

        self.borda_input = tk.Frame(rodape_outer, bg=COR_BORDA, padx=1, pady=1)
        self.borda_input.pack(side="top", fill="x")

        caixa_input = tk.Frame(self.borda_input, bg=COR_SUPERFICIE, padx=10, pady=8)
        caixa_input.pack(fill="x")

        self.btn_anexar = tk.Button(
            caixa_input,
            text="📎",
            command=self.anexar_arquivo,
            bg=COR_ELEVADO,
            fg=COR_TEXTO,
            activebackground=COR_HOVER,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=10,
            pady=8,
            font=("Segoe UI", 11),
            cursor="hand2",
        )
        self.btn_anexar.pack(side="left", padx=(0, 8))

        # Botão dinâmico: vira "■ Parar" em vermelho enquanto ela responde
        self.btn_acao = tk.Button(
            caixa_input,
            text="➤",
            command=self.enviar_mensagem,
            bg=COR_ROXO,
            fg="#ffffff",
            activebackground=COR_ROXO_HOVER,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=15,
            pady=8,
            font=("Segoe UI", 11, "bold"),
            cursor="hand2",
        )
        self.btn_acao.pack(side="right", padx=(8, 0))

        self.entrada = tk.Text(
            caixa_input,
            width=1,
            height=2,
            wrap="word",
            bg=COR_SUPERFICIE,
            fg="#ffffff",
            insertbackground="#ffffff",
            selectbackground=COR_ROXO,
            relief="flat",
            bd=0,
            padx=6,
            pady=6,
            font=("Segoe UI", 10),
        )
        self.entrada.pack(side="left", fill="both", expand=True)
        self.entrada.bind("<Return>", self._ao_pressionar_enter)
        self.entrada.bind("<FocusIn>", lambda e: self.borda_input.config(bg=COR_ROXO))
        self.entrada.bind("<FocusOut>", lambda e: self.borda_input.config(bg=COR_BORDA))

        tk.Label(
            rodape_outer,
            text="Enter envia • Shift+Enter pula linha • 📎 anexa scripts .gml/.txt • Role o mouse livremente enquanto ela escreve",
            fg="#677194",
            bg=COR_BG,
            font=("Segoe UI", 8),
            anchor="w",
        ).pack(side="top", fill="x", pady=(6, 0))

        # 3) ÁREA DE MENSAGENS
        area_msg = tk.Frame(painel_principal, bg=COR_BG)
        area_msg.pack(side="top", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(
            area_msg,
            orient="vertical",
            style="Samira.Vertical.TScrollbar",
        )
        scrollbar.pack(side="right", fill="y", padx=(0, 4), pady=8)

        self.caixa_chat = tk.Text(
            area_msg,
            width=1,
            height=1,
            wrap="word",
            bg=COR_BG,
            fg=COR_TEXTO,
            insertbackground="#ffffff",
            selectbackground="#4338ca",
            selectforeground="#ffffff",
            font=("Segoe UI", 10),
            relief="flat",
            bd=0,
            padx=26,
            pady=16,
            spacing1=2,
            spacing2=4,
            spacing3=4,
            state="disabled",
            cursor="xterm",
            yscrollcommand=scrollbar.set,
        )
        self.caixa_chat.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.caixa_chat.yview)

        self.caixa_chat.bind("<Button-1>", lambda e: self.caixa_chat.focus_set())
        self.caixa_chat.bind("<Control-c>", self._copiar_selecao_evento)
        self.caixa_chat.bind("<Control-C>", self._copiar_selecao_evento)
        self.caixa_chat.bind("<Configure>", self._ao_redimensionar_chat)

        # Tags de formatação
        self.caixa_chat.tag_config("voce_tag", foreground=COR_AZUL, font=("Segoe UI", 8, "bold"), spacing1=14)
        self.caixa_chat.tag_config(
            "voce_bolha",
            foreground="#f8fafc",
            background=COR_ELEVADO,
            font=("Segoe UI", 10),
            lmargin1=12,
            lmargin2=12,
            rmargin=12,
            spacing1=7,
            spacing3=7,
        )
        self.caixa_chat.tag_config(
            "anexo_badge",
            foreground="#93c5fd",
            background="#1b2644",
            font=("Segoe UI", 8, "bold"),
            lmargin1=12,
            lmargin2=12,
            spacing1=2,
            spacing3=4,
        )
        self.caixa_chat.tag_config(
            "samira_tag",
            foreground="#c084fc",
            font=("Segoe UI", 9, "bold"),
            spacing1=16,
            spacing3=4,
        )
        self.caixa_chat.tag_config("samira_msg", foreground=COR_TEXTO, font=("Segoe UI", 10), lmargin1=2, lmargin2=2)
        self.caixa_chat.tag_config("negrito", foreground="#ffffff", font=("Segoe UI", 10, "bold"), lmargin1=2, lmargin2=2)
        self.caixa_chat.tag_config(
            "titulo_md",
            foreground="#ffffff",
            font=("Segoe UI", 11, "bold"),
            spacing1=10,
            spacing3=4,
            lmargin1=2,
            lmargin2=2,
        )
        self.caixa_chat.tag_config("codigo_inline", foreground="#93c5fd", background="#1c2238", font=("Consolas", 9))
        self.caixa_chat.tag_config(
            "cancelado",
            foreground="#fbbf24",
            font=("Segoe UI", 9, "italic"),
            lmargin1=4,
            lmargin2=4,
            spacing1=6,
            spacing3=8,
        )
        self.caixa_chat.tag_config(
            "erro",
            foreground="#fca5a5",
            background="#2c1620",
            font=("Segoe UI", 9),
            lmargin1=10,
            lmargin2=10,
            spacing1=6,
            spacing3=6,
        )

        self.menu_chat = tk.Menu(
            self.chat_win,
            tearoff=0,
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            activebackground=COR_ROXO,
            activeforeground="#ffffff",
        )
        self.menu_chat.add_command(label="Copiar seleção (Ctrl+C)", command=self._copiar_selecao)
        self.caixa_chat.bind("<Button-3>", lambda e: self.menu_chat.tk_popup(e.x_root, e.y_root))

    # ============================================================
    # GESTÃO DE CONVERSAS NA BARRA LATERAL (ESTILO GEMINI)
    # ============================================================
    def alternar_sidebar(self):
        if self.sidebar_visivel:
            self.sidebar.pack_forget()
            self.sidebar_visivel = False
        else:
            self.sidebar.pack(side="left", fill="y", before=self.sidebar.master.winfo_children()[1])
            self.sidebar_visivel = True

    def nova_conversa(self, inicial=False):
        if self.ocupada:
            self.cancelar_geracao(silencioso=True)
        self.parar_voz()
        self.remover_anexo()

        # Se já estamos numa conversa vazia, apenas mantém ela
        if not inicial and self.conversa_atual_id in self.conversas:
            if not self.conversas[self.conversa_atual_id]["mensagens"]:
                self._mostrar_tela_inicial()
                self.entrada.focus_set()
                return

        conv_id = uuid.uuid4().hex[:8]
        self.conversas[conv_id] = {
            "titulo": "Nova conversa",
            "session_id": f"samira-{conv_id}",
            "mensagens": [],
        }
        self.ordem_conversas.insert(0, conv_id)
        self.conversa_atual_id = conv_id

        self._atualizar_lista_sidebar()
        self._mostrar_tela_inicial()
        if not inicial:
            self.definir_expressao("parada", f"Nova conversa • {self.workspace_nome}", "#4ade80")
            self.entrada.focus_set()

    def abrir_conversa(self, conv_id):
        if conv_id == self.conversa_atual_id or conv_id not in self.conversas:
            return
        if self.ocupada:
            self.cancelar_geracao(silencioso=True)
        self.parar_voz()
        self.remover_anexo()

        self.conversa_atual_id = conv_id
        self._atualizar_lista_sidebar()

        msgs = self.conversas[conv_id]["mensagens"]
        if not msgs:
            self._mostrar_tela_inicial()
            return

        self.chat_vazio = False
        self.blocos_codigo = []
        self.caixa_chat.config(state="normal")
        self.caixa_chat.delete("1.0", "end")
        self.caixa_chat.config(state="disabled")

        for m in msgs:
            if m["papel"] == "user":
                self._escrever_chat("VOCÊ\n", "voce_tag", forcar_scroll=True)
                if m.get("anexo"):
                    self._escrever_chat(f" 📎 {m['anexo']} \n", "anexo_badge", forcar_scroll=True)
                self._escrever_chat(f" {m['texto']} \n\n", "voce_bolha", forcar_scroll=True)
            else:
                self._escrever_chat("✦ SAMIRABOT\n", "samira_tag", forcar_scroll=True)
                self.caixa_chat.config(state="normal")
                self._renderizar_resposta_completa(
                    m["texto"],
                    fontes=m.get("fontes"),
                    duracao=m.get("duracao"),
                )
                self.caixa_chat.config(state="disabled")

        self.caixa_chat.see("end")
        self.entrada.focus_set()

    def _atualizar_lista_sidebar(self):
        for w in self.lista_conversas_frame.winfo_children():
            w.destroy()

        for cid in self.ordem_conversas[:20]:
            conv = self.conversas[cid]
            ativa = cid == self.conversa_atual_id
            titulo = conv["titulo"]
            if len(titulo) > 25:
                titulo = titulo[:24] + "…"

            btn = tk.Button(
                self.lista_conversas_frame,
                text=f"💬  {titulo}",
                command=lambda c=cid: self.abrir_conversa(c),
                bg=COR_ELEVADO if ativa else COR_SIDEBAR,
                fg="#ffffff" if ativa else COR_TEXTO_SUAVE,
                activebackground=COR_HOVER,
                activeforeground="#ffffff",
                relief="flat",
                bd=0,
                anchor="w",
                padx=10,
                pady=8,
                font=("Segoe UI", 9, "bold" if ativa else "normal"),
                cursor="hand2",
            )
            btn.pack(fill="x", pady=2)

    def _mostrar_tela_inicial(self):
        self.chat_vazio = True
        self.blocos_codigo = []
        self.caixa_chat.config(state="normal")
        self.caixa_chat.delete("1.0", "end")

        card = tk.Frame(self.caixa_chat, bg=COR_BG, pady=18)

        img_grande = self.avatares_grandes.get("parada")
        if img_grande:
            lbl_img = tk.Label(card, image=img_grande, bg=COR_BG)
            lbl_img.image = img_grande
            lbl_img.pack(pady=(8, 10))

        tk.Label(
            card,
            text="Olá! O que vamos programar hoje?",
            fg="#ffffff",
            bg=COR_BG,
            font=("Segoe UI", 16, "bold"),
        ).pack()

        tk.Label(
            card,
            text="Conectada aos seus 42 sistemas, manual do GameMaker e regras GML no AnythingLLM.",
            fg=COR_TEXTO_SUAVE,
            bg=COR_BG,
            font=("Segoe UI", 9),
            wraplength=500,
            justify="center",
        ).pack(pady=(4, 16))

        chips = tk.Frame(card, bg=COR_BG)
        chips.pack(pady=4)

        for titulo, prompt in ATALHOS_INICIO:
            btn = tk.Button(
                chips,
                text=titulo,
                command=lambda p=prompt: self._usar_atalho(p),
                bg=COR_SUPERFICIE,
                fg=COR_TEXTO,
                activebackground=COR_HOVER,
                activeforeground="#ffffff",
                relief="flat",
                bd=0,
                padx=18,
                pady=10,
                font=("Segoe UI", 9),
                cursor="hand2",
            )
            btn.pack(fill="x", pady=4)

        if self.diagnostico_sprites:
            cor_diag = "#f87171" if "⚠" in self.diagnostico_sprites else "#677194"
            tk.Label(
                card,
                text=self.diagnostico_sprites,
                fg=cor_diag,
                bg=COR_BG,
                font=("Segoe UI", 8),
            ).pack(pady=(14, 0))

        self.caixa_chat.window_create("end", window=card)
        self.caixa_chat.tag_add("center_home", "1.0", "end")
        self.caixa_chat.tag_config("center_home", justify="center")
        self.caixa_chat.config(state="disabled")

    def _usar_atalho(self, prompt):
        self.entrada.delete("1.0", "end")
        self.entrada.insert("1.0", prompt)
        self.entrada.focus_set()
        if "anexado" in prompt and not self.arquivo_anexado:
            self.anexar_arquivo()
        else:
            self.enviar_mensagem()

    def _ao_pressionar_enter(self, event):
        if event.state & 0x0001:
            return None
        if not self.ocupada:
            self.enviar_mensagem()
        return "break"

    def _ao_redimensionar_chat(self, event=None):
        largura = self.caixa_chat.winfo_width()
        if largura < 200:
            return
        chars = max(36, (largura - 92) // 8)
        ativos = []
        for txt_cod in self.blocos_codigo:
            if txt_cod.winfo_exists():
                txt_cod.config(width=chars)
                ativos.append(txt_cod)
        self.blocos_codigo = ativos

    def _copiar_selecao_evento(self, event=None):
        self._copiar_selecao()
        return "break"

    def _copiar_selecao(self):
        try:
            selecao = self.caixa_chat.get("sel.first", "sel.last")
            if selecao:
                self.root.clipboard_clear()
                self.root.clipboard_append(selecao)
                self.root.update()
        except tk.TclError:
            pass

    def _copiar_texto_direto(self, texto, botao=None, rotulo_original="📋 Copiar"):
        self.root.clipboard_clear()
        self.root.clipboard_append(texto)
        self.root.update()
        if botao and botao.winfo_exists():
            bg_antigo = botao.cget("bg")
            fg_antigo = botao.cget("fg")
            botao.config(text="✓ Copiado!", fg="#4ade80", bg="#153328")
            self.root.after(
                1800,
                lambda b=botao: b.config(text=rotulo_original, fg=fg_antigo, bg=bg_antigo)
                if b.winfo_exists()
                else None,
            )

    def anexar_arquivo(self):
        caminho = filedialog.askopenfilename(
            parent=self.chat_win,
            title="Escolher script do GameMaker",
            filetypes=[
                ("Scripts GML e Texto", "*.gml *.txt *.py *.json *.md"),
                ("Todos os arquivos", "*.*"),
            ],
        )
        if not caminho:
            return

        try:
            with open(caminho, "r", encoding="utf-8") as f:
                conteudo = f.read()
        except UnicodeDecodeError:
            with open(caminho, "r", encoding="latin-1") as f:
                conteudo = f.read()
        except Exception as e:
            self._escrever_chat(f"\n[Não consegui ler o arquivo: {e}]\n", "erro", forcar_scroll=True)
            return

        nome = os.path.basename(caminho)
        self.arquivo_anexado = (nome, conteudo[:12000])
        self.lbl_anexo.config(text=f"📎 {nome} ({len(conteudo)} caracteres)")
        self.bar_anexo.pack(side="top", fill="x", pady=(0, 8), before=self.borda_input)
        self.entrada.focus_set()

    def remover_anexo(self):
        self.arquivo_anexado = None
        self.bar_anexo.pack_forget()

    def alternar_fixar(self):
        self.fixado_topo = not self.fixado_topo
        self.chat_win.attributes("-topmost", self.fixado_topo)
        if self.fixado_topo:
            self.btn_fixar.config(bg="#2b214d", fg="#d8b4fe")
        else:
            self.btn_fixar.config(bg=COR_ELEVADO, fg=COR_TEXTO_SUAVE)

    # ============================================================
    # SPRITES
    # ============================================================
    def _listar_imagens_disponiveis(self):
        encontradas = []
        for raiz, _, arquivos in os.walk(PASTA_SPRITES):
            for arq in sorted(arquivos):
                if arq.lower().endswith(EXTENSOES_IMAGEM):
                    encontradas.append(os.path.join(raiz, arq))
        for arq in sorted(os.listdir(PASTA_BASE)):
            caminho = os.path.join(PASTA_BASE, arq)
            if os.path.isfile(caminho) and arq.lower().endswith(EXTENSOES_IMAGEM):
                encontradas.append(caminho)
        return encontradas

    def carregar_sprites(self):
        self.sprites = {}
        self.avatares = {}
        self.avatares_grandes = {}

        if not TEM_PIL:
            self.diagnostico_sprites = "⚠ Pillow não instalado (rode: py -m pip install pillow)"
            return

        arquivos_img = self._listar_imagens_disponiveis()
        if not arquivos_img:
            self.diagnostico_sprites = f"⚠ Nenhuma imagem encontrada em: {PASTA_SPRITES}"
            return

        for chave, palavras in REGRAS_EXPRESSOES.items():
            for caminho in arquivos_img:
                nome_low = os.path.basename(caminho).lower()
                if any(p in nome_low for p in palavras):
                    try:
                        self.sprites[chave] = preparar_sprite_flutuante(caminho, TAMANHO_MASCOTE)
                        self.avatares[chave] = preparar_avatar_chat(caminho, TAMANHO_AVATAR, COR_SUPERFICIE)
                        self.avatares_grandes[chave] = preparar_avatar_chat(caminho, TAMANHO_AVATAR_HOME, COR_BG)
                    except Exception:
                        pass
                    break

        if "parada" not in self.sprites and arquivos_img:
            try:
                self.sprites["parada"] = preparar_sprite_flutuante(arquivos_img[0], TAMANHO_MASCOTE)
                self.avatares["parada"] = preparar_avatar_chat(arquivos_img[0], TAMANHO_AVATAR, COR_SUPERFICIE)
                self.avatares_grandes["parada"] = preparar_avatar_chat(arquivos_img[0], TAMANHO_AVATAR_HOME, COR_BG)
            except Exception:
                pass

        self.diagnostico_sprites = f"✓ {len(self.sprites)} expressões prontas" if self.sprites else ""
        self._atualizar_avatar_cabecalho()

    def definir_expressao(self, nova_exp, texto_status=None, cor_status=None):
        self.expressao = nova_exp
        if texto_status is not None:
            self.lbl_status.config(text=texto_status)
        if cor_status is not None:
            self.lbl_ponto.config(fg=cor_status)
        self._atualizar_avatar_cabecalho()

    def _atualizar_avatar_cabecalho(self):
        img = self.avatares.get(self.expressao) or self.avatares.get("parada")
        if img:
            self.lbl_avatar.config(image=img)
            self.lbl_avatar.image = img

    def detectar_expressao(self, pergunta, resposta):
        texto = f"{pergunta} {resposta}".lower()
        if any(p in texto for p in ("obrigad", "valeu", "te amo", "amo vc", "fofa", "linda", "coração", "carinho", "beijo")):
            self.alternador_coracao = not self.alternador_coracao
            return "abraco_coracao" if self.alternador_coracao else "oferecendo_coracao"
        if any(p in texto for p in ("crash", "fatal", "corromp", "apagou tudo", "socorro", "perigo", "assust")):
            return "assustada"
        if any(p in texto for p in ("raiva", "ódio", "odeio", "que saco", "irritad", "droga", "inferno", "bug chato", "não funciona")):
            return "irritada"
        if any(p in texto for p in ("triste", "desisto", "chorar", "perdi", "sinto muito", "desculpa", "deu tudo errado")):
            return "triste"
        if any(p in texto for p in ("funcionou", "deu certo", "consegui", "parabéns", "incrível", "perfeito", "show", "massa", "oba", "sensacional")):
            return "animada"
        return "joinha"

    def _loop_animacao(self):
        self.tick_anim += 1
        self.canvas.delete("all")
        dy = -3 if (self.tick_anim % 12) < 6 else 1

        img = self.sprites.get(self.expressao) or self.sprites.get("parada")
        if img:
            self.canvas.create_image(TAMANHO_MASCOTE // 2, (TAMANHO_MASCOTE // 2) + 4 + dy, image=img)
        else:
            c = self.canvas
            c.create_oval(22, 26 + dy, 132, 136 + dy, fill=COR_SUPERFICIE, outline=COR_ROXO, width=4)
            c.create_text(77, 81 + dy, text="SamiraBot", fill="#ffffff", font=("Segoe UI", 10, "bold"))

        self.root.after(130, self._loop_animacao)

    # ============================================================
    # CONTROLES DO MASCOTE FLUTUANTE
    # ============================================================
    def _ao_pressionar(self, event):
        self._clique_x = event.x
        self._clique_y = event.y
        self._arrastou = False

    def _ao_arrastar(self, event):
        dx = event.x - self._clique_x
        dy = event.y - self._clique_y
        if abs(dx) > 4 or abs(dy) > 4:
            self._arrastou = True
            self.root.geometry(f"+{self.root.winfo_x() + dx}+{self.root.winfo_y() + dy}")

    def _ao_soltar(self, event):
        if not self._arrastou:
            self.alternar_chat()

    def _abrir_menu(self, event):
        self.menu.tk_popup(event.x_root, event.y_root)

    def alternar_chat(self):
        if self.chat_win.state() == "withdrawn":
            mx = self.root.winfo_x()
            my = self.root.winfo_y()
            tela_w = self.root.winfo_screenwidth()
            tela_h = self.root.winfo_screenheight()

            cx = mx - 940 if mx > 950 else max(20, (tela_w - 920) // 2)
            cy = max(25, min(my - 480, tela_h - 770))
            cx = max(15, min(cx, tela_w - 940))

            self.chat_win.geometry(f"920x720+{cx}+{cy}")
            self.chat_win.deiconify()
            aplicar_barra_escura_windows(self.chat_win)
            self.chat_win.lift()
            self.entrada.focus_set()
        else:
            self.esconder_chat()

    def esconder_chat(self):
        self.chat_win.withdraw()

    # ============================================================
    # VOZ FEMININA NATURAL (EDGE-TTS FRANCISCA + FALLBACK OFFLINE)
    # ============================================================
    def alternar_voz(self):
        self.voz_ativa = not self.voz_ativa
        if self.voz_ativa:
            self.btn_voz.config(text="🔊 Voz", bg="#2b214d", fg="#d8b4fe")
        else:
            self.btn_voz.config(text="🔇 Mudo", bg="#2c1c22", fg="#fca5a5")
            self.parar_voz()

    def parar_voz(self):
        self.evento_parar_voz.set()
        if self.processo_voz and self.processo_voz.poll() is None:
            try:
                self.processo_voz.terminate()
            except Exception:
                pass
        self.processo_voz = None

    def _tocar_mp3_windows(self, caminho_mp3, evento_parar):
        """Reproduz MP3 nativamente no Windows (sem instalar pygame) com parada imediata."""
        alias = f"samira_{uuid.uuid4().hex[:6]}"
        winmm = ctypes.windll.winmm
        buf = ctypes.create_unicode_buffer(128)
        erro = winmm.mciSendStringW(f'open "{caminho_mp3}" type mpegvideo alias {alias}', None, 0, None)
        if erro != 0:
            return False
        try:
            winmm.mciSendStringW(f"play {alias}", None, 0, None)
            while not evento_parar.is_set():
                winmm.mciSendStringW(f"status {alias} mode", buf, 128, None)
                if buf.value.strip().lower() != "playing":
                    break
                time.sleep(0.12)
        finally:
            winmm.mciSendStringW(f"stop {alias}", None, 0, None)
            winmm.mciSendStringW(f"close {alias}", None, 0, None)
        return True

    def _falar_offline_sapi(self, fala, evento_parar):
        if evento_parar.is_set():
            return
        comando_ps = (
            "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; "
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.Rate = 1; "
            "$v = $s.GetInstalledVoices() | Where-Object { "
            "$_.VoiceInfo.Name -match 'Maria|Francisca|Heloisa' -or "
            "($_.VoiceInfo.Culture.Name -like 'pt*' -and $_.VoiceInfo.Gender -eq 'Female') "
            "} | Select-Object -First 1; "
            "if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }; "
            "$t = [Console]::In.ReadToEnd(); "
            "if ($t) { $s.Speak($t) }"
        )
        try:
            self.processo_voz = subprocess.Popen(
                ["powershell", "-NoProfile", "-Command", comando_ps],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.processo_voz.communicate(input=fala.encode("utf-8"))
        except Exception as e:
            print("Erro voz SAPI:", e)

    def falar_texto(self, texto, expressao_resposta="joinha", status_final="Pronta"):
        fala = limpar_texto_para_voz(texto)
        if not self.voz_ativa or not fala:
            self.root.after(0, lambda: self.definir_expressao(expressao_resposta, status_final, "#4ade80"))
            self.root.after(
                4000,
                lambda: self.definir_expressao("parada", status_final, "#4ade80") if not self.ocupada else None,
            )
            return

        self.parar_voz()
        evento_parar = threading.Event()
        self.evento_parar_voz = evento_parar

        def _falar():
            self.root.after(0, lambda: self.definir_expressao(expressao_resposta, "Falando...", "#c084fc"))
            tocou_neural = False

            if TEM_EDGE_TTS and not evento_parar.is_set():
                caminho_mp3 = os.path.join(tempfile.gettempdir(), f"samira_voz_{uuid.uuid4().hex[:6]}.mp3")
                try:
                    async def _gerar():
                        comm = edge_tts.Communicate(fala[:1800], VOZ_NEURAL)
                        await comm.save(caminho_mp3)

                    asyncio.run(_gerar())
                    if not evento_parar.is_set() and os.path.exists(caminho_mp3):
                        tocou_neural = self._tocar_mp3_windows(caminho_mp3, evento_parar)
                except Exception as e:
                    print("Edge-TTS indisponível (usando fallback offline):", e)
                finally:
                    if os.path.exists(caminho_mp3):
                        try:
                            os.remove(caminho_mp3)
                        except Exception:
                            pass

            if not tocou_neural and not evento_parar.is_set():
                self._falar_offline_sapi(fala, evento_parar)

            if not evento_parar.is_set():
                self.root.after(
                    0,
                    lambda: self.definir_expressao("parada", status_final, "#4ade80") if not self.ocupada else None,
                )

        threading.Thread(target=_falar, daemon=True).start()

    # ============================================================
    # RENDERIZAÇÃO + AUTO-SCROLL INTELIGENTE + CARDS DE CÓDIGO
    # ============================================================
    def _escrever_chat(self, texto, tag=None, forcar_scroll=False):
        """Só puxa a rolagem para o fim se o usuário já estiver no fundo do chat."""
        _, fim_visivel = self.caixa_chat.yview()
        deve_rolar = forcar_scroll or (fim_visivel >= 0.94)

        self.caixa_chat.config(state="normal")
        if tag:
            self.caixa_chat.insert("end", texto, tag)
        else:
            self.caixa_chat.insert("end", texto)
        if deve_rolar:
            self.caixa_chat.see("end")
        self.caixa_chat.config(state="disabled")

    def _inserir_markdown_texto(self, trecho):
        linhas = trecho.splitlines(keepends=True)
        for linha in linhas:
            m_titulo = re.match(r"^\s*#{1,4}\s+(.*)$", linha.rstrip("\r\n"))
            if m_titulo:
                self.caixa_chat.insert("end", m_titulo.group(1) + "\n", "titulo_md")
                continue

            linha_fmt = re.sub(r"^(\s*)[*-]\s+", r"\1• ", linha)
            tokens = re.split(r"(\*\*[^*\n]+\*\*|`[^`\n]+`)", linha_fmt)
            for tok in tokens:
                if not tok:
                    continue
                if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
                    self.caixa_chat.insert("end", tok[2:-2], "negrito")
                elif tok.startswith("`") and tok.endswith("`") and len(tok) > 2:
                    self.caixa_chat.insert("end", f" {tok[1:-1]} ", "codigo_inline")
                else:
                    self.caixa_chat.insert("end", tok, "samira_msg")

    def _inserir_card_codigo(self, linguagem, codigo):
        borda = tk.Frame(self.caixa_chat, bg=COR_BORDA, padx=1, pady=1)
        card = tk.Frame(borda, bg=COR_CODIGO_BG)
        card.pack(fill="both", expand=True)

        topo_cod = tk.Frame(card, bg=COR_CODIGO_TOPO, padx=12, pady=6)
        topo_cod.pack(fill="x")

        rotulo_lang = linguagem.upper() if linguagem else "GML"
        tk.Label(
            topo_cod,
            text=rotulo_lang,
            fg=COR_AZUL,
            bg=COR_CODIGO_TOPO,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        btn_copiar = tk.Button(
            topo_cod,
            text="📋 Copiar",
            bg="#262e4f",
            fg=COR_TEXTO,
            activebackground="#343f6b",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=10,
            pady=3,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )
        btn_copiar.config(command=lambda c=codigo, b=btn_copiar: self._copiar_texto_direto(c, b, "📋 Copiar"))
        btn_copiar.pack(side="right")

        linhas = codigo.splitlines() or [""]
        altura = min(max(len(linhas), 1), 30)
        largura_chat = max(self.caixa_chat.winfo_width(), 580)
        chars = max(36, (largura_chat - 92) // 8)
        precisa_scroll_x = any(len(l) > chars for l in linhas)

        txt_cod = tk.Text(
            card,
            width=chars,
            height=altura,
            wrap="none",
            bg=COR_CODIGO_BG,
            fg="#e2e8f0",
            selectbackground="#4338ca",
            selectforeground="#ffffff",
            font=("Consolas", 10),
            relief="flat",
            bd=0,
            padx=14,
            pady=10,
            cursor="xterm",
        )
        txt_cod.insert("1.0", codigo)
        aplicar_cores_gml(txt_cod, codigo)
        txt_cod.config(state="disabled")
        txt_cod.pack(fill="x")

        if precisa_scroll_x:
            scroll_x = ttk.Scrollbar(card, orient="horizontal", style="Samira.Horizontal.TScrollbar", command=txt_cod.xview)
            txt_cod.config(xscrollcommand=scroll_x.set)
            scroll_x.pack(fill="x")

        def copiar_do_card(event, w=txt_cod):
            try:
                sel = w.get("sel.first", "sel.last")
                if sel:
                    self._copiar_texto_direto(sel)
            except tk.TclError:
                pass
            return "break"

        def rolar_chat(event):
            self.caixa_chat.yview_scroll(int(-1 * (event.delta / 120)), "units")
            return "break"

        txt_cod.bind("<Button-1>", lambda e, w=txt_cod: w.focus_set())
        txt_cod.bind("<Control-c>", copiar_do_card)
        txt_cod.bind("<Control-C>", copiar_do_card)
        if len(linhas) <= 30:
            txt_cod.bind("<MouseWheel>", rolar_chat)
        topo_cod.bind("<MouseWheel>", rolar_chat)

        self.blocos_codigo.append(txt_cod)
        self.caixa_chat.insert("end", "\n")
        self.caixa_chat.window_create("end", window=borda)
        self.caixa_chat.insert("end", "\n")

    def _inserir_rodape_resposta(self, texto_completo, fontes=None, duracao=None):
        """Exibe o tempo de resposta, fontes consultadas e botão para copiar tudo."""
        barra = tk.Frame(self.caixa_chat, bg="#131729", padx=10, pady=6)

        if duracao is not None:
            tk.Label(
                barra,
                text=f"⏱ {duracao:.1f}s",
                fg="#4ade80",
                bg="#131729",
                font=("Segoe UI", 8, "bold"),
            ).pack(side="left", padx=(0, 10))

        if fontes:
            resumo = ", ".join(fontes[:4])
            if len(fontes) > 4:
                resumo += f" (+{len(fontes) - 4})"
            tk.Label(
                barra,
                text=f"📚 {resumo}",
                fg=COR_AZUL,
                bg="#131729",
                font=("Segoe UI", 8),
            ).pack(side="left", padx=(0, 10))

        btn_tudo = tk.Button(
            barra,
            text="📋 Copiar tudo",
            bg="#222947",
            fg=COR_TEXTO,
            activebackground="#2f3961",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=8,
            pady=2,
            font=("Segoe UI", 8),
            cursor="hand2",
        )
        btn_tudo.config(command=lambda t=texto_completo, b=btn_tudo: self._copiar_texto_direto(t, b, "📋 Copiar tudo"))
        btn_tudo.pack(side="right")

        self.caixa_chat.insert("end", "\n")
        self.caixa_chat.window_create("end", window=barra)
        self.caixa_chat.insert("end", "\n\n")

    def _renderizar_resposta_completa(self, texto_completo, fontes=None, duracao=None):
        partes = re.split(r"(```[\s\S]*?```)", texto_completo)
        for parte in partes:
            if not parte:
                continue
            if parte.startswith("```") and parte.endswith("```"):
                miolo = parte[3:-3]
                m_lang = re.match(r"^([a-zA-Z0-9_+-]*)\n", miolo)
                linguagem = m_lang.group(1) if m_lang else "gml"
                codigo = miolo[m_lang.end():] if m_lang else miolo
                codigo = codigo.strip("\n")
                self._inserir_card_codigo(linguagem or "gml", codigo)
            else:
                self._inserir_markdown_texto(parte)

        self._inserir_rodape_resposta(texto_completo, fontes=fontes, duracao=duracao)

    def _formatar_ultima_resposta(self, meu_req, texto_completo, fontes=None, duracao=None):
        if meu_req != self.req_id:
            return
        _, fim_visivel = self.caixa_chat.yview()
        deve_rolar = fim_visivel >= 0.94

        self.caixa_chat.config(state="normal")
        try:
            self.caixa_chat.delete("inicio_resp", "end")
        except tk.TclError:
            pass

        # Garante que a resposta nunca fique colada na linha de "✦ SAMIRABOT"
        if self.caixa_chat.get("end-2c", "end-1c") != "\n":
            self.caixa_chat.insert("end", "\n")

        self._renderizar_resposta_completa(texto_completo, fontes=fontes, duracao=duracao)
        if deve_rolar:
            self.caixa_chat.see("end")
        self.caixa_chat.config(state="disabled")

    def _extrair_fontes(self, lista_fontes, destino):
        for s in lista_fontes or []:
            if isinstance(s, dict):
                titulo = s.get("title") or s.get("chunkSource") or ""
                if titulo:
                    limpo = os.path.basename(str(titulo).split("://")[-1])
                    if limpo and limpo not in destino:
                        destino.append(limpo)

    # ============================================================
    # ENVIO, CRONÔMETRO AO VIVO E CANCELAMENTO IMEDIATO
    # ============================================================
    def _definir_modo_botao(self, gerando):
        if gerando:
            self.btn_acao.config(
                text="■ Parar",
                command=self.cancelar_geracao,
                bg=COR_PERIGO,
                activebackground=COR_PERIGO_HOVER,
                font=("Segoe UI", 9, "bold"),
            )
        else:
            self.btn_acao.config(
                text="➤",
                command=self.enviar_mensagem,
                bg=COR_ROXO,
                activebackground=COR_ROXO_HOVER,
                font=("Segoe UI", 11, "bold"),
            )

    def _atualizar_cronometro(self, meu_req):
        if not self.ocupada or meu_req != self.req_id:
            return
        decorrido = int(time.time() - self.inicio_req)
        self.lbl_status.config(text=f"Consultando biblioteca... {decorrido}s")
        self.root.after(500, lambda: self._atualizar_cronometro(meu_req))

    def cancelar_geracao(self, silencioso=False):
        if not self.ocupada:
            return
        self.req_id += 1  # Invalida imediatamente qualquer pedaço que chegar depois
        resp = self.resp_ativa
        self.resp_ativa = None
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass

        self.ocupada = False
        self._definir_modo_botao(False)

        if not silencioso:
            self._escrever_chat("\n[Resposta cancelada.]\n\n", "cancelado", forcar_scroll=True)
            self.definir_expressao("parada", f"Cancelada • {self.workspace_nome}", "#fbbf24")

    def enviar_mensagem(self):
        if self.ocupada:
            return
        pergunta = self.entrada.get("1.0", "end-1c").strip()
        if not pergunta:
            return

        if self.chat_vazio:
            self.caixa_chat.config(state="normal")
            self.caixa_chat.delete("1.0", "end")
            self.caixa_chat.config(state="disabled")
            self.chat_vazio = False

        anexo_atual = self.arquivo_anexado
        self.remover_anexo()

        conv = self.conversas[self.conversa_atual_id]
        if conv["titulo"] == "Nova conversa":
            conv["titulo"] = pergunta.replace("\n", " ")[:40]
            self._atualizar_lista_sidebar()

        conv["mensagens"].append({
            "papel": "user",
            "texto": pergunta,
            "anexo": anexo_atual[0] if anexo_atual else None,
        })

        self.entrada.delete("1.0", "end")
        self.parar_voz()

        self.req_id += 1
        meu_req = self.req_id
        self.ocupada = True
        self.inicio_req = time.time()
        self._definir_modo_botao(True)
        self.definir_expressao("pensando", "Consultando biblioteca... 0s", "#fbbf24")
        self._atualizar_cronometro(meu_req)

        self._escrever_chat("VOCÊ\n", "voce_tag", forcar_scroll=True)
        if anexo_atual:
            self._escrever_chat(f" 📎 {anexo_atual[0]} \n", "anexo_badge", forcar_scroll=True)
        self._escrever_chat(f" {pergunta} \n\n", "voce_bolha", forcar_scroll=True)
        self._escrever_chat("✦ SAMIRABOT\n", "samira_tag", forcar_scroll=True)

        self.caixa_chat.config(state="normal")
        self.caixa_chat.mark_set("inicio_resp", "end-1c")
        self.caixa_chat.mark_gravity("inicio_resp", "left")
        self.caixa_chat.config(state="disabled")

        prompt_envio = pergunta
        if anexo_atual:
            nome_arq, conteudo_arq = anexo_atual
            prompt_envio = (
                f"{pergunta}\n\n"
                f"Arquivo anexado ({nome_arq}):\n"
                f"```gml\n{conteudo_arq}\n```"
            )

        threading.Thread(
            target=self._consultar_anythingllm,
            args=(meu_req, self.conversa_atual_id, conv["session_id"], pergunta, prompt_envio),
            daemon=True,
        ).start()

    def _escrever_chunk_seguro(self, meu_req, pedaco):
        if meu_req != self.req_id:
            return
        self._escrever_chat(pedaco, "samira_msg", forcar_scroll=False)

    def _consultar_anythingllm(self, meu_req, conv_id, session_id, pergunta_curta, prompt_envio):
        inicio = time.time()
        dados = {
            "message": prompt_envio,
            "mode": "chat",
            "sessionId": session_id,
        }
        resposta_completa = []
        fontes_usadas = []

        try:
            headers_stream = {
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
                "accept": "*/*",
            }
            resp = requests.post(
                f"{URL_BASE}/workspace/{self.workspace_slug}/stream-chat",
                headers=headers_stream,
                json=dados,
                stream=True,
                timeout=240,
            )
            self.resp_ativa = resp

            if resp.status_code == 200:
                for linha_bytes in resp.iter_lines(chunk_size=1):
                    if meu_req != self.req_id:
                        resp.close()
                        return
                    if not linha_bytes:
                        continue
                    linha = linha_bytes.decode("utf-8", errors="replace")
                    if not linha.startswith("data:"):
                        continue
                    conteudo = linha[5:].strip()
                    if not conteudo:
                        continue
                    try:
                        evento = json.loads(conteudo)
                    except json.JSONDecodeError:
                        continue

                    if evento.get("error"):
                        msg_err = f"[Erro: {evento['error']}]\n\n"
                        self.root.after(0, lambda m=msg_err: self._escrever_chat(m, "erro") if meu_req == self.req_id else None)
                        self.root.after(0, lambda: self.definir_expressao("assustada", "Erro", "#f87171") if meu_req == self.req_id else None)
                        resp.close()
                        return

                    self._extrair_fontes(evento.get("sources"), fontes_usadas)

                    pedaco = evento.get("textResponse")
                    if pedaco:
                        resposta_completa.append(pedaco)
                        self.root.after(0, lambda p=pedaco: self._escrever_chunk_seguro(meu_req, p))

                resp.close()
                if meu_req != self.req_id:
                    return

                texto_final = "".join(resposta_completa)
                duracao = time.time() - inicio
                if conv_id in self.conversas:
                    self.conversas[conv_id]["mensagens"].append({
                        "papel": "assistant",
                        "texto": texto_final,
                        "fontes": list(fontes_usadas),
                        "duracao": duracao,
                    })
                exp = self.detectar_expressao(pergunta_curta, texto_final)
                self.root.after(
                    0,
                    lambda t=texto_final, f=list(fontes_usadas), d=duracao: self._formatar_ultima_resposta(meu_req, t, f, d),
                )
                self.falar_texto(texto_final, exp, f"Pronta ({duracao:.1f}s)")
                return

            resp.close()
            if meu_req != self.req_id:
                return

            # Fallback automático para /chat
            headers_json = {
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
                "accept": "application/json",
            }
            resp_chat = requests.post(
                f"{URL_BASE}/workspace/{self.workspace_slug}/chat",
                headers=headers_json,
                json=dados,
                timeout=240,
            )
            if meu_req != self.req_id:
                return

            if resp_chat.status_code == 200:
                resp_chat.encoding = "utf-8"
                corpo = resp_chat.json()
                texto_final = corpo.get("textResponse", "Sem resposta.")
                self._extrair_fontes(corpo.get("sources"), fontes_usadas)
                duracao = time.time() - inicio
                if conv_id in self.conversas:
                    self.conversas[conv_id]["mensagens"].append({
                        "papel": "assistant",
                        "texto": texto_final,
                        "fontes": list(fontes_usadas),
                        "duracao": duracao,
                    })
                exp = self.detectar_expressao(pergunta_curta, texto_final)
                self.root.after(
                    0,
                    lambda t=texto_final, f=list(fontes_usadas), d=duracao: self._formatar_ultima_resposta(meu_req, t, f, d),
                )
                self.falar_texto(texto_final, exp, f"Pronta ({duracao:.1f}s)")
                return

            detalhe = resp_chat.text.strip()[:300]
            erro = f"[Erro {resp_chat.status_code}: {detalhe}]\n\n"
            self.root.after(0, lambda e=erro: self._escrever_chat(e, "erro") if meu_req == self.req_id else None)
            self.root.after(0, lambda: self.definir_expressao("assustada", "Erro", "#f87171") if meu_req == self.req_id else None)

        except requests.exceptions.ConnectionError:
            if meu_req == self.req_id:
                self.root.after(
                    0,
                    lambda: self._escrever_chat(
                        "[Não consegui conectar ao AnythingLLM. Deixe o AnythingLLM aberto no PC e tente de novo!]\n\n",
                        "erro",
                    ),
                )
                self.root.after(0, lambda: self.definir_expressao("assustada", "AnythingLLM fechado", "#f87171"))
        except Exception as e:
            if meu_req == self.req_id:
                self.root.after(0, lambda err=str(e): self._escrever_chat(f"[Erro: {err}]\n\n", "erro"))
                self.root.after(0, lambda: self.definir_expressao("assustada", "Erro", "#f87171"))
        finally:
            if meu_req == self.req_id:
                self.resp_ativa = None
                self.ocupada = False
                self.root.after(0, lambda: self._definir_modo_botao(False))

    def sair(self):
        self.cancelar_geracao(silencioso=True)
        self.parar_voz()
        self.root.destroy()

    def iniciar(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = MascoteSamira()
    app.iniciar()