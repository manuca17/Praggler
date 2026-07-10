# Praggler 🐛

**Bot de deteção e farm de _pragas_ para Metin2, com visão por computador (YOLOv4-tiny + OpenCV).**

O Praggler captura em tempo real a janela do jogo, deteta os alvos com uma rede neuronal
treinada (`praga`, `pgrande` e `ovo`), escolhe o melhor alvo por prioridade e automatiza
os cliques, o _spam_ de skills e a lógica para não ficar preso nos ovos.

![Praggler a detetar pragas em tempo real](docs/bot.png)

Na imagem: cada alvo detetado é marcado com uma caixa e a respetiva confiança
(`praga 0.99`, `pgrande 0.64`, ...). O HUD em cima à esquerda mostra o estado do bot
(FPS, auto-click, Z-spam, temporizador das skills e o modo atual).

---

## Como funciona

1. **Captura** — uma _thread_ dedicada tira _screenshots_ contínuos da janela do jogo
   (via `win32gui`/`win32ui`), sem depender do rato nem trazer a janela para a frente.
2. **Deteção** — cada frame passa pela rede **YOLOv4-tiny** carregada no OpenCV DNN
   (`cv.dnn.readNetFromDarknet`). Devolve caixas com classe e confiança.
3. **Escolha de alvo** — a função `pick_target` aplica esta prioridade:
   1. **Preso num ovo** → se houver um `ovo` dentro do raio à volta da personagem
      (`STUCK_RADIUS`), mata-o primeiro para se libertar.
   2. **Praga** → o alvo principal (dá dinheiro): ataca a `praga` mais próxima.
   3. **Pgrande** → quando não há pragas, ataca a `pgrande` até aparecerem novas.
4. **Ação** — clica no alvo, faz _spam_ de `Z`, e a cada 10 min executa o ciclo de skills.
   Se depois de clicar numa praga a personagem não se aproximar (obstáculo), usa uma
   skill de _teleport_ para saltar até ela.

## Classes do modelo

O modelo (`yolov4-tiny/obj.names`) reconhece 3 classes:

| Classe    | Descrição                                              |
|-----------|--------------------------------------------------------|
| `praga`   | Alvo principal — dá dinheiro.                          |
| `pgrande` | Praga grande — alvo de reserva quando não há pragas.  |
| `ovo`     | Serve para detetar quando a personagem fica presa.    |

## Requisitos

- **Windows** (usa a API do Win32 para captura e envio de _input_).
- **Python 3.8+**
- Dependências:

```bash
pip install -r requirements.txt
```

> `pywin32`, `opencv-python`, `numpy` e `pydirectinput`.

## Utilização

1. Abre o jogo em **modo janela** (não _fullscreen_).
2. Confirma que o nome da janela em `detector.py` coincide com o teu cliente:

   ```python
   WINDOW_NAME = "MKMT2 - De Volta ao Passado"
   ```

3. Corre o bot:

   ```bash
   python main.py
   ```

4. Abre-se uma janela **"YOLO Detector"** com a deteção em direto e o HUD.

### Atalhos

| Tecla | Ação                                                   |
|-------|--------------------------------------------------------|
| `F6`  | Liga/desliga o **auto-click** no alvo.                 |
| `F7`  | Liga/desliga o **Z-spam** (apanhar itens).            |
| `Q`   | Sai (com a janela do detetor em foco).                |

As skills (`Alt+2,3,4,F1,F2`) correm automaticamente a cada 10 minutos.

## Configuração

Todos os parâmetros afináveis estão reunidos em `config.py`:

| Parâmetro              | Função                                                        |
|------------------------|--------------------------------------------------------------|
| `CONF_BY_CLASS`        | Confiança mínima por classe (o `ovo` usa um limiar menor).   |
| `STUCK_RADIUS`         | Raio (px) para considerar que ficou preso num ovo.           |
| `CLICK_DELAY`          | Intervalo entre cliques automáticos.                         |
| `Z_DELAY`              | Ritmo do _spam_ da tecla Z.                                  |
| `SKILL_INTERVAL`       | Intervalo do ciclo de skills (segundos).                     |
| `TELEPORT_KEYS`        | Teclas de _teleport_ usadas quando fica preso a caminho.    |
| `CLICK_Y_OFFSET`       | Desvio vertical do clique em relação ao centro do alvo.     |

## Ficheiros

```
main.py                          Ponto de entrada — loop principal que junta tudo
config.py                        Configuração central (parâmetros afináveis)
capture.py                       Captura da janela do jogo (WindowCapture)
detection.py                     Deteção YOLOv4-tiny no OpenCV (YoloDetector)
actions.py                       Input (rato/teclado), skills e escolha de alvo
debug_detect.py                  Diagnóstico: mostra a confiança máxima por classe
requirements.txt                 Dependências Python
yolov4-tiny-custom_last.weights  Pesos treinados do modelo
yolov4-tiny/
  yolov4-tiny-custom.cfg         Configuração da rede
  obj.names                      Nomes das classes (ovo, pgrande, praga)
docs/bot.png                     Screenshot do bot em funcionamento
```

### Diagnóstico

Se o bot não estiver a detetar bem, corre o `debug_detect.py` com o jogo aberto e alvos
visíveis — mostra a confiança máxima de cada classe (sem filtro), útil para afinar os
limiares em `CONF_BY_CLASS`.

## Créditos

O _pipeline_ de treino e deteção YOLO deriva do tutorial
[**yolo-opencv-detector** de moises-dias](https://github.com/moises-dias/yolo-opencv-detector).
O Praggler adapta essa base a Metin2, com um modelo próprio para pragas e toda a lógica
de automação e prioridade de alvos.

## Aviso

Projeto para fins educativos e de aprendizagem de visão por computador. A automação de
jogos pode violar os termos de serviço do jogo — usa por tua conta e risco.
