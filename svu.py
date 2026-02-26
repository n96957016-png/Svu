"""
SVU - Sovereign Vault
Cifra file con password + genera codici di recupero
Dipendenze: pkg install python-cryptography
"""

import os
import sys
import json
import base64
import hashlib
import secrets
from pathlib import Path
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

VERSION = "v1"


def derive_key(password: str, salt: bytes) -> bytes:
    kdf = Scrypt(salt=salt, length=32, n=2**14, r=8, p=1)
    return kdf.derive(password.encode())


# ── Cifratura ─────────────────────────────────────────────────────────────
def encrypt_file(input_path: str, password: str) -> str:
    data  = Path(input_path).read_bytes()
    salt  = os.urandom(16)
    nonce = os.urandom(12)
    key   = derive_key(password, salt)
    ct    = AESGCM(key).encrypt(nonce, data, None)

    header = {
        "version":    VERSION,
        "encryption": "AES-GCM-256",
        "kdf":        "scrypt-n14-r8-p1",
        "salt":       base64.b64encode(salt).decode(),
        "nonce":      base64.b64encode(nonce).decode(),
        "filename":   Path(input_path).name,
    }
    hdr_bytes = json.dumps(header).encode()
    out_path  = input_path + ".svu"
    Path(out_path).write_bytes(len(hdr_bytes).to_bytes(4, "big") + hdr_bytes + ct)
    return out_path


def decrypt_file(encrypted_path: str, password: str, output_dir: str = ".") -> str:
    raw     = Path(encrypted_path).read_bytes()
    hdr_len = int.from_bytes(raw[:4], "big")
    header  = json.loads(raw[4:4 + hdr_len])
    ct      = raw[4 + hdr_len:]

    salt  = base64.b64decode(header["salt"])
    nonce = base64.b64decode(header["nonce"])
    key   = derive_key(password, salt)

    try:
        plain = AESGCM(key).decrypt(nonce, ct, None)
    except Exception:
        raise ValueError("Password errata o file corrotto")

    out = Path(output_dir) / ("recovered_" + header["filename"])
    out.write_bytes(plain)
    return str(out)


# ── Recovery codes ────────────────────────────────────────────────────────
def _bundle_path(svu_path: str) -> str:
    return svu_path + ".recovery"


def generate_recovery_codes(password: str, svu_path: str, n: int = 3) -> list:
    codes, slots = [], []
    for _ in range(n):
        raw      = secrets.token_bytes(9)
        code     = base64.b32encode(raw).decode()[:12]
        code_fmt = f"{code[:4]}-{code[4:8]}-{code[8:12]}"
        codes.append(code_fmt)

        salt  = os.urandom(16)
        nonce = os.urandom(12)
        key   = derive_key(code_fmt, salt)
        ct    = AESGCM(key).encrypt(nonce, password.encode(), None)
        slots.append({
            "salt":  base64.b64encode(salt).decode(),
            "nonce": base64.b64encode(nonce).decode(),
            "ct":    base64.b64encode(ct).decode(),
        })

    bundle = {
        "version":     VERSION,
        "fingerprint": hashlib.sha256(password.encode()).hexdigest()[:16],
        "slots":       slots,
    }
    Path(_bundle_path(svu_path)).write_text(json.dumps(bundle, indent=2))
    return codes


def recover_password(code: str, svu_path: str) -> str:
    bundle = json.loads(Path(_bundle_path(svu_path)).read_text())
    for slot in bundle["slots"]:
        try:
            salt  = base64.b64decode(slot["salt"])
            nonce = base64.b64decode(slot["nonce"])
            ct    = base64.b64decode(slot["ct"])
            key   = derive_key(code, salt)
            pwd   = AESGCM(key).decrypt(nonce, ct, None).decode()
            if hashlib.sha256(pwd.encode()).hexdigest()[:16] == bundle["fingerprint"]:
                return pwd
        except Exception:
            continue
    raise ValueError("Codice non valido")


# ── Comandi ───────────────────────────────────────────────────────────────
def cmd_encrypt(file_path: str, password: str):
    if not Path(file_path).exists():
        print(f"Errore: file '{file_path}' non trovato")
        return

    svu = encrypt_file(file_path, password)
    print(f"[OK] Cifrato: {svu}")

    codes = generate_recovery_codes(password, svu)
    print("\n[RECOVERY] Salva questi 3 codici in posti diversi:")
    for i, c in enumerate(codes, 1):
        print(f"  Codice {i}: {c}")
    print(f"\n[OK] Bundle recovery: {_bundle_path(svu)}")
    print("Anche un solo codice basta per recuperare l'accesso.")


def cmd_decrypt(svu_path: str, password: str):
    out = decrypt_file(svu_path, password)
    print(f"[OK] Decifrato: {out}")


def cmd_recover(svu_path: str, code: str):
    pwd = recover_password(code, svu_path)
    print(f"[OK] Password recuperata.")
    out = decrypt_file(svu_path, pwd)
    print(f"[OK] File recuperato: {out}")


# ── Test automatico ───────────────────────────────────────────────────────
def run_test():
    print("=== TEST COMPLETO ===\n")

    test_file = "test_doc.txt"
    Path(test_file).write_text("Contenuto importante da proteggere")
    password = "mia-password-segreta"

    # Cifra + genera recovery
    print("1. Cifratura + generazione codici...")
    svu = encrypt_file(test_file, password)
    codes = generate_recovery_codes(password, svu)
    print(f"   File cifrato: {svu}")
    print(f"   Codici: {codes}")

    # Cancella originale
    os.remove(test_file)
    print("\n2. Originale cancellato (simula perdita)")

    # Recupero con codice (senza password)
    print("\n3. Recupero con Codice 1 (senza password)...")
    recovered_pwd = recover_password(codes[0], svu)
    out = decrypt_file(svu, recovered_pwd)
    content = Path(out).read_text()
    assert "Contenuto importante" in content
    print(f"   [PASS] Contenuto recuperato: '{content}'")

    # Test codice sbagliato
    print("\n4. Test codice sbagliato...")
    try:
        recover_password("XXXX-YYYY-ZZZZ", svu)
    except ValueError as e:
        print(f"   [PASS] Errore corretto: {e}")

    # Cleanup
    for f in [svu, _bundle_path(svu), out]:
        Path(f).unlink(missing_ok=True)

    print("\n=== TUTTI I TEST PASSATI ===")


# ── Entry point ───────────────────────────────────────────────────────────
USAGE = """
Uso:
  python svu.py                              # test automatico
  python svu.py encrypt <file> <password>   # cifra file
  python svu.py decrypt <file.svu> <password>  # decifra file
  python svu.py recover <file.svu> <codice>    # recupera senza password
"""

if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        run_test()
    elif args[0] == "encrypt" and len(args) == 3:
        cmd_encrypt(args[1], args[2])
    elif args[0] == "decrypt" and len(args) == 3:
        cmd_decrypt(args[1], args[2])
    elif args[0] == "recover" and len(args) == 3:
        cmd_recover(args[1], args[2])
    else:
        print(USAGE)

