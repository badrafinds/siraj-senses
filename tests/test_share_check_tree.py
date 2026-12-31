import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses.sharecheck import share_check_tree
from siraj_senses import dispatch

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000a49444154789c63000100000500010d0a2db400000000"
    "49454e44ae426082")

class Tree(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.root = self.d.name
    def tearDown(self):
        self.d.cleanup()
    def write(self, rel, data):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def test_clean_tree_one_verdict(self):
        self.write("a.png", PNG)
        self.write("sub/b.png", PNG)
        out = share_check_tree(self.root)
        self.assertEqual(out["files_scanned"], 2)
        self.assertIn(out["verdict"],
                      ("clean_to_share", "share_with_note"))
        self.assertFalse(out["truncated"])
        self.assertEqual([f["path"] for f in out["files"]],
                         ["a.png", os.path.join("sub", "b.png")])

    def test_unknown_file_escalates_folder(self):
        self.write("a.png", PNG)
        self.write("mystery.bin", b"\x00\x01\x02\x03" * 8)
        out = share_check_tree(self.root)
        self.assertEqual(out["verdict"], "unknown_inspect_first")
        self.assertEqual(out["summary"]["unknown_inspect_first"], 1)

    def test_lying_extension_escalates_folder(self):
        self.write("photo.jpg", b"\x7fELF" + b"\x00" * 60)
        out = share_check_tree(self.root)
        self.assertIn(out["verdict"],
                      ("inspect_before_sharing",
                       "unknown_inspect_first",
                       "do_not_share_as_is"))
        self.assertNotEqual(out["verdict"], "clean_to_share")

    def test_symlink_named_never_followed(self):
        outside = self.write("outside.txt", b"secret-ish text\n")
        os.symlink(outside, os.path.join(self.root, "link.txt"))
        out = share_check_tree(self.root)
        link = [f for f in out["files"] if f["path"] == "link.txt"][0]
        self.assertEqual(link["reasons"], ["symlink_not_followed"])
        self.assertEqual(link["verdict"], "inspect_before_sharing")

    def test_hidden_file_included_and_named(self):
        self.write(".hidden.png", PNG)
        out = share_check_tree(self.root)
        self.assertEqual(out["files_scanned"], 1)
        self.assertIn("hidden_path_shared_too",
                      out["files"][0]["reasons"])

    def test_truncation_never_clean(self):
        for i in range(5):
            self.write(f"f{i}.png", PNG)
        out = share_check_tree(self.root, max_files=2)
        self.assertTrue(out["truncated"])
        self.assertEqual(out["files_scanned"], 2)
        self.assertEqual(out["verdict"], "inspect_before_sharing")
        self.assertIn("scan_truncated_at_max_files", out["reasons"])

    def test_symlink_dirs_count_toward_cap(self):
        # Symlinked-dir entries must respect max_files too, or a
        # folder of links blows past the cap unscanned-truncated.
        target = self.write("real/a.png", PNG)
        for i in range(4):
            os.symlink(os.path.join(self.root, "real"),
                       os.path.join(self.root, f"link{i}"))
        out = share_check_tree(self.root, max_files=2)
        self.assertLessEqual(out["files_scanned"], 2)
        self.assertTrue(out["truncated"])
        self.assertEqual(out["verdict"], "inspect_before_sharing")

    def test_empty_directory_is_note_not_clean(self):
        out = share_check_tree(self.root)
        self.assertEqual(out["verdict"], "share_with_note")
        self.assertEqual(out["reasons"], ["empty_directory"])

    def test_bad_root_and_cap_rejected(self):
        f = self.write("a.png", PNG)
        with self.assertRaises(NotADirectoryError):
            share_check_tree(f)
        with self.assertRaises(ValueError):
            share_check_tree(self.root, max_files=0)
        with self.assertRaises(ValueError):
            share_check_tree(self.root, max_files=True)

    def test_dispatch_recursive(self):
        self.write("a.png", PNG)
        out = dispatch("senses_share_check",
                       {"file_path": self.root, "recursive": True})
        self.assertEqual(out["files_scanned"], 1)
        bad = dispatch("senses_share_check",
                       {"file_path": os.path.join(self.root, "a.png"),
                        "recursive": True})
        self.assertEqual(bad["error"], "cannot_share_check_tree")

if __name__ == "__main__":
    unittest.main()
