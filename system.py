"""Funzioni di Windows condivise."""
import ctypes
from contextlib import contextmanager


@contextmanager
def one_at_a_time(name: str):
    """Selezionando molti file partono molti processi: qui quelli pesanti fanno la fila."""
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel32.ReleaseMutex.argtypes = kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    mutex = kernel32.CreateMutexW(None, False, f"AppConversioni-{name}")
    kernel32.WaitForSingleObject(mutex, 0xFFFFFFFF)
    try:
        yield
    finally:
        kernel32.ReleaseMutex(mutex)
        kernel32.CloseHandle(mutex)
