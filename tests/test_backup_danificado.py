"""Backups that are damaged inside, and what a preparation that died halfway leaves behind."""

import json
import os
import time
import unittest
import zipfile
from pathlib import Path

from tests.test_backup import BackupCase
from vulcan_celox.core.backup import MANIFEST, STAGING_PREFIX, BackupError, open_data_folder, prepare_restore, sweep_stale_staging
from vulcan_celox.core.backup_inspect import inspect_backup


def damaged_zip(path, how="deflate"):
    """A zip with a valid manifest and a damaged tasks.json: "deflate" breaks the compressed stream (zlib.error),
    "method" declares a compression method zipfile does not know (NotImplementedError)."""
    path = Path(path)
    kind = zipfile.ZIP_DEFLATED if how == "deflate" else zipfile.ZIP_STORED
    with zipfile.ZipFile(path, "w", kind) as archive:
        archive.writestr(MANIFEST, json.dumps({"format": 1}))
        archive.writestr("tasks.json", json.dumps({"tarefas": ["abc"] * 4000}))
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo("tasks.json")
    raw = bytearray(path.read_bytes())
    if how == "deflate":
        start = info.header_offset + 30 + len(info.filename) + len(info.extra)
        raw[start:start + info.compress_size // 2] = b"\xff" * (info.compress_size // 2)
    else:
        unknown = (99).to_bytes(2, "little")
        raw[info.header_offset + 8:info.header_offset + 10] = unknown  # local header
        at = raw.find(b"PK\x01\x02")
        while at >= 0:  # and the central directory, which is what zipfile reads
            name_len = int.from_bytes(raw[at + 28:at + 30], "little")
            if raw[at + 46:at + 46 + name_len] == b"tasks.json":
                raw[at + 10:at + 12] = unknown
            at = raw.find(b"PK\x01\x02", at + 4)
    path.write_bytes(bytes(raw))
    return path


class MembroDanificadoTest(BackupCase):
    def test_restaurar_recusa_sem_deixar_sobra(self):
        for how in ("deflate", "method"):
            with self.subTest(how=how):
                with self.assertRaises(BackupError):
                    prepare_restore(damaged_zip(self.tmp / f"{how}.zip", how), self.data)
                self.assertEqual(sorted(p.name for p in self.data.iterdir()), ["sessoes", "tasks.json"])
                self.assertIn('"tarefa": 1', (self.data / "tasks.json").read_text(encoding="utf-8"))

    def test_conferir_e_erro_e_nao_excecao(self):
        for how in ("deflate", "method"):
            with self.subTest(how=how):
                info = inspect_backup(damaged_zip(self.tmp / f"{how}.zip", how), self.data, "1.2.1")
                self.assertFalse(info["ok"])
                self.assertEqual(info["warnings"][0]["level"], "error")


class SobraDePreparacaoTest(BackupCase):
    def test_sobra_antiga_some_ao_abrir(self):
        old = self.data / f"{STAGING_PREFIX}velha"
        (old / "sessoes").mkdir(parents=True)
        (old / "sessoes" / "x.md").write_text("meio extraído", encoding="utf-8")
        recent = self.data / f"{STAGING_PREFIX}agora"
        recent.mkdir()
        os.utime(old, (time.time() - 7200, time.time() - 7200))
        lock, error = open_data_folder(self.data)
        self.addCleanup(lock.release)
        self.assertIsNone(error)
        self.assertFalse(old.exists())
        self.assertTrue(recent.is_dir(), "a preparação recente pode ser de outra instância")
        self.assertIn('"tarefa": 1', (self.data / "tasks.json").read_text(encoding="utf-8"))

    @unittest.skipIf(os.name == "nt", "links simbólicos exigem privilégio no Windows")
    def test_varredura_nao_segue_link_nem_toca_em_outros_nomes(self):
        outside = self.tmp / "fora"
        outside.mkdir()
        (outside / "importante.txt").write_text("x", encoding="utf-8")
        os.symlink(outside, self.data / f"{STAGING_PREFIX}link")
        self.assertEqual(sweep_stale_staging(self.data, older_than=-1), [])
        self.assertTrue((outside / "importante.txt").is_file())
        self.assertTrue((self.data / "sessoes" / "global" / "a.md").is_file())


if __name__ == "__main__":
    unittest.main()
