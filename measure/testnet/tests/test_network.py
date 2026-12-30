"""Live checks against a running glamsterdam-testnet (skipped when it isn't running)."""
import json
import subprocess
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

NET = Path(__file__).resolve().parent.parent / "network"


def rpc(url, method, params=None):
    req = Request(url, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}).encode(),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=3) as r:
        return json.loads(r.read())["result"]


class LiveNetworkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (NET / "network.json").exists():
            raise unittest.SkipTest("network not set up")
        cls.meta = json.loads((NET / "network.json").read_text())
        try:
            rpc(cls.meta["rpc"][0], "web3_clientVersion")
        except OSError:
            raise unittest.SkipTest("network not running")

    def test_chain_id_and_peers(self):
        for url in self.meta["rpc"]:
            self.assertEqual(int(rpc(url, "eth_chainId"), 16), self.meta["chainId"])
            self.assertEqual(int(rpc(url, "net_peerCount"), 16), self.meta["nodes"] - 1)

    def test_nodes_agree_on_head(self):
        heads = [int(rpc(u, "eth_blockNumber"), 16) for u in self.meta["rpc"]]
        self.assertLessEqual(max(heads) - min(heads), 2)

    def test_amsterdam_scheduled(self):
        cfg = rpc(self.meta["rpc"][0], "eth_config")
        times = [int(str(p["activationTime"]), 0) if isinstance(p["activationTime"], str) else p["activationTime"]
                 for p in (cfg.get("current"), cfg.get("next"), cfg.get("last")) if p]
        self.assertIn(self.meta["amsterdamTime"], times)

    def test_post_fork_header_fields(self):
        blk = rpc(self.meta["rpc"][0], "eth_getBlockByNumber", ["latest", False])
        if int(blk["timestamp"], 16) >= self.meta["amsterdamTime"]:
            self.assertIn("blockAccessListHash", blk)
            self.assertIn("slotNumber", blk)

    def test_ports_bound_to_loopback_only(self):
        out = subprocess.run(["ss", "-ltnH"], capture_output=True, text=True).stdout
        ports = {str(18544 + i) for i in range(1, self.meta["nodes"] + 1)} | {str(30312 + i) for i in range(1, self.meta["nodes"] + 1)}
        for line in out.splitlines():
            local = line.split()[3]
            if local.rsplit(":", 1)[1] in ports:
                self.assertTrue(local.startswith(("127.0.0.1:", "[::ffff:127.0.0.1]:")), local)

    def test_host_allowlist(self):
        req = Request(self.meta["rpc"][0], data=b'{"jsonrpc":"2.0","id":1,"method":"web3_clientVersion","params":[]}',
                      headers={"Content-Type": "application/json", "Host": "evil.example"})
        with self.assertRaises(Exception):
            urlopen(req, timeout=3).read()


if __name__ == "__main__":
    unittest.main()
