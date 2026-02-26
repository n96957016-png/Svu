"""
SVU Menu - Interfaccia interattiva per Termux
Richiede: svu.py nella stessa cartella
"""

import os
import sys
import getpass
from pathlib import Path

# Importa funzioni da svu.py
from svu import cmd_encrypt, cmd_decrypt, cmd_recover, _bundle_path


def clear():
    os.system("clear")


def pause():
    input("\nPremi INVIO per continuare...")


def header():
    print("=" * 40)
    print("        SVU - Sovereign Vault")
    print("=" * 40)


def list_svu_files():
    """Elenca file .svu nella cartella corrente"""
    files = sorted(Path(".").glob("*.svu"))
    return [f for f in files if not f.name.endswith(".recovery")]


def menu_encrypt():
    clear()
    header()
    print("  CIFRA FILE\n")

    # Mostra file disponibili
    all_files = [f for f in Path(".").iterdir()
                 if f.is_file() and not f.suffix == ".svu"
                 and not f.name.endswith(".recovery")
                 and not f.name.startswith(".")]

    if not all_files:
        print("Nessun file trovato nella cartella corrente.")
        pause()
        return

    print("File disponibili:")
    for i, f in enumerate(all_files, 1):
        size = f.stat().st_size
        size_str = f"{size} B" if size < 1024 else f"{size//1024} KB"
        print(f"  {i}. {f.name} ({size_str})")

    print()
    scelta = input("Numero file (o INVIO per annullare): ").strip()
    if not scelta:
        return

    try:
        idx = int(scelta) - 1
        if idx < 0 or idx >= len(all_files):
            raise ValueError()
        file_path = str(all_files[idx])
    except ValueError:
        print("Scelta non valida.")
        pause()
        return

    print()
    password = getpass.getpass("Password: ")
    confirm  = getpass.getpass("Conferma password: ")

    if password != confirm:
        print("\nLe password non coincidono.")
        pause()
        return

    if len(password) < 6:
        print("\nPassword troppo corta (minimo 6 caratteri).")
        pause()
        return

    print()
    try:
        cmd_encrypt(file_path, password)
        print("\n⚠️  IMPORTANTE: salva i codici sopra in un posto sicuro!")
        print("    Servono per recuperare il file se dimentichi la password.")
    except Exception as e:
        print(f"\nErrore: {e}")

    pause()


def menu_decrypt():
    clear()
    header()
    print("  DECIFRA FILE\n")

    files = list_svu_files()
    if not files:
        print("Nessun file .svu trovato.")
        pause()
        return

    print("File cifrati disponibili:")
    for i, f in enumerate(files, 1):
        has_recovery = Path(_bundle_path(str(f))).exists()
        tag = " [ha recovery]" if has_recovery else ""
        print(f"  {i}. {f.name}{tag}")

    print()
    scelta = input("Numero file (o INVIO per annullare): ").strip()
    if not scelta:
        return

    try:
        idx = int(scelta) - 1
        if idx < 0 or idx >= len(files):
            raise ValueError()
        svu_path = str(files[idx])
    except ValueError:
        print("Scelta non valida.")
        pause()
        return

    print()
    password = getpass.getpass("Password: ")

    try:
        cmd_decrypt(svu_path, password)
    except ValueError as e:
        print(f"\nErrore: {e}")

    pause()


def menu_recover():
    clear()
    header()
    print("  RECUPERA CON CODICE\n")

    files = list_svu_files()
    files_with_recovery = [f for f in files
                           if Path(_bundle_path(str(f))).exists()]

    if not files_with_recovery:
        print("Nessun file con recovery disponibile.")
        pause()
        return

    print("File recuperabili:")
    for i, f in enumerate(files_with_recovery, 1):
        print(f"  {i}. {f.name}")

    print()
    scelta = input("Numero file (o INVIO per annullare): ").strip()
    if not scelta:
        return

    try:
        idx = int(scelta) - 1
        if idx < 0 or idx >= len(files_with_recovery):
            raise ValueError()
        svu_path = str(files_with_recovery[idx])
    except ValueError:
        print("Scelta non valida.")
        pause()
        return

    print()
    code = input("Inserisci codice (formato XXXX-YYYY-ZZZZ): ").strip().upper()

    try:
        cmd_recover(svu_path, code)
    except ValueError as e:
        print(f"\nErrore: {e}")

    pause()


def menu_list():
    clear()
    header()
    print("  FILE NELLA CARTELLA\n")

    all_files = [f for f in sorted(Path(".").iterdir())
                 if f.is_file() and not f.name.startswith(".")]

    if not all_files:
        print("Cartella vuota.")
    else:
        for f in all_files:
            size = f.stat().st_size
            size_str = f"{size} B" if size < 1024 else f"{size//1024} KB"
            tag = " 🔒" if f.suffix == ".svu" else ""
            print(f"  {f.name} ({size_str}){tag}")

    pause()


def main():
    while True:
        clear()
        header()
        print()
        print("  1. Cifra file")
        print("  2. Decifra file")
        print("  3. Recupera con codice")
        print("  4. Mostra file")
        print("  0. Esci")
        print()

        scelta = input("Scelta: ").strip()

        if scelta == "1":
            menu_encrypt()
        elif scelta == "2":
            menu_decrypt()
        elif scelta == "3":
            menu_recover()
        elif scelta == "4":
            menu_list()
        elif scelta == "0":
            clear()
            print("Arrivederci.")
            sys.exit(0)
        else:
            pass  # Ignora input non validi


if __name__ == "__main__":
    main()
