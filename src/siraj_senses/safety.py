"""Safety gates the upstreams do not provide."""
class ConsentError(PermissionError): pass
def require_voice_consent(speaker:str, consent_record:str|None):
    """Voice cloning is refused without an explicit consent record."""
    if not speaker or not consent_record:
        raise ConsentError("voice cloning requires speaker name + explicit consent record")
    return True
def require_localhost(host:str):
    if host not in ("127.0.0.1","localhost","::1"):
        raise ValueError(f"refusing non-localhost bind: {host} (put an authenticated proxy in front instead)")
    return host
def safe_member_path(base, member):
    """Reject tar/zip path traversal (piper g2pW lesson)."""
    import os
    target=os.path.realpath(os.path.join(base,member))
    if not target.startswith(os.path.realpath(base)+os.sep):
        raise ValueError(f"path traversal blocked: {member}")
    return target
