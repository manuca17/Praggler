"""Configuração central do Praggler — todos os parâmetros afináveis num só sítio."""
import win32con

# ── Janela e ficheiros do modelo ───────────────────────────────────────────────
WINDOW_NAME  = "MKMT2 - De Volta ao Passado"
CFG_FILE     = "./yolov4-tiny/yolov4-tiny-custom.cfg"
WEIGHTS_FILE = "./yolov4-tiny-custom_last.weights"
NAMES_FILE   = "./yolov4-tiny/obj.names"

# ── Nomes das classes (têm de bater certo com obj.names) ───────────────────────
CLS_PRAGA   = "praga"     # alvo principal — dá dinheiro
CLS_OVO     = "ovo"       # serve para detetar se estamos presos
CLS_PGRANDE = "pgrande"   # alvo de reserva quando não há pragas

# ── Confiança mínima POR CLASSE ────────────────────────────────────────────────
# O ovo teve poucos exemplos no treino e sai com confiança mais baixa, por isso
# tem um limiar menor para ainda ser detetado.
CONF_BY_CLASS = {
    CLS_PRAGA:   0.50,
    CLS_PGRANDE: 0.50,
    CLS_OVO:     0.25,
}
# Limiar base (o mais baixo de todos) — usado na recolha inicial e no NMS.
CONFIDENCE = min(CONF_BY_CLASS.values())

# ── Lógica de "preso nos ovos" ─────────────────────────────────────────────────
# Raio (px) à volta do centro/personagem. Se houver um ovo dentro deste raio,
# consideramos que estamos presos e matamos o ovo primeiro.
STUCK_RADIUS = 45

# ── Teleport para praga (saltar obstáculos) ────────────────────────────────────
# Depois de clicar numa praga, se passados TELEPORT_CHECK_DELAY segundos a praga
# não se tiver aproximado do centro pelo menos APPROACH_MARGIN px, usamos uma
# skill de teleport (teclas em TELEPORT_KEYS, alternadas) para saltar para ela.
TELEPORT_CHECK_DELAY = 4.0
APPROACH_MARGIN      = 30
TELEPORT_KEYS        = ['3', '4']

# ── Cliques e timings ──────────────────────────────────────────────────────────
CLICK_Y_OFFSET = 10    # desvio vertical do clique (px); positivo = mais abaixo
CLICK_DELAY    = 5     # intervalo entre cliques automáticos (segundos)
Z_DELAY        = 0.1   # intervalo entre pressionamentos do Z (segundos)
SKILL_INTERVAL = 600   # intervalo entre ciclos de skills (segundos) — 600 = 10 min

# ── Teclas de toggle ───────────────────────────────────────────────────────────
VK_F6 = win32con.VK_F6  # toggle auto-click
VK_F7 = win32con.VK_F7  # toggle Z spam
