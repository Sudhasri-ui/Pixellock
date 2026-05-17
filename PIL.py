# Compatibility shim: some environments have Pillow installed as a lowercase
# 'pil' package. This module exposes the expected `PIL` import API by
# re-exporting symbols from the installed 'pil' package.
import importlib

try:
    _pil = importlib.import_module('pil')
except Exception:
    _pil = None

if _pil is None:
    raise ImportError("Could not import the 'pil' package (Pillow). Please install Pillow.")

# Re-export commonly used names from the package-level module
for _name in getattr(_pil, '__all__', dir(_pil)):
    if not _name.startswith('_'):
        try:
            globals()[_name] = getattr(_pil, _name)
        except Exception:
            pass

# Import the Image submodule and make it available as `Image`
try:
    _image_mod = importlib.import_module('pil.Image')
    globals()['Image'] = _image_mod
except Exception:
    if 'Image' not in globals() and hasattr(_pil, 'Image'):
        globals()['Image'] = getattr(_pil, 'Image')

__all__ = [n for n in globals().keys() if not n.startswith('_')]
