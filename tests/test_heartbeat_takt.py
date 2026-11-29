"""Heartbeat nach einem Fehlschlag nicht in jeder Schleifenrunde wiederholen."""

import unittest

from spooly_bridge.__main__ import HEARTBEAT_PAUSE_ABGELEHNT, HEARTBEAT_PAUSE_FEHLER, _heartbeat_takt

INTERVALL = 240


def naechster_versuch(letzter):
    return letzter + INTERVALL


class TestHeartbeatTakt(unittest.TestCase):
    def test_erfolg_wartet_das_intervall(self):
        self.assertEqual(naechster_versuch(_heartbeat_takt(1000, True, 200, INTERVALL)), 1240)

    def test_abgelehnter_key_wartet_eine_halbe_stunde(self):
        self.assertEqual(naechster_versuch(_heartbeat_takt(1000, False, 401, INTERVALL)), 1000 + HEARTBEAT_PAUSE_ABGELEHNT)

    def test_sonstiger_fehler_wartet_eine_minute(self):
        for status in (None, 429, 500):
            self.assertEqual(naechster_versuch(_heartbeat_takt(1000, False, status, INTERVALL)), 1000 + HEARTBEAT_PAUSE_FEHLER)

    def test_nie_schon_in_der_naechsten_runde(self):
        # vorher blieb der Takt stehen, mit falschem Key ging jede Sekunde ein Heartbeat raus
        for status in (None, 401, 500):
            letzter = _heartbeat_takt(1000, False, status, INTERVALL)
            self.assertLess(1001 - letzter, INTERVALL)


if __name__ == "__main__":
    unittest.main()
