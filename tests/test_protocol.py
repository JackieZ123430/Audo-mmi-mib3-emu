"""Executable examples for the README. All traffic stays inside the test process or on loopback."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from mmi_link.cluster import Cluster
from mmi_link.someip import (
    CLIENT, ERROR, EVENT, GET, HEADER, Link, NOTIFY, RESPONSE, SET_PROFILE, STATE,
    advance, message, pack, receive, unpack,
)


class WireExamples(unittest.IsolatedAsyncioTestCase):
    def test_readme_vectors(self):
        payload = pack(0x1234, dict(paired=True, on=True, ignition=True, engine=True,
                       mode=3, layout=1, power=1, pos=2, gear=4, speed=72.5,
                       rpm=2320, air=-2.5, range=512))
        self.assertEqual((HEADER.size, STATE.size), (16, 18))
        self.assertEqual((unpack(payload)["speed"], unpack(payload)["air"]), (72.5, -2.5))
        vectors = [
            (message(SET_PROFILE, 42, b"\x03"), "6d 33 00 02 00 00 00 09 41 01 00 2a 01 01 00 00 03"),
            (message(SET_PROFILE, 42, b"\x03", RESPONSE), "6d 33 00 02 00 00 00 09 41 01 00 2a 01 01 80 00 03"),
            (message(SET_PROFILE, 42, b"", ERROR, 4), "6d 33 00 02 00 00 00 08 41 01 00 2a 01 01 81 04"),
            (payload, "00 00 12 34 0f 03 01 01 02 04 02 d5 09 10 ff fb 02 00"),
        ]
        for raw, expected in vectors:
            self.assertEqual(raw.hex(" "), expected)
        for name in ("README.md", "README.en.md"):
            doc = (Path(__file__).resolve().parents[1] / name).read_text("utf8")
            for _, expected in vectors:
                self.assertIn(expected, doc, name)
        self.assertEqual(advance(65535), 1)
        self.assertEqual(HEADER.unpack(message(GET, 1))[3], CLIENT)

    async def test_split_tcp_reads_and_multiple_messages(self):
        reader = asyncio.StreamReader()
        state = pack(4, {"speed": 52.3, "received": {"speed": 51.9, "gear": -1}})
        event = message(EVENT, 7, state, NOTIFY)
        follow = message(GET, 8)
        self.assertEqual(HEADER.unpack(event[:16])[3], 0)
        task = asyncio.create_task(receive(reader))
        for chunk in (event[:5], event[5:16], event[16:-1]):
            reader.feed_data(chunk)
            await asyncio.sleep(0)
            self.assertFalse(task.done())
        reader.feed_data(event[-1:] + follow)
        result = await task
        self.assertEqual(result[-1], event)
        decoded = unpack(result[4])
        self.assertEqual((decoded["speed"], decoded["gear"], decoded["readback"]), (51.9, -1, True))
        self.assertEqual((await receive(reader))[-1], follow)

    async def test_malformed_or_truncated_input(self):
        good = message(GET, 1)
        for field, invalid in [(0, 1), (2, 7), (2, 257), (3, 0), (4, 0), (5, 2), (6, 2)]:
            with self.subTest(field=field, value=invalid):
                fields = list(HEADER.unpack(good))
                fields[field] = invalid
                reader = asyncio.StreamReader()
                reader.feed_data(HEADER.pack(*fields))
                reader.feed_eof()
                with self.assertRaises(ValueError):
                    await receive(reader)
        reader = asyncio.StreamReader()
        reader.feed_data(message(SET_PROFILE, 1, b"\x03")[:-1])
        reader.feed_eof()
        with self.assertRaises(asyncio.IncompleteReadError):
            await receive(reader)

    async def test_loopback_round_trip(self):
        state = dict(mode=2, on=True, paired=True)
        async def apply(mode):
            if mode != 3:
                return False
            state["mode"] = mode
            link.publish()
            return True
        with TemporaryDirectory() as d:
            link = Link(lambda: state.copy(), apply, Path(d), lambda *_: None)
            await link.start()
            try:
                async with asyncio.timeout(5):
                    while not link.connected:
                        await asyncio.sleep(0.01)
                self.assertEqual(link.client.get_extra_info("ssl_object").version(), "TLSv1.3")
                self.assertTrue(await link.drive(3))
                self.assertEqual(link.state["mode"], 3)
                self.assertFalse(await link.drive(2))
                self.assertEqual((link.sends, link.replies, len(link.pending)), (2, 2, 0))
                self.assertEqual(list(Path(d).iterdir()), [])
            finally:
                await link.stop()

    async def test_profile_requires_later_matching_state(self):
        with TemporaryDirectory() as d:
            cluster = Cluster(Path(d), lambda *_: None)
            cluster.guard = asyncio.Lock()
            cluster.state = lambda: {"on": True, "mode": cluster.current}
            cluster.current = 3
            cluster.conn = AsyncMock()
            def update():
                cluster.received += 1
            with patch("mmi_link.cluster.asyncio.sleep", new=AsyncMock()):
                # An already matching value is insufficient without a fresh update.
                self.assertFalse(await cluster.set_profile(3))
                cluster.conn.send_json.side_effect = lambda _: update()
                self.assertFalse(await cluster.set_profile(2))
                self.assertTrue(await cluster.set_profile(3))
            self.assertEqual((cluster.confirmed, cluster.failed), (1, 2))


if __name__ == "__main__":
    unittest.main()
