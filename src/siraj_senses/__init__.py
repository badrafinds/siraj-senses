"""Siraj Senses: eyes, ears, mouth, fusion brain for AI agents."""
__version__="0.7.0"
from .events import SenseEvent, Modality
from .fusion import fuse
from .journal import EventJournal
from .tools import tool_schemas, dispatch
from .streaming import StreamingVad, SpeechSegment, listen_stream
from .voices import discover_voices, inspect_voice, check_voice, LicenseError
__all__=["SenseEvent","Modality","fuse","EventJournal","tool_schemas","dispatch","discover_voices","inspect_voice","check_voice","LicenseError","StreamingVad","SpeechSegment","listen_stream","__version__"]
