# verushash

The `verushash` Python module ElectrumX imports, replacing VerusCoin/verushashpy, which has no
VerusHash 2.3 (solution version 9, Verus v1.3 from December 4, 2026 19:00 UTC).

`src/` is `native/verushash` of [verus-datum-cli](https://github.com/dwarner5522/verus-datum-cli) at commit `6b1be2c`
without its Node.js binding: the VerusHash sources of VerusCoin/verushash-node at `93d6775bd28b`,
which match the Verus daemon v1.3.0, built for the portable code path only. `module.cpp` exposes
the functions under verushashpy's names: `verushash`, `verushash_v2`, `verushash_v2b`,
`verushash_v2b1`, `verushash_v2b2` and `verushash_v2b3`. As in verushashpy, `verushash_v2b2` is the
block hash exactly as the daemon v1.3.0 computes it (`verushash_block` in `src/verushash_core.cpp`,
from `CBlockHeader::GetVerusV2Hash`): VerusHash 2.2, or 2.3 from solution version 9, after clearing
merge mining data that a PBaaS header in the solution vouches for.
