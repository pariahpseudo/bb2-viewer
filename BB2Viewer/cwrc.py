# cwrc.py
# Windows / 32bit Python 前提（x86 DLL のため）
import os
import sys
import ctypes
from ctypes import (
    c_int, c_ushort, c_ubyte, c_byte, c_short, c_long, c_ulong,
    c_longlong, c_ulonglong, c_float, c_double
)
from typing import Optional

# 型定義
BYTE   = c_ubyte
USHORT = c_ushort
UWORD  = c_ushort  # 16bit unsigned

class CwrcError(RuntimeError):
    pass

class Cwrc:
    """
    Beauto Balancer 2 向け CWRC DLL ラッパ。
    使い方:
        cwrc = Cwrc()  # DLL が cwrc.py と同じフォルダにある場合
        cwrc.connect(0x1234)
        cwrc.read_region(0x1000, 64)
        v = cwrc.get_uword(0x1000)
        cwrc.write_byte(0x2000, 0xAB)
        cwrc.write_execute()
        cwrc.flash_execute()
        cwrc.disconnect()
    """

    def __init__(self, dll_path: Optional[str] = None, stdcall: bool = True):
        """
        dll_path: 明示パス。None の場合は次の順で探索:
            1) cwrc.py と同じディレクトリ
            2) カレントディレクトリ
            3) PATH
        stdcall: 多くのベンダ DLL は stdcall → True で WinDLL を使う。
                 うまくいかない時は False（cdecl = CDLL）に。
        """
        # 32bit Python 確認（x86 DLL のため）
        if 8 * ctypes.sizeof(ctypes.c_void_p) != 32:
            raise CwrcError("x86 DLL を使うには 32bit Python が必要です（64bit Python ではロード不可）。")

        dll_name_candidates = ["CWRC.dll", "cwrc.dll", "CBB022HIDSDK.dll"]

        # 探索
        candidates = []
        if dll_path:
            candidates.append(dll_path)
        else:
            here = os.path.dirname(os.path.abspath(__file__))
            for name in dll_name_candidates:
                candidates.append(os.path.join(here, name))
            for name in dll_name_candidates:
                candidates.append(os.path.join(os.getcwd(), name))
            candidates.extend(dll_name_candidates)  # PATH 探索に委ねる

        last_err = None
        self._dll = None
        loader = ctypes.WinDLL if stdcall else ctypes.CDLL

        # Python 3.8+ の DLL 検索パス強化（任意）
        add_dir_used = False
        if hasattr(os, "add_dll_directory"):
            try:
                # cwrc.py と同じディレクトリを一時的に検索パスへ
                os.add_dll_directory(os.path.dirname(os.path.abspath(__file__)))
                add_dir_used = True
            except Exception:
                pass

        for path in candidates:
            try:
                self._dll = loader(path)
                break
            except Exception as e:
                last_err = e

        if self._dll is None:
            where = "\n".join(f"- {c}" for c in candidates)
            hint = ""
            if add_dir_used:
                hint = "（add_dll_directory を使用）"
            raise CwrcError(
                f"DLL のロードに失敗しました{hint}。\n"
                f"探した場所:\n{where}\n"
                f"最後のエラー: {last_err}"
            )

        self._bind_prototypes()

    # 関数シグネチャのひも付け
    def _bind_prototypes(self):
        D = self._dll

        # Core
        D.CWRC_Connect.argtypes = [USHORT]
        D.CWRC_Connect.restype  = c_int

        D.CWRC_Disconnect.argtypes = []
        D.CWRC_Disconnect.restype  = None

        D.CWRC_ReadMemMap.argtypes = [c_int, c_int]
        D.CWRC_ReadMemMap.restype  = c_int

        D.CWRC_ReadExecute.argtypes = []
        D.CWRC_ReadExecute.restype  = c_int

        D.CWRC_WriteMemMap.argtypes = [c_int, BYTE]
        D.CWRC_WriteMemMap.restype  = c_int

        D.CWRC_WriteExecute.argtypes = []
        D.CWRC_WriteExecute.restype  = c_int

        D.CWRC_FlashExecute.argtypes = []
        D.CWRC_FlashExecute.restype  = c_int

        D.CWRC_InitializeExecute.argtypes = []
        D.CWRC_InitializeExecute.restype  = c_int

        # Get*
        D.GetMem_SByte.argtypes = [UWORD]
        D.GetMem_SByte.restype  = c_byte

        D.GetMem_SWord.argtypes = [UWORD]
        D.GetMem_SWord.restype  = c_short

        D.GetMem_SLong.argtypes = [UWORD]
        D.GetMem_SLong.restype  = c_long

        D.GetMem_SLongLong.argtypes = [UWORD]
        D.GetMem_SLongLong.restype  = c_longlong

        D.GetMem_UByte.argtypes = [UWORD]
        D.GetMem_UByte.restype  = BYTE

        D.GetMem_UWord.argtypes = [UWORD]
        D.GetMem_UWord.restype  = c_ushort

        D.GetMem_ULong.argtypes = [UWORD]
        D.GetMem_ULong.restype  = c_ulong

        D.GetMem_ULongLong.argtypes = [UWORD]
        D.GetMem_ULongLong.restype  = c_ulonglong

        D.GetMem_Float.argtypes = [UWORD]
        D.GetMem_Float.restype  = c_float

        D.GetMem_Double.argtypes = [UWORD]
        D.GetMem_Double.restype  = c_double

        # Set*
        D.SetMem_SByte.argtypes     = [UWORD, c_byte]
        D.SetMem_SByte.restype      = c_int
        D.SetMem_SWord.argtypes     = [UWORD, c_short]
        D.SetMem_SWord.restype      = c_int
        D.SetMem_SLong.argtypes     = [UWORD, c_long]
        D.SetMem_SLong.restype      = c_int
        D.SetMem_SLongLong.argtypes = [UWORD, c_longlong]
        D.SetMem_SLongLong.restype  = c_int

        D.SetMem_UByte.argtypes     = [UWORD, BYTE]
        D.SetMem_UByte.restype      = c_int
        D.SetMem_UWord.argtypes     = [UWORD, c_ushort]
        D.SetMem_UWord.restype      = c_int
        D.SetMem_ULong.argtypes     = [UWORD, c_ulong]
        D.SetMem_ULong.restype      = c_int
        D.SetMem_ULongLong.argtypes = [UWORD, c_ulonglong]
        D.SetMem_ULongLong.restype  = c_int

        D.SetMem_Float.argtypes     = [UWORD, c_float]
        D.SetMem_Float.restype      = c_int
        D.SetMem_Double.argtypes    = [UWORD, c_double]
        D.SetMem_Double.restype     = c_int

    # ====== 使いやすいメソッド群 ======
    def connect(self, product_id: int) -> None:
        ok = self._dll.CWRC_Connect(USHORT(product_id))
        if ok != 1:
            raise CwrcError("CWRC_Connect 失敗（ボード未接続/占有/製品ID不一致など）")

    def disconnect(self) -> None:
        self._dll.CWRC_Disconnect()

    def read_region(self, start_addr: int, size: int) -> None:
        if self._dll.CWRC_ReadMemMap(start_addr, size) != 1:
            raise CwrcError("CWRC_ReadMemMap 失敗（範囲外 or 未接続）")
        if self._dll.CWRC_ReadExecute() != 1:
            raise CwrcError("CWRC_ReadExecute 失敗")

    def write_byte(self, addr: int, value: int) -> None:
        if self._dll.CWRC_WriteMemMap(addr, BYTE(value)) != 1:
            raise CwrcError("CWRC_WriteMemMap 失敗")

    def write_execute(self) -> None:
        if self._dll.CWRC_WriteExecute() != 1:
            raise CwrcError("CWRC_WriteExecute 失敗")

    def flash_execute(self) -> None:
        if self._dll.CWRC_FlashExecute() != 1:
            raise CwrcError("CWRC_FlashExecute 失敗")

    def initialize_execute(self) -> None:
        if self._dll.CWRC_InitializeExecute() != 1:
            raise CwrcError("CWRC_InitializeExecute 失敗")

    # Get 系（アドレスは「最上位バイトのアドレス」を指定）
    def get_sbyte(self, adr: int) -> int:       return int(self._dll.GetMem_SByte(UWORD(adr)))
    def get_sword(self, adr: int) -> int:       return int(self._dll.GetMem_SWord(UWORD(adr)))
    def get_slong(self, adr: int) -> int:       return int(self._dll.GetMem_SLong(UWORD(adr)))
    def get_slonglong(self, adr: int) -> int:   return int(self._dll.GetMem_SLongLong(UWORD(adr)))
    def get_ubyte(self, adr: int) -> int:       return int(self._dll.GetMem_UByte(UWORD(adr)))
    def get_uword(self, adr: int) -> int:       return int(self._dll.GetMem_UWord(UWORD(adr)))
    def get_ulong(self, adr: int) -> int:       return int(self._dll.GetMem_ULong(UWORD(adr)))
    def get_ulonglong(self, adr: int) -> int:   return int(self._dll.GetMem_ULongLong(UWORD(adr)))
    def get_float(self, adr: int) -> float:     return float(self._dll.GetMem_Float(UWORD(adr)))
    def get_double(self, adr: int) -> float:    return float(self._dll.GetMem_Double(UWORD(adr)))

    # Set 系（戻り値 1/0 を例外化）
    def set_sbyte(self, adr: int, v: int) -> None:
        if self._dll.SetMem_SByte(UWORD(adr), c_byte(v)) != 1: raise CwrcError("SetMem_SByte 失敗")
    def set_sword(self, adr: int, v: int) -> None:
        if self._dll.SetMem_SWord(UWORD(adr), c_short(v)) != 1: raise CwrcError("SetMem_SWord 失敗")
    def set_slong(self, adr: int, v: int) -> None:
        if self._dll.SetMem_SLong(UWORD(adr), c_long(v)) != 1: raise CwrcError("SetMem_SLong 失敗")
    def set_slonglong(self, adr: int, v: int) -> None:
        if self._dll.SetMem_SLongLong(UWORD(adr), c_longlong(v)) != 1: raise CwrcError("SetMem_SLongLong 失敗")

    def set_ubyte(self, adr: int, v: int) -> None:
        if self._dll.SetMem_UByte(UWORD(adr), BYTE(v)) != 1: raise CwrcError("SetMem_UByte 失敗")
    def set_uword(self, adr: int, v: int) -> None:
        if self._dll.SetMem_UWord(UWORD(adr), c_ushort(v)) != 1: raise CwrcError("SetMem_UWord 失敗")
    def set_ulong(self, adr: int, v: int) -> None:
        if self._dll.SetMem_ULong(UWORD(adr), c_ulong(v)) != 1: raise CwrcError("SetMem_ULong 失敗")
    def set_ulonglong(self, adr: int, v: int) -> None:
        if self._dll.SetMem_ULongLong(UWORD(adr), c_ulonglong(v)) != 1: raise CwrcError("SetMem_ULongLong 失敗")

    def set_float(self, adr: int, v: float) -> None:
        if self._dll.SetMem_Float(UWORD(adr), c_float(v)) != 1: raise CwrcError("SetMem_Float 失敗")
    def set_double(self, adr: int, v: float) -> None:
        if self._dll.SetMem_Double(UWORD(adr), c_double(v)) != 1: raise CwrcError("SetMem_Double 失敗")
