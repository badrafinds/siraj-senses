"""Siraj Senses: eyes, ears, mouth, fusion brain for AI agents."""
__version__="0.1.0"
from .events import SenseEvent, Modality
from .fusion import fuse
__all__=["SenseEvent","Modality","fuse","__version__"]
