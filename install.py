"""Aggiunge (o rimuove con --uninstall) il menu "Converti in" al tasto destro.

Scrive solo in HKEY_CURRENT_USER: non servono permessi di amministratore.
"""
import ctypes
import sys
import winreg
from pathlib import Path

from background import new_session
from media import find_tool
from converters import ACTIONS, CONVERSIONS

ROOT = Path(__file__).resolve().parent
PYTHONW = ROOT / ".venv" / "Scripts" / "pythonw.exe"
SCRIPT = ROOT / "convert.py"
MENU_KEY = r"Software\Classes\SystemFileAssociations\{}\shell\AppConversioni"
ACTION_KEY = r"Software\Classes\SystemFileAssociations\{}\shell\{}"


def set_command(verb: str, target: str, expected: dict) -> None:
    path = f"{verb}\\command"
    expected[path] = f'"{PYTHONW}" "{SCRIPT}" {target} "%1"'
    set_values(path, {"": expected[path]})


def verify(expected: dict) -> None:
    """Rilegge il registro: l'installazione è riuscita solo se le voci ci sono davvero."""
    missing = []
    for path, command in expected.items():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
                if winreg.QueryValueEx(key, "")[0] != command:
                    missing.append(path)
        except OSError:
            missing.append(path)
    if missing:
        sys.exit(f"ERRORE: {len(missing)} voci del menu non risultano registrate, per esempio {missing[0]}")
    print(f"Verifica: {len(expected)} voci del menu registrate correttamente")


def notify_explorer() -> None:
    """Avvisa Esplora file che le associazioni sono cambiate."""
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)


def set_values(path: str, values: dict) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        for name, value in values.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def delete_tree(path: str) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            children = [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]
    except FileNotFoundError:
        return
    for child in children:
        delete_tree(f"{path}\\{child}")
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


def install() -> None:
    if not PYTHONW.exists():
        sys.exit(f"Manca {PYTHONW}: creare prima l'ambiente (vedi README.md)")
    expected = {}
    for extension, targets in CONVERSIONS.items():
        menu = MENU_KEY.format(extension)
        delete_tree(menu)
        # SubCommands vuoto = sottomenu definito dalle sottochiavi "shell".
        # MultiSelectModel=Player = menu visibile anche con molti file selezionati.
        set_values(menu, {"MUIVerb": "Converti in", "SubCommands": "", "MultiSelectModel": "Player"})
        for target in targets:
            verb = f"{menu}\\shell\\{target}"
            set_values(verb, {"MUIVerb": "ICO (icona)" if target == "ico" else target.upper(), "MultiSelectModel": "Player"})
            set_command(verb, target, expected)
        print(f"Installato: {extension} -> {', '.join(targets)}")
    for name, action in ACTIONS.items():
        for extension in action["files"]:
            verb = ACTION_KEY.format(extension, action["key"])
            set_values(verb, {"MUIVerb": action["label"], "MultiSelectModel": "Player"})
            set_command(verb, name, expected)
        print(f"Installato: {action['label']}")
    verify(expected)
    notify_explorer()
    try:
        find_tool("ffmpeg")
    except RuntimeError as error:
        print(f"Attenzione, audio e video non funzioneranno: {error}")
    print("Controllo il modello per lo sfondo (la prima volta scarica circa 215 MB)...")
    new_session()


def uninstall() -> None:
    for extension in CONVERSIONS:
        delete_tree(MENU_KEY.format(extension))
    for action in ACTIONS.values():
        for extension in action["files"]:
            delete_tree(ACTION_KEY.format(extension, action["key"]))
    print("Menu rimosso")


if __name__ == "__main__":
    if "--uninstall" in sys.argv:
        uninstall()
        notify_explorer()
    else:
        install()
