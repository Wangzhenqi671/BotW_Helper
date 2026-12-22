"""NACP (control.nacp) builder."""
from __future__ import annotations

import struct
from io import BytesIO

NACP_SIZE = 0x4000


def build_nacp(title_name: str, publisher: str, display_version: str, title_id: int) -> bytes:
    buf = bytearray(NACP_SIZE)
    name_b = title_name.encode("utf-8")[:0x1FF]
    pub_b = publisher.encode("utf-8")[:0xFF]
    for lang in range(16):
        base = lang * 0x300
        buf[base : base + len(name_b)] = name_b
        buf[base + 0x200 : base + 0x200 + len(pub_b)] = pub_b
    # 0x3000 ISBN
    struct.pack_into("<I", buf, 0x3028, 0)  # AttributeFlag
    struct.pack_into("<I", buf, 0x302C, 0xFFFFFFFF)  # SupportedLanguageFlag: all
    struct.pack_into("<I", buf, 0x3030, 0)  # ParentalControlFlag
    buf[0x3034] = 0  # Screenshot
    buf[0x3035] = 0  # VideoCapture
    buf[0x3036] = 0  # DataLossConfirmation
    buf[0x3037] = 0  # PlayLogPolicy
    struct.pack_into("<Q", buf, 0x3038, title_id)  # PresenceGroupId
    dv = display_version.encode("ascii", errors="ignore")[:0xF]
    buf[0x3060 : 0x3060 + len(dv)] = dv
    struct.pack_into("<Q", buf, 0x3070, (title_id + 0x1000) & 0xFFFFFFFFFFFFFFFF)  # AddOnContentBaseId
    struct.pack_into("<Q", buf, 0x3078, title_id)  # SaveDataOwnerId
    struct.pack_into("<Q", buf, 0x3080, 0x800000)  # UserAccountSaveDataSize
    struct.pack_into("<Q", buf, 0x3088, 0x800000)  # journal
    for i in range(8):
        struct.pack_into("<Q", buf, 0x30B0 + i * 8, title_id)  # LocalCommunicationId
    buf[0x30F0] = 0  # LogoType
    buf[0x30F1] = 0  # LogoHandling auto
    return bytes(buf)
