# Clipster — Explicacao Linha por Linha

Guia completo para desenvolvedores iniciantes. Cada arquivo do projeto e explicado em detalhes.

---

## Indice

1. [config.py — Configuracoes](#1-configpy--configuracoes)
2. [store.py — Banco de Dados](#2-storepy--banco-de-dados)
3. [watcher.py — Monitoramento do Clipboard](#3-watcherpy--monitoramento-do-clipboard)
4. [hotkey.py — Atalho Global](#4-hotkeypy--atalho-global)
5. [ui/window.py — Janela do Historico](#5-uiwindowpy--janela-do-historico)
6. [ui/tray.py — Icone na Bandeja do Sistema](#6-uitraypy--icone-na-bandeja-do-sistema)
7. [main.py — Ponto de Entrada](#7-mainpy--ponto-de-entrada)
8. [Fluxo Geral da Aplicacao](#8-fluxo-geral-da-aplicacao)

---

## 1. config.py — Configuracoes

Este arquivo centraliza todas as configuracoes do Clipster. Nenhuma logica de negocios aqui — apenas constantes.

```python
import os
import platform
```

- `os` — funcoes de sistema operacional (caminhos de arquivos, criar pastas)
- `platform` — detecta qual SO esta rodando (Windows, Linux, Mac)

```python
MAX_HISTORY = 200
```

Limite maximo de itens no historico. Quando passar de 200, os mais antigos sao deletados automaticamente.

```python
POLL_INTERVAL = 0.5
```

Intervalo em segundos entre verificacoes do clipboard (legado, atualmente o watcher usa sinais Qt).

```python
HOTKEY = "<ctrl>+<alt>+v" if platform.system() == "Windows" else "<cmd>+v"
```

Define o atalho global:
- **Windows**: `Ctrl+Alt+V`
- **Linux/Mac**: `Super(Meta)+V` (`<cmd>` = tecla Windows/Super no pynput)

```python
if platform.system() == "Windows":
    _base = os.environ.get("APPDATA", os.path.expanduser("~"))
else:
    _base = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
```

Escolhe onde salvar o banco de dados:
- **Windows**: `C:\Users\SeuNome\AppData\Roaming\clipster\`
- **Linux**: `~/.local/share/clipster/`

`os.environ.get("APPDATA", ...)` tenta ler a variavel de ambiente. Se nao existir, usa a pasta home como fallback.

```python
DB_PATH = os.path.join(_base, "clipster", "history.db")
```

Caminho completo do arquivo SQLite. Ex: `C:\Users\joao\AppData\Roaming\clipster\history.db`

```python
PREVIEW_LENGTH = 120
```

Textos no historico sao cortados em 120 caracteres para caber na lista.

---

## 2. store.py — Banco de Dados

Responsavel por salvar e ler o historico do clipboard usando SQLite + SQLAlchemy (ORM).

### Imports

```python
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy import create_engine, Column, Integer, String, DateTime, LargeBinary, text
from sqlalchemy.orm import DeclarativeBase, Session
```

- `dataclass` — cria classes simples automaticamente (sem precisar escrever `__init__`)
- `SQLAlchemy` — ORM que permite trabalhar com banco de dados usando classes Python ao inves de SQL puro
- `LargeBinary` — tipo de coluna para armazenar bytes (usado para imagens)

### Modelo da Tabela

```python
class Base(DeclarativeBase):
    pass
```

Classe base do SQLAlchemy. Todas as tabelas herdam dela.

```python
class ClipEntry(Base):
    __tablename__ = "clip_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    entry_type = Column(String, nullable=False, default="text")
    content = Column(String, nullable=True, unique=True)
    image_data = Column(LargeBinary, nullable=True)
    copied_at = Column(DateTime, default=datetime.utcnow, nullable=False)
```

Cada linha na tabela `clip_history` tem:
- `id` — numero unico, incrementa sozinho
- `entry_type` — `"text"` ou `"image"`
- `content` — texto copiado, ou hash SHA-256 da imagem (para detectar duplicatas)
- `image_data` — bytes PNG da imagem (NULL para textos)
- `copied_at` — quando foi copiado (para ordenar por mais recente)

`unique=True` no `content` impede duplicatas: se copiar o mesmo texto duas vezes, atualiza a data ao inves de criar nova entrada.

### ClipItem (DTO)

```python
@dataclass
class ClipItem:
    id: int
    entry_type: str
    content: Optional[str]
    image_data: Optional[bytes]
    copied_at: datetime
```

Objeto simples para transportar dados entre camadas. O `@dataclass` gera `__init__`, `__repr__` etc automaticamente.

`Optional[str]` = pode ser `str` ou `None`.

### Classe Store

```python
class Store:
    def __init__(self):
        os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
        self.engine = create_engine(f"sqlite:///{config.DB_PATH}")
        Base.metadata.create_all(self.engine)
        self._migrate()
```

1. `os.makedirs(...)` — cria a pasta se nao existir (ex: `AppData/Roaming/clipster/`)
2. `create_engine(...)` — conecta ao banco SQLite
3. `create_all(...)` — cria a tabela se nao existir
4. `self._migrate()` — adiciona colunas novas se o banco e antigo

### Migracao

```python
def _migrate(self):
    with self.engine.connect() as conn:
        result = conn.execute(text("PRAGMA table_info(clip_history)"))
        cols = {row[1] for row in result}
```

`PRAGMA table_info` e um comando SQLite que retorna as colunas de uma tabela. Guardamos os nomes em um `set`.

```python
        if "entry_type" not in cols:
            conn.execute(text("ALTER TABLE clip_history ADD COLUMN entry_type VARCHAR NOT NULL DEFAULT 'text'"))
            conn.commit()
        if "image_data" not in cols:
            conn.execute(text("ALTER TABLE clip_history ADD COLUMN image_data BLOB"))
            conn.commit()
```

Se a coluna nao existe (banco antigo), adiciona com `ALTER TABLE`. Assim o usuario nao perde o historico ao atualizar.

### Adicionar Texto

```python
def add(self, content: str) -> None:
    if not content or not content.strip():
        return
```

Ignora strings vazias ou so com espacos.

```python
    with Session(self.engine) as session:
        existing = session.query(ClipEntry).filter_by(content=content).first()
        if existing:
            existing.copied_at = datetime.utcnow()
            existing.entry_type = "text"
        else:
            session.add(ClipEntry(entry_type="text", content=content, copied_at=datetime.utcnow()))
        session.commit()
        self._enforce_limit(session)
```

- Abre uma sessao com o banco
- Procura se o texto ja existe
- Se existe: atualiza a data (sobe pro topo da lista)
- Se nao existe: cria entrada nova
- `session.commit()` — salva no banco
- `_enforce_limit()` — remove itens antigos se passou do limite

### Adicionar Imagem

```python
def add_image(self, image_data: bytes, image_hash: str) -> None:
    with Session(self.engine) as session:
        existing = session.query(ClipEntry).filter_by(content=image_hash).first()
```

Imagens sao identificadas pelo hash SHA-256. Se a mesma imagem for copiada de novo, o hash sera igual e o registro e atualizado ao inves de duplicar.

```python
        if existing:
            existing.copied_at = datetime.utcnow()
            existing.image_data = image_data
        else:
            session.add(ClipEntry(
                entry_type="image",
                content=image_hash,
                image_data=image_data,
                copied_at=datetime.utcnow(),
            ))
```

- `content` guarda o hash (string hexadecimal de 64 chars)
- `image_data` guarda os bytes PNG da imagem

### Buscar Tudo

```python
def get_all(self) -> list[ClipItem]:
    with Session(self.engine) as session:
        entries = (
            session.query(ClipEntry)
            .order_by(ClipEntry.copied_at.desc())
            .all()
        )
```

Busca todas as entradas, ordenadas por data decrescente (mais recente primeiro).

```python
        return [
            ClipItem(
                id=e.id,
                entry_type=e.entry_type or "text",
                content=e.content,
                image_data=e.image_data,
                copied_at=e.copied_at,
            )
            for e in entries
        ]
```

Converte cada `ClipEntry` (SQLAlchemy) em `ClipItem` (dataclass simples). Isso evita problemas com a sessao fechada.

### Limite do Historico

```python
def _enforce_limit(self, session: Session) -> None:
    count = session.query(ClipEntry).count()
    if count > config.MAX_HISTORY:
        oldest = (
            session.query(ClipEntry)
            .order_by(ClipEntry.copied_at.asc())
            .limit(count - config.MAX_HISTORY)
            .all()
        )
        for entry in oldest:
            session.delete(entry)
        session.commit()
```

Se tem mais de 200 itens, pega os mais antigos (ascendente = antigos primeiro) e deleta o excedente.

---

## 3. watcher.py — Monitoramento do Clipboard

Detecta quando o usuario copia algo (texto ou imagem) e salva no banco.

### Imports

```python
import hashlib
import logging

from PyQt6.QtCore import QObject, QByteArray, QBuffer, QIODevice
from PyQt6.QtWidgets import QApplication
```

- `hashlib` — gera hash SHA-256 de imagens para deduplicacao
- `QObject` — classe base do Qt para usar sinais/slots
- `QByteArray`, `QBuffer`, `QIODevice` — usados para converter imagem em bytes PNG

### Classe ClipboardWatcher

```python
class ClipboardWatcher(QObject):
    def __init__(self, store: Store, on_change=None):
        super().__init__()
        self.store = store
        self.on_change = on_change
        self._last_text = ""
        self._last_image_hash = ""
```

- Herda de `QObject` (necessario para usar sinais Qt)
- `on_change` — callback chamado quando novo item e detectado (para atualizar a UI)
- `_last_text` / `_last_image_hash` — evita processar o mesmo conteudo repetidamente

### Iniciar Monitoramento

```python
def start(self):
    clipboard = QApplication.clipboard()
    clipboard.dataChanged.connect(self._on_change)
```

`QApplication.clipboard()` retorna o clipboard do sistema. O sinal `dataChanged` e emitido automaticamente pelo Qt toda vez que algo e copiado. Conectamos ele ao nosso metodo `_on_change`.

**Por que nao usar uma thread com polling?** Porque o Qt ja tem um mecanismo nativo para detectar mudancas no clipboard. E mais eficiente e confiavel.

### Processar Mudanca

```python
def _on_change(self):
    clipboard = QApplication.clipboard()
    mime = clipboard.mimeData()
    if mime is None:
        return
```

`mimeData()` retorna os dados do clipboard com informacao de tipo (texto, imagem, HTML, etc).

```python
    if mime.hasImage():
        image = clipboard.image()
        if image.isNull():
            return
```

Se o clipboard contem uma imagem, pegamos ela. `isNull()` verifica se e uma imagem valida.

```python
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buf, "PNG")
        img_bytes = bytes(ba)
```

Converte a imagem Qt (`QImage`) para bytes PNG:
1. Cria um `QByteArray` (buffer de bytes)
2. Cria um `QBuffer` apontando para ele
3. Abre o buffer para escrita
4. Salva a imagem como PNG dentro do buffer
5. Converte para `bytes` Python

```python
        img_hash = hashlib.sha256(img_bytes).hexdigest()
        if img_hash != self._last_image_hash:
            self._last_image_hash = img_hash
            self._last_text = ""
            self.store.add_image(img_bytes, img_hash)
```

- Gera hash SHA-256 da imagem (string hexadecimal de 64 caracteres)
- Compara com o ultimo hash para evitar processar a mesma imagem
- Se e nova: salva no banco e limpa o rastreador de texto

```python
    elif mime.hasText():
        text = clipboard.text()
        if text and text != self._last_text:
            self._last_text = text
            self._last_image_hash = ""
            self.store.add(text)
```

Para texto: mesma logica. Compara com o ultimo texto. Se e diferente, salva no banco.

---

## 4. hotkey.py — Atalho Global

Captura um atalho de teclado global (funciona mesmo quando o Clipster nao esta em foco).

```python
import threading
from pynput import keyboard
```

- `threading.Thread` — roda em thread separada para nao bloquear a UI
- `pynput` — biblioteca para capturar teclas globalmente no sistema

```python
class HotkeyListener(threading.Thread):
    def __init__(self, on_trigger):
        super().__init__(daemon=True, name="HotkeyListener")
        self.on_trigger = on_trigger
        self._listener = None
```

- `daemon=True` — a thread morre automaticamente quando o programa principal fecha
- `on_trigger` — funcao chamada quando o atalho e pressionado

```python
    def run(self):
        with keyboard.GlobalHotKeys({config.HOTKEY: self._handle}) as listener:
            self._listener = listener
            listener.join()
```

- `GlobalHotKeys` — escuta combinacoes de teclas no nivel do SO
- Recebe um dicionario: `{"<ctrl>+<alt>+v": funcao_callback}`
- `listener.join()` — mantem a thread viva enquanto o listener esta ativo

```python
    def _handle(self):
        self.on_trigger()
```

Quando o atalho e detectado, chama o callback. Simples assim.

**Importante**: este metodo roda na thread do pynput, NAO na thread principal do Qt. Por isso no `main.py` usamos `QMetaObject.invokeMethod` para "transferir" a chamada para a thread correta.

---

## 5. ui/window.py — Janela do Historico

A janela popup que aparece quando o usuario pressiona o atalho. Mostra a lista de textos e imagens copiados.

### Funcao _paste()

```python
def _paste():
    time.sleep(0.15)
    _keyboard.press(Key.ctrl)
    _keyboard.press("v")
    _keyboard.release("v")
    _keyboard.release(Key.ctrl)
```

Simula Ctrl+V usando pynput. O `sleep(0.15)` da tempo para a janela do Clipster fechar antes de colar.

### Classe HistoryWindow

```python
class HistoryWindow(QWidget):
    paste_signal = pyqtSignal()
```

- Herda de `QWidget` (janela basica do Qt)
- `paste_signal` — sinal customizado para pedir colagem de forma thread-safe

```python
    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self._setup_ui()
        self.paste_signal.connect(self._do_paste)
```

Conecta o sinal `paste_signal` ao metodo `_do_paste`. Quando `paste_signal.emit()` e chamado, `_do_paste()` executa na thread principal.

### Configuracao da Interface (_setup_ui)

```python
    self.setWindowFlags(
        Qt.WindowType.Tool |
        Qt.WindowType.FramelessWindowHint |
        Qt.WindowType.WindowStaysOnTopHint
    )
```

Flags da janela:
- `Tool` — nao aparece na barra de tarefas
- `FramelessWindowHint` — sem barra de titulo (visual limpo)
- `WindowStaysOnTopHint` — sempre por cima de outras janelas

```python
    self.list_widget = QListWidget()
    self.list_widget.setIconSize(QSize(48, 48))
```

Lista que mostra os itens. `setIconSize(48, 48)` define o tamanho dos thumbnails de imagem.

```python
    self.list_widget.itemActivated.connect(self._on_item_activated)
```

`itemActivated` dispara quando o usuario da duplo-clique ou pressiona Enter num item.

### Mostrar e Focar (@pyqtSlot)

```python
    @pyqtSlot()
    def show_and_focus(self):
```

`@pyqtSlot()` registra o metodo como um "slot" Qt. Isso e **obrigatorio** para que `QMetaObject.invokeMethod` consiga encontrar e chamar este metodo pelo nome (como string).

```python
        self._refresh_list()
        self.search.clear()
        self.show()
        self.raise_()
        self.activateWindow()
        self.search.setFocus()
```

1. Atualiza a lista com dados do banco
2. Limpa o campo de busca
3. Mostra a janela
4. Traz para frente (`raise_`)
5. Ativa (recebe foco do SO)
6. Coloca o cursor no campo de busca

```python
        screen = self.screen().availableGeometry()
        self.move(
            screen.center().x() - self.width() // 2,
            screen.center().y() - self.height() // 2,
        )
```

Centraliza a janela na tela. `availableGeometry()` exclui a barra de tarefas.

### Renderizar Lista

```python
    def _refresh_list(self, filter_text=""):
        self.list_widget.clear()
        entries = self.store.get_all()
```

Limpa a lista e busca todos os itens do banco.

```python
        for entry in entries:
            if entry.entry_type == "image":
                label = "[Image]"
                if filter_text and filter_text.lower() not in label.lower():
                    continue
```

Para imagens: so filtra se o usuario digitou algo que bata com "[Image]".

```python
                item = QListWidgetItem()
                item.setData(Qt.ItemDataRole.UserRole, entry)
```

Cada item da lista carrega o objeto `ClipItem` completo em `UserRole`. Assim quando o usuario clica, temos todos os dados.

```python
                if entry.image_data:
                    pixmap = QPixmap()
                    pixmap.loadFromData(entry.image_data)
                    if not pixmap.isNull():
                        thumb = pixmap.scaled(
                            48, 48,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                        item.setIcon(QIcon(thumb))
                        item.setText(f"[Image]  {pixmap.width()}x{pixmap.height()}px")
```

Para imagens com dados validos:
1. Carrega os bytes PNG num `QPixmap`
2. Redimensiona para 48x48 mantendo proporcao
3. Define como icone do item da lista
4. Mostra texto com resolucao original (ex: `[Image]  1920x1080px`)

```python
            else:
                preview = (entry.content or "").replace("\n", " ").replace("\r", "")
                if filter_text.lower() not in preview.lower():
                    continue
                if len(preview) > config.PREVIEW_LENGTH:
                    preview = preview[: config.PREVIEW_LENGTH] + "…"
```

Para textos:
1. Remove quebras de linha para exibir em uma linha so
2. Filtra pelo texto de busca
3. Corta em 120 caracteres com reticencias

### Colar Item Selecionado

```python
    def _on_item_activated(self, item: QListWidgetItem):
        entry: ClipItem = item.data(Qt.ItemDataRole.UserRole)
        clipboard = QApplication.clipboard()
        clipboard.blockSignals(True)
```

`blockSignals(True)` e **essencial**. Sem isso, ao colocar o conteudo no clipboard, o watcher detectaria como "novo" item e:
- Textos subiriam pro topo da lista
- Imagens seriam duplicadas (PNG re-encodado pode ter hash diferente)

```python
        if entry.entry_type == "image" and entry.image_data:
            pixmap = QPixmap()
            pixmap.loadFromData(entry.image_data)
            clipboard.setPixmap(pixmap)
        else:
            clipboard.setText(entry.content or "")
        clipboard.blockSignals(False)
```

Coloca o conteudo no clipboard do sistema e reativa os sinais.

```python
        self.hide()
        self.paste_signal.emit()
```

Fecha a janela e emite o sinal para simular Ctrl+V.

### Teclado

```python
    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.list_widget.currentItem()
            if item:
                self._on_item_activated(item)
        elif event.key() == Qt.Key.Key_Down:
            ...
        elif event.key() == Qt.Key.Key_Up:
            ...
```

Intercepta teclas:
- **Esc** — fecha a janela
- **Enter** — cola o item selecionado
- **Setas** — navega pela lista

### Perda de Foco

```python
    def focusOutEvent(self, event):
        QTimer.singleShot(100, self._hide_if_not_focused)

    def _hide_if_not_focused(self):
        if not self.isActiveWindow():
            self.hide()
```

Quando a janela perde o foco (usuario clicou em outro lugar), esconde apos 100ms. O delay evita fechar durante transicoes rapidas de foco.

---

## 6. ui/tray.py — Icone na Bandeja do Sistema

O icone que aparece no canto inferior direito (bandeja/system tray).

### Gerar Icone Programaticamente

```python
def _make_icon() -> QIcon:
    pixmap = QPixmap(QSize(32, 32))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#3a6edb"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, 24, 26, 3, 3)
    painter.setBrush(QColor("#ffffff"))
    painter.drawRoundedRect(10, 0, 12, 8, 2, 2)
    painter.end()
    return QIcon(pixmap)
```

Desenha um icone de clipboard:
1. Cria imagem 32x32 transparente
2. Inicia QPainter (ferramenta de desenho do Qt)
3. Desenha retangulo azul arredondado (corpo do clipboard)
4. Desenha retangulo branco no topo (clip/prendedor)

Isso evita depender de arquivo de imagem externo.

### Classe TrayIcon

```python
class TrayIcon(QSystemTrayIcon):
    def __init__(self, window, store, parent=None):
        super().__init__(parent)
        self.window = window
        self.store = store
        self.setIcon(_make_icon())
        self.setToolTip("Clipster — Clipboard Manager")
        self._build_menu()
        self.activated.connect(self._on_activated)
        self.show()
```

- Herda de `QSystemTrayIcon` — widget especial do Qt para bandeja do sistema
- `setToolTip` — texto ao passar o mouse
- `activated` — sinal emitido ao clicar no icone

### Menu de Contexto

```python
    def _build_menu(self):
        menu = QMenu()
        open_action = menu.addAction("Open History")
        open_action.triggered.connect(self.window.show_and_focus)
        clear_action = menu.addAction("Clear History")
        clear_action.triggered.connect(self._clear)
        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(self._quit)
        self.setContextMenu(menu)
```

Botao direito no icone mostra 3 opcoes:
- Abrir historico
- Limpar historico
- Sair

```python
    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.window.show_and_focus()
```

Clique simples (esquerdo) no icone abre a janela. `Trigger` = clique unico.

---

## 7. main.py — Ponto de Entrada

Conecta todos os componentes e inicia o loop de eventos Qt.

```python
def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
```

- `QApplication` — toda aplicacao Qt precisa de exatamente uma instancia
- `setQuitOnLastWindowClosed(False)` — o app continua rodando mesmo quando a janela fecha (fica no tray)

```python
    store = Store()
    window = HistoryWindow(store)
    tray = TrayIcon(window, store)
```

Cria os 3 componentes principais na ordem:
1. **Store** — cria/conecta ao banco de dados
2. **Window** — cria a janela (mas nao mostra ainda)
3. **TrayIcon** — mostra o icone na bandeja

```python
    def on_clip_change():
        window.refresh()

    watcher = ClipboardWatcher(store, on_change=on_clip_change)
    watcher.start()
```

O watcher roda na thread principal via sinal Qt (`dataChanged`). Quando detecta algo novo no clipboard, chama `window.refresh()` diretamente — e seguro porque esta na mesma thread.

```python
    def on_hotkey():
        QMetaObject.invokeMethod(window, "show_and_focus", Qt.ConnectionType.QueuedConnection)

    hotkey = HotkeyListener(on_trigger=on_hotkey)
    hotkey.start()
```

O hotkey roda em **outra thread** (pynput). Por isso NAO podemos chamar `window.show_and_focus()` diretamente — violaria a regra do Qt de que widgets so podem ser modificados pela thread principal.

`QMetaObject.invokeMethod` resolve isso: agenda a chamada para executar na thread principal na proxima iteracao do event loop. `QueuedConnection` = "coloca na fila, executa quando puder".

```python
    sys.exit(app.exec())
```

`app.exec()` inicia o **event loop** do Qt. Ele fica processando eventos (cliques, sinais, timers) ate `QApplication.quit()` ser chamado. `sys.exit()` retorna o codigo de saida ao SO.

---

## 8. Fluxo Geral da Aplicacao

### Quando o usuario copia algo:

```
Ctrl+C (em qualquer app)
    → SO atualiza o clipboard
    → Qt emite QClipboard.dataChanged
    → ClipboardWatcher._on_change() e chamado
    → Verifica se e texto ou imagem
    → Salva no SQLite via Store
    → Chama window.refresh() se a janela estiver aberta
```

### Quando o usuario pressiona o atalho (Ctrl+Alt+V):

```
Teclado detectado pelo pynput (thread separada)
    → HotkeyListener._handle()
    → on_hotkey() — usa QMetaObject.invokeMethod
    → HistoryWindow.show_and_focus() executa na thread principal
    → Busca historico do SQLite
    → Renderiza lista com textos e thumbnails
    → Centraliza e mostra a janela
```

### Quando o usuario seleciona um item:

```
Enter ou duplo-clique num item
    → _on_item_activated()
    → Bloqueia sinais do clipboard (evita loop)
    → Coloca conteudo no clipboard do sistema
    → Desbloqueia sinais
    → Esconde a janela
    → Emite paste_signal
    → _do_paste() simula Ctrl+V
    → Conteudo e colado no app que estava em foco
```

---

## Conceitos Importantes

### Thread Safety no Qt

Widgets Qt so podem ser modificados pela **thread principal**. Quando queremos atualizar a UI de outra thread (como o pynput), usamos:

- `QMetaObject.invokeMethod(obj, "metodo", QueuedConnection)` — agenda execucao na thread principal
- `@pyqtSlot()` — registra o metodo para ser encontrado pelo `invokeMethod`

### Sinais e Slots

E o sistema de comunicacao do Qt:
- **Sinal** (`pyqtSignal`) — "evento aconteceu" (ex: `paste_signal`, `dataChanged`)
- **Slot** — funcao que responde ao sinal (ex: `_do_paste`, `_on_change`)
- **connect** — liga um sinal a um slot

### blockSignals

Usado para evitar loops:
```
Selecionar item → copiar pro clipboard → watcher detecta → "novo item!" → duplica
```
Com `blockSignals(True)`, o clipboard nao emite `dataChanged` durante a operacao.