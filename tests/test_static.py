import unittest
from tests.helpers import SUITE  # noqa: F401
from glamaudit.static import scan_source, scan_bytecode, strip_comments_and_strings

RISKY = '''
pragma solidity ^0.8.0;
contract Child {}
contract Bad {
    mapping(address => uint256) public bal; // mapping in a comment: transfer(
    uint256[] public list;
    function pay(address payable to) external { to.transfer(1 ether); }
    function poke(address t) external { (bool ok,) = t.call{gas: 50000}(""); require(ok); }
    function spawn() external returns (address) { return address(new Child()); }
    function grow(uint256 x) external { list.push(x); }
    function loop() external { while (gasleft() > 30000) { } }
    function big(bytes calldata data) external {}
    string constant S = "a.send(1) inside a string";
    function mem() external pure returns (bytes memory b) { b = new bytes(32); }
}
'''


class StaticTests(unittest.TestCase):
    def setUp(self):
        self.ids = {f["id"]: f for f in scan_source(RISKY)}

    def test_flags(self):
        for rid in ("fixed-stipend", "hardcoded-gas", "create", "storage-growth", "gasleft-threshold", "calldata-heavy"):
            self.assertIn(rid, self.ids, rid)

    def test_line_numbers_survive_comment_stripping(self):
        self.assertEqual(self.ids["fixed-stipend"]["hits"][0]["line"], 7)

    def test_strings_and_comments_ignored(self):
        # only the real transfer on line 7 counts; the comment and string mentions do not
        self.assertEqual(self.ids["fixed-stipend"]["count"], 1)

    def test_new_bytes_is_not_create(self):
        self.assertEqual(self.ids["create"]["count"], 1)

    def test_sorted_by_severity(self):
        sev = [f["severity"] for f in scan_source(RISKY)]
        order = {"high": 0, "medium": 1, "low": 2, "info": 3}
        self.assertEqual(sev, sorted(sev, key=order.get))

    def test_clean_contract(self):
        self.assertEqual(scan_source("contract A { function f(uint x) external pure returns (uint) { return x + 1; } }"), [])

    def test_strip_keeps_length(self):
        self.assertEqual(len(strip_comments_and_strings(RISKY)), len(RISKY))

    def test_bytecode_opcodes(self):
        # PUSH2 0x08fc, PUSH1 0, CALL ; SSTORE ; CREATE ; CREATE2 ; PUSH1 0x55 (data, not SSTORE)
        r = scan_bytecode("0x6108fc6000f1" + "55" + "f0" + "f5" + "6055")
        s = r["stats"]
        self.assertEqual((s["stipendCalls"], s["sstore"], s["create"], s["create2"]), (1, 1, 1, 1))
        self.assertEqual({f["id"] for f in r["flags"]}, {"bc-stipend", "bc-create", "bc-sstore"})

    def test_empty_bytecode(self):
        self.assertEqual(scan_bytecode("0x")["stats"]["sizeBytes"], 0)


if __name__ == "__main__":
    unittest.main()
