import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from order_resolution_langgraph.checkpoints import (
    POSTGRES_SCOPE,
    CheckpointDatabase,
    open_checkpoint_saver,
)


class CheckpointDatabaseTest(unittest.IsolatedAsyncioTestCase):
    async def test_each_connection_uses_a_fresh_token_and_verifies_tls(self):
        with tempfile.TemporaryDirectory() as directory:
            ca = Path(directory) / "ca.pem"
            ca.write_text("test-only")
            settings = CheckpointDatabase("database.example.test", "checkpoint", "identity", str(ca))
            credential = MagicMock()
            credential.__aenter__ = AsyncMock(return_value=credential)
            credential.__aexit__ = AsyncMock(return_value=False)
            credential.get_token = AsyncMock(
                side_effect=[SimpleNamespace(token="first"), SimpleNamespace(token="second")]
            )
            connection = MagicMock()
            connection.__aenter__ = AsyncMock(return_value=connection)
            connection.__aexit__ = AsyncMock(return_value=False)
            connect = AsyncMock(return_value=connection)
            with (
                patch("order_resolution_langgraph.checkpoints.ManagedIdentityCredential", return_value=credential),
                patch("order_resolution_langgraph.checkpoints.AsyncConnection.connect", connect),
            ):
                async with open_checkpoint_saver(settings) as saver:
                    self.assertIs(saver.conn, connection)
                async with open_checkpoint_saver(settings):
                    pass
            self.assertEqual(credential.get_token.await_count, 2)
            credential.get_token.assert_awaited_with(POSTGRES_SCOPE)
            self.assertEqual([call.kwargs["password"] for call in connect.await_args_list], ["first", "second"])
            for call in connect.await_args_list:
                self.assertEqual(call.kwargs["sslmode"], "verify-full")
                self.assertEqual(call.kwargs["sslrootcert"], str(ca))
                self.assertEqual(call.kwargs["host"], "database.example.test")
                self.assertTrue(call.kwargs["autocommit"])
                self.assertEqual(call.kwargs["prepare_threshold"], 0)

    def test_rejects_unverified_or_invalid_connection_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            ca = Path(directory) / "ca.pem"
            ca.write_text("test-only")
            for host in ("localhost", "https://database.example.test", "bad host.example"):
                with self.subTest(host=host), self.assertRaises(ValueError):
                    CheckpointDatabase(host, "checkpoint", "identity", str(ca))
            with self.assertRaises(ValueError):
                CheckpointDatabase("database.example.test", "checkpoint", "identity", "missing.pem")
            with self.assertRaises(ValueError):
                CheckpointDatabase("database.example.test", "checkpoint", "identity", str(ca), port=0)


if __name__ == "__main__":
    unittest.main()
