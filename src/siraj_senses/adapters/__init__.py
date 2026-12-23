"""Lazy adapters: heavy models load only when a sense is used."""
import importlib
class InstallHint(RuntimeError): pass
def load(module, hint):
    try: return importlib.import_module(module)
    except ImportError as e: raise InstallHint(f"missing optional dependency: {hint}") from e
