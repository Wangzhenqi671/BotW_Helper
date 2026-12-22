"""Parse prod.keys / keys.dat and expose the keys needed to build an NSP."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from Crypto.Cipher import AES


class KeysError(Exception):
    pass


def _aes_ecb_dec(key: bytes, data: bytes) -> bytes:
    return AES.new(key, AES.MODE_ECB).decrypt(data)


def _generate_kek(source: bytes, master_key: bytes, kek_seed: bytes, key_seed: bytes) -> bytes:
    kek = _aes_ecb_dec(master_key, kek_seed)
    src_kek = _aes_ecb_dec(kek, source)
    return _aes_ecb_dec(src_kek, key_seed)


@dataclass
class Keys:
    raw: dict[str, bytes] = field(default_factory=dict)
    source_path: str = ""

    @classmethod
    def from_file(cls, path: str | Path) -> "Keys":
        raw: dict[str, bytes] = {}
        p = str(path).strip().strip('"').strip("'")
        try:
            text = Path(p).read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise KeysError(f"无法读取密钥文件: {e}") from e
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or line.startswith(";") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            name = name.strip().lower()
            value = value.strip().replace(" ", "")
            try:
                raw[name] = bytes.fromhex(value)
            except ValueError:
                continue
        if not raw:
            raise KeysError("密钥文件中没有找到任何有效的 key = hex 条目")
        return cls(raw=raw, source_path=p)

    def _get(self, name: str) -> bytes | None:
        return self.raw.get(name)

    # ---- header key ----
    def header_key(self) -> bytes:
        v = self._get("header_key")
        if v is None or len(v) != 0x20:
            src = self._get("header_key_source")
            kek_src = self._get("header_kek_source")
            mk0 = self._master_key(0)
            if src and kek_src and mk0:
                hkek = _generate_kek(kek_src, mk0, self._get("aes_kek_generation_source") or b"", self._get("aes_key_generation_source") or b"")
                v = _aes_ecb_dec(hkek, src)
            else:
                raise KeysError("密钥文件缺少 header_key（32 字节）")
        if len(v) != 0x20:
            raise KeysError("header_key 长度不是 32 字节")
        return v

    def _master_key(self, idx: int) -> bytes | None:
        v = self._get(f"master_key_{idx:02x}")
        if v and len(v) == 0x10:
            return v
        return None

    def has_keygen(self, keygen: int) -> bool:
        """keygen is 1-based (1 = firmware 1.0.0 keys)."""
        idx = keygen - 1
        if 0 <= idx < 0x20:
            if self._get(f"key_area_key_application_{idx:02x}"):
                return True
            if self._master_key(idx) and self._get("key_area_key_application_source"):
                return True
        return False

    def available_keygens(self) -> list[int]:
        out = []
        for kg in range(1, 0x21):
            if self.has_keygen(kg):
                out.append(kg)
        return out

    def key_area_key_application(self, keygen: int) -> bytes:
        idx = keygen - 1
        if not (0 <= idx < 0x20):
            raise KeysError(f"无效的 keygen: {keygen}")
        v = self._get(f"key_area_key_application_{idx:02x}")
        if v and len(v) == 0x10:
            return v
        mk = self._master_key(idx)
        src = self._get("key_area_key_application_source")
        if mk and src:
            kek_seed = self._get("aes_kek_generation_source")
            key_seed = self._get("aes_key_generation_source")
            if kek_seed and key_seed:
                return _generate_kek(src, mk, kek_seed, key_seed)
        raise KeysError(f"密钥文件缺少 key_area_key_application_{idx:02x}")

    def titlekek(self, keygen: int) -> bytes:
        idx = keygen - 1
        if not (0 <= idx < 0x20):
            raise KeysError(f"无效的 keygen: {keygen}")
        v = self._get(f"titlekek_{idx:02x}")
        if v and len(v) == 0x10:
            return v
        mk = self._master_key(idx)
        src = self._get("titlekek_source")
        if mk and src:
            return _aes_ecb_dec(mk, src)
        raise KeysError(f"密钥文件缺少 titlekek_{idx:02x}")

    def suggest_keygen(self) -> int:
        for kg in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22):
            if self.has_keygen(kg):
                return kg
        avail = self.available_keygens()
        if avail:
            return avail[0]
        raise KeysError("密钥文件中没有可用的 key_area_key_application_XX")
