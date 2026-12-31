"""Share-check a whole folder before you send it.

People share folders, not files. share_check_tree walks the tree,
magic-sniffs every file, names symlinks instead of following them,
includes hidden files (sharing a folder shares them too), and
truncation at max_files escalates -- an unscanned remainder never
leaves a folder "clean".

Run: PYTHONPATH=src python3 examples/120_share_check_tree.py
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses import share_check_tree

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000a49444154789c63000100000500010d0a2db400000000"
    "49454e44ae426082")

with tempfile.TemporaryDirectory() as root:
    open(os.path.join(root, "photo.png"), "wb").write(PNG)
    open(os.path.join(root, "notes.txt"), "w").write("hello\n")
    os.symlink("/etc/hosts", os.path.join(root, "hosts-link"))
    out = share_check_tree(root)
    print("folder verdict:", out["verdict"])
    print("summary:", out["summary"])
    for f in out["files"]:
        print(f"  {f['verdict']:24} {f['path']}  {f['reasons']}")
