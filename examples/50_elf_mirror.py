"""ELF mirror: the binary names its builder.

DWARF debug sections embed /home/<username>/... source paths,
.comment names the exact compiler, .GCC.command.line can carry
the full build command, .gnu_debuglink + build-id join this
binary to its unstripped twin, DT_RPATH names builder library
dirs, Go buildinfo carries module versions + VCS revision.
elf_facts censuses builder identity presence-only (paths and
usernames never echoed); strip_elf_metadata blanks comment/
debug/symtab/build-id/debuglink in place and proves the
executable sections identical. ET_CORE memory dumps refused.
Zero dependencies:  python3 examples/50_elf_mirror.py
"""
import pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tests"))
from siraj_senses import elf_facts, strip_elf_metadata
from test_elf_container import build

with tempfile.TemporaryDirectory() as d:
    p = f"{d}/prog"
    pathlib.Path(p).write_bytes(build(overlay=b"OVERLAY!"))
    f = elf_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    print("home-path hits in debug:",
          f["metadata_census"]["home_path_hits_in_debug"],
          "(username never echoed)")
    r = strip_elf_metadata(p, f"{d}/clean")
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']} "
          f"dropped={r['properties_dropped']}")
    print("kept + warned:", r["warnings"][0])
