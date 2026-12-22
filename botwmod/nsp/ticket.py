"""Switch ticket (.tik) builder (common ticket, RSA-2048 SHA-256 sig type, zero signature)."""
from __future__ import annotations

import struct
from Crypto.Cipher import AES

TICKET_SIZE = 0x2C0
SIG_TYPE_RSA2048_SHA256 = 0x00010004
ISSUER = b"Root-CA00000003-XS00000020"


def build_ticket(rights_id: bytes, titlekey: bytes, keygen: int, keys) -> bytes:
    """Build a 0x2C0-byte common ticket whose title key block is encrypted with titlekek."""
    assert len(rights_id) == 0x10 and len(titlekey) == 0x10
    t = bytearray(TICKET_SIZE)
    struct.pack_into("<I", t, 0x0, SIG_TYPE_RSA2048_SHA256)
    # 0x04..0x13F: zero signature + padding
    t[0x140 : 0x140 + len(ISSUER)] = ISSUER
    tkek = keys.titlekek(keygen)
    enc_titlekey = AES.new(tkek, AES.MODE_ECB).encrypt(titlekey)
    t[0x180:0x190] = enc_titlekey
    t[0x280] = 2  # format version
    t[0x281] = 0  # title key type: common
    struct.pack_into("<H", t, 0x282, 2)  # ticket version
    t[0x284] = 0  # license type: permanent
    t[0x285] = keygen & 0xFF  # master key revision (1-based)
    struct.pack_into("<I", t, 0x286, 0)  # properties
    struct.pack_into("<Q", t, 0x290, 0)  # ticket id
    struct.pack_into("<Q", t, 0x298, 0)  # device id
    t[0x2A0:0x2B0] = rights_id
    struct.pack_into("<I", t, 0x2B0, 0)  # account id
    struct.pack_into("<i", t, 0x2B4, 0)  # sect total size
    struct.pack_into("<i", t, 0x2B8, TICKET_SIZE)  # sect header offset
    struct.pack_into("<h", t, 0x2BC, 0)  # sect num
    struct.pack_into("<h", t, 0x2BE, 0)  # sect entry size
    return bytes(t)
