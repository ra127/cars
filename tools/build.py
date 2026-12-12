#!/usr/bin/env python3
"""Encrypt the weekly car report for the public site.

Reads <data_dir>/report.json (never committed) and docs/keys.json (public key + the
passphrase-wrapped private key, the same keys as the 2027 dashboard, so the same
passphrase opens both). A fresh AES-256-GCM key encrypts the report and is wrapped with
the RSA-OAEP public key, so this step needs no secret.
Usage: python3 tools/build.py <data_dir> docs [in_name out_name]  (default report.json data.enc.json)
"""
import base64, json, os, sys
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

data_dir, site_dir = Path(sys.argv[1]), Path(sys.argv[2])
IN, OUT = (sys.argv[3], sys.argv[4]) if len(sys.argv) > 4 else ("report.json", "data.enc.json")
payload = json.loads((data_dir / IN).read_text())
keys = json.loads((site_dir / "keys.json").read_text())
pub = serialization.load_der_public_key(base64.b64decode(keys["pub"]))
aes, iv = AESGCM.generate_key(bit_length=256), os.urandom(12)
ct = AESGCM(aes).encrypt(iv, json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(), None)
ek = pub.encrypt(aes, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
b = lambda x: base64.b64encode(x).decode()
(site_dir / OUT).write_text(json.dumps({"v": 1, "ek": b(ek), "iv": b(iv), "ct": b(ct)}))
print("wrote", site_dir / OUT, len(ct), "bytes")
