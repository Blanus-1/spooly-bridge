"""Tests fuer die Drucker-ID, die Spooly im Heartbeat vergibt (mehrere Bridges je Konto)."""

import logging
import os
import tempfile
import unittest
from unittest import mock

from spooly_bridge.__main__ import _sende_heartbeat
from spooly_bridge.config import BridgeConfig, lade_config, speichere_config
from spooly_bridge.uploader import SpoolyUploader

LOG = logging.getLogger("test")


class FakePoller:
    basis_url = "http://localhost:7125"

    def drucker_info(self):
        return {"hostname": "lava"}

    def erreichbarkeit(self):
        return True, "ready"


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.pfad = os.path.join(tempfile.mkdtemp(), ".spooly-bridge.json")

    def test_standard_ist_none(self):
        speichere_config(BridgeConfig(api_key="K"), self.pfad)
        self.assertIsNone(lade_config(self.pfad).printer_id)

    def test_wird_gespeichert_und_gelesen(self):
        speichere_config(BridgeConfig(api_key="K", printer_id="abc123"), self.pfad)
        self.assertEqual(lade_config(self.pfad).printer_id, "abc123")


class TestHeartbeatMerkt(unittest.TestCase):
    def setUp(self):
        self.pfad = os.path.join(tempfile.mkdtemp(), ".spooly-bridge.json")
        speichere_config(BridgeConfig(api_key="K"), self.pfad)
        self.uploader = SpoolyUploader("https://spooly.eu/api", "K")

    def _heartbeat(self, antwort):
        with mock.patch.object(SpoolyUploader, "_post", return_value=antwort), \
                mock.patch("spooly_bridge.__main__._lan_ip", return_value="192.168.1.50"), \
                mock.patch("spooly_bridge.__main__._ssh_server_info_einmal", return_value=None), \
                mock.patch("spooly_bridge.__main__._install_metadaten_ermitteln", return_value={}):
            return _sende_heartbeat(FakePoller(), self.uploader, LOG, self.pfad)

    def test_id_aus_antwort_wird_uebernommen_und_gespeichert(self):
        self.assertTrue(self._heartbeat({"success": True, "printer_id": "p-42"}))
        self.assertEqual(self.uploader.drucker_id, "p-42")
        self.assertEqual(lade_config(self.pfad).printer_id, "p-42")

    def test_alter_server_ohne_feld_aendert_nichts(self):
        self.uploader.drucker_id = "p-1"
        speichere_config(BridgeConfig(api_key="K", printer_id="p-1"), self.pfad)
        self._heartbeat({"success": True})
        self.assertEqual(self.uploader.drucker_id, "p-1")
        self.assertEqual(lade_config(self.pfad).printer_id, "p-1")

    def test_leere_oder_falsche_id_wird_ignoriert(self):
        for wert in ("", None, 7):
            self._heartbeat({"success": True, "printer_id": wert})
        self.assertIsNone(self.uploader.drucker_id)
        self.assertIsNone(lade_config(self.pfad).printer_id)

    def test_gleiche_id_schreibt_die_config_nicht_neu(self):
        self.uploader.drucker_id = "p-1"
        with mock.patch("spooly_bridge.__main__.speichere_config") as speichern:
            self._heartbeat({"success": True, "printer_id": "p-1"})
        speichern.assert_not_called()

    def test_neue_id_ersetzt_die_alte(self):
        self.uploader.drucker_id = "p-1"
        self._heartbeat({"success": True, "printer_id": "p-2"})
        self.assertEqual(self.uploader.drucker_id, "p-2")
        self.assertEqual(lade_config(self.pfad).printer_id, "p-2")


class TestPayloads(unittest.TestCase):
    def setUp(self):
        self.uploader = SpoolyUploader("https://spooly.eu/api", "K")

    def _payload(self, aufruf):
        with mock.patch.object(SpoolyUploader, "_post", return_value={"success": True}) as post:
            aufruf()
        return post.call_args[0][1]

    def test_heartbeat_jobs_und_live_schicken_gemerkte_id(self):
        self.uploader.drucker_id = "p-42"
        for aufruf in (
            lambda: self.uploader.heartbeat(),
            lambda: self.uploader.jobs_senden([{"job_id": "1"}]),
            lambda: self.uploader.live_senden({"print_stats": {}}),
        ):
            self.assertEqual(self._payload(aufruf)["printer_id"], "p-42")

    def test_ohne_gemerkte_id_bleibt_es_none(self):
        self.assertIsNone(self._payload(lambda: self.uploader.heartbeat())["printer_id"])

    def test_ausdrueckliches_argument_gewinnt(self):
        self.uploader.drucker_id = "p-42"
        payload = self._payload(lambda: self.uploader.live_senden({}, drucker_id="x"))
        self.assertEqual(payload["printer_id"], "x")


if __name__ == "__main__":
    unittest.main()
