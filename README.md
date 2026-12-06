# Ownership Record

A per-asset, pre-threat custody record. It asserts one sentence:

> proof of ownership of X, anchored at time T, corroborated by Y

The record is **evidence, not a lock**. It does not move coins, it does not change
consensus, and it does not authorise a spend. It exists so that a person can
show, years later and against a hostile counterparty, that they demonstrated
control of specific key material at a specific time, and that this happened
before a specific threat existed.

This repository holds the format, a reference implementation, and conformance
test vectors.

- `src/ownership_record.py` - reference implementation, no dependencies beyond the standard library
- `test_vectors.json` - conformance vectors; a second implementation must reproduce these byte for byte
- `PAPER.md` - the paper source
- `Ownership-Record-A-Pre-Threat-Custody-Record-for-Bearer-Assets.pdf` - the typeset paper
- `LICENSE` - Apache-2.0

## Terms

These words are used in fixed senses throughout this repository.

- **The threat.** A cryptographically relevant quantum computer: a machine able to
  derive a private key from a public key. The paper writes the time it arrives as
  `T_q`. No date is forecast for it.
- **Pre-threat.** Before the threat arrives, while the holder is still the only
  person who can produce the proof.
- **Holder.** The party asserting control of key material, who builds the record
  and keeps it private until it is needed.
- **Relying party.** Whoever later judges a revealed record: a court, an
  arbitrator, an exchange, an insolvency practitioner, an heir, a counterparty.
- **Corroborator.** A third party who attests to the binding, such as a
  custodian, an exchange, a notary or an auditor.
- **Commitment.** A 32-byte tagged hash. Two are distinguished. The *body
  commitment* covers the record with every signature blank, and is what each key
  signs. The *record commitment* covers the complete record including its
  signatures, and is the only value that is published.
- **Key-control proof.** A signature by a named key over a message binding that
  key, its chain and the body commitment to this record, so the signature cannot
  be moved onto a different record, key or chain.
- **Anchor.** Publishing the record commitment in an ordering nobody can rewrite.
  The *anchor receipt* is the evidence that it was included: the chain, the
  transaction id, the block height and the block hash. It is kept separately from
  the record.
- **Exposure.** A key is exposed when its public key is visible to the adversary.
  *At rest* means visible while the asset is unspent and nothing is pending; *on
  spend* means visible only while a transaction spends it.
- **Migratable and irreducible.** Exposed coins are *migratable* when a key that
  can still sign exists, so the holder can move them to a quantum-resistant
  output. They are *irreducible* when no such key exists in practice, because the
  coins are dormant, lost or Satoshi-era.
- **Evidentiary value.** How much weight a relying party can put on the record's
  assertion.
- **Fingerprint.** A short, human-comparable rendering of the record commitment.
- **Chain-agnostic.** The format names a chain on every asset reference and every
  key-control entry, instead of assuming one chain for the whole record.

## Why it was born

Crypto assets are bearer instruments. Whoever holds the key holds the asset, and
the chain has no concept of an owner. That is a feature until a threat arrives
that lets someone derive keys they never held.

That threat is not hypothetical any more, only unscheduled. Google's Quantum AI
group estimates that the 256-bit elliptic curve discrete logarithm problem over
secp256k1 can be solved with 1,200 logical qubits and 90 million Toffoli gates,
or 1,450 logical qubits and 70 million Toffoli gates, and that on superconducting
hardware those circuits run in minutes on fewer than half a million physical
qubits, which would allow an attack inside Bitcoin's average block time
([Google Quantum AI](https://quantumai.google/static/site-assets/downloads/cryptocurrency-whitepaper.pdf)).
NIST now deprecates quantum-vulnerable public-key cryptography after 2030 and
disallows it after 2035, with ECDSA deprecated after 2030
([NIST IR 8547](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf)).

The consequence for a holder is specific. A quantum attacker does not decrypt
anything; they derive a private key from a public key and then sign. If your
public key is already on chain, the attack needs no action from you. Estimates
of how much Bitcoin is exposed range from roughly 30 percent of supply
([arXiv:2606.14484](https://arxiv.org/html/2606.14484)) to roughly 36 percent
([ChainQuery](https://chainquery.com/reports/quantum-exposure)), and the
disagreement is about how pay-to-public-key (P2PK) outputs are counted. On
Solana the exposure is
total rather than partial, because every address is an Ed25519 public key and
nothing is hidden behind a hash
([arXiv:2608.22924](https://arxiv.org/html/2608.22924)).

Every proposed answer so far has a cost. Migrating keys means moving coins, which
reveals which coins you hold and when. Freezing unmigrated coins confiscates the
property of people who lost their keys. A claims pool cannot tell a real owner
from a thief who derived the key. Each of those was considered and rejected while
this design was formed.

The design that survived is the one that asks for the least: do not move anything.
Prove, quietly and in advance, that you had the key.

## What it is for

The record is built **before** the threat, while the holder is still the only
person who can produce the proof. It is published only as a 32-byte commitment.
The contents stay private until a dispute, at which point the holder reveals the
record and anyone can check that it hashes to the commitment that was anchored
years earlier.

Because nothing is revealed until it is needed, and because nothing is moved,
the record is compatible with every other mitigation. It does not compete with
key migration, it does not depend on a soft fork, and it does not require anyone
to adopt it. It is also useful for the disputes that actually happen and have
nothing to do with quantum computing: inheritance, divorce, bankruptcy, and
custodian insolvency.

## How it works

1. **Build the record.** Name the assets, name the keys that control them, and
   record who can corroborate the binding. Include a fresh 256-bit nonce.
2. **Bind the signatures.** Signatures cannot live inside the thing they sign, so
   binding happens in two phases. The record is built with every signature
   blank; `body_commitment()` hashes that signature-free body; each key signs a
   `signing_message()` that contains the body commitment, its chain, and its own
   key. A signature therefore cannot be transplanted onto a different record.
3. **Anchor the commitment.** `commitment()` is 32 bytes. Publish those 32 bytes
   in whatever medium you trust for ordering: a Bitcoin data-carrier output, which
   is an output whose script carries data rather than a spending condition, an
   OpenTimestamps batch, an RFC 3161 timestamp authority, a newspaper.
4. **Keep the record private.** Store it wherever you store a will.
5. **Reveal on dispute.** Show the record and the anchor receipt. The verifier
   blanks the signatures, recomputes the body commitment, rebuilds each signing
   message, checks the signatures, recomputes the commitment, and checks it
   against the anchor.

The anchor medium is deliberately **not** in the record. The anchor commits to
the record, so a locator inside the record would be circular. The anchor receipt,
including the block height, is kept separately.

## The record

| Field | Meaning |
| --- | --- |
| `v` | Format version. Currently `1`. |
| `claim` | The sentence being asserted, in words. |
| `nonce` | 32 bytes of fresh entropy, hex encoded. Mandatory. |
| `subject.kind` | Always `assets`. |
| `subject.refs[]` | `{chain, id}` for each asset. Chain-agnostic; one record may cover several chains. |
| `key_control[]` | `{chain, key, alg, scheme, msg, sig}`. One entry per key that must be shown to control an asset. |
| `corroboration[]` | Optional. Third parties who attest to the binding. |
| `custody` | Optional. How the keys are held. |
| `reachability` | Optional. Who can reach the record if the holder cannot. |
| `created` | RFC 3339 timestamp. |
| `renew_by` | RFC 3339 timestamp. The renewal deadline. |
| `supersedes` | The commitment of the record this one replaces, or `null`. |

The nonce is not decoration. Without it, the commitment is a deterministic
function of a structured, low-entropy record, and an adversary can generate
candidate records and test them against the published commitment until one
matches. That attack is the reason salted commitments exist in the first place
([TLS-N, NDSS 2018](https://www.ndss-symposium.org/wp-content/uploads/2018/02/ndss2018_09-4_Ritzdorf_paper.pdf)).

## What it proves, and what it does not

It proves that a specific key signed a specific body at or before a specific
block, that the body names specific assets, and that the ordering is public and
unchangeable.

It does not prove legal title. It does not create priority against a purchaser
who takes control. It does not prove the holder is the person named in the
record; that is what `corroboration` is for. It does not prove the key was not
stolen before the record was made. And it does not prove anything about a key
the record does not name.

## Advantages

The record costs one 32-byte commitment, which can be batched with other people's
commitments into a single transaction. It reveals nothing until it is used. It
requires no protocol change, no soft fork, and no cooperation from anyone. It
works on any chain that has a key and a signature, which is why the format
carries an explicit `chain` on every reference and every key-control entry. And
its evidentiary value does not depend on the signature scheme surviving, because
the anchored commitment is what carries the ordering.

## Disadvantages

The signature inside the record is exactly the thing a quantum computer breaks,
so its value decays to zero precisely when the record is most needed. Only the
anchor survives. A record anchored once has a finite life tied to the collision
resistance of the hash, which is what `renew_by` is for. Six confirmations on
Bitcoin is a cost barrier rather than finality, and reorganisations of 53 and 24
blocks have occurred
([Bitcoin Stack Exchange](https://bitcoin.stackexchange.com/questions/92974/what-is-the-length-of-largest-known-reorganization-in-bitcoin)).
A Bitcoin-anchored timestamp is not a qualified timestamp under eIDAS, so it gets
no presumption of accuracy
([eIDAS Article 41](https://www.legislation.gov.uk/eur/2014/910/article/41/2014-07-23?view=plain+extent)).
The cost is paid now for a benefit that may never arrive. And a record that must
be revealed to be useful can be compelled, which is why there is no registry.

## Quick start

```bash
# run the self-tests
python3 src/ownership_record.py

# generate a fresh nonce
python3 src/ownership_record.py --new-nonce

# emit the conformance vectors
python3 src/ownership_record.py --emit-vectors > test_vectors.json

# build a retrieval payload for a commitment
python3 src/ownership_record.py --qr <commitment-hex> 'https://example.invalid/r/abc'

# verify a revealed record against the commitment that was anchored
python3 src/ownership_record.py --verify record.json <anchored-commitment-hex>
```

The retrieval payload is `ownrec://v1?c=<commitment-hex>&l=<percent-encoded locator>`.
It carries the commitment and, optionally, a locator. It never carries the record.
A QR code is public and passively scannable, so the assets, the custody
arrangement and the successor must never appear in it. Treat the locator as
untrusted, because a QR code can be replaced.

## Conformance

Convergence on this format is meant to come from a version number, a precise
description, and test vectors that any implementation must reproduce, rather than
from ownership of a name. `test_vectors.json` carries, for each record, the
canonical bytes, the record commitment, the body commitment, the signing message,
the anchor payload, the fingerprint and the retrieval payload, plus a two-record
supersession chain.

An implementation is conformant if it reproduces every value in that file from
the record alone.

## Related work

This format is not the first salted, timestamped, private key-control commitment,
and the closest prior art is recent: Dan Robinson's PACTs
([Paradigm](https://www.paradigm.xyz/writing/pacts-protecting-your-bitcoin-from-a-quantum-sunset))
use a 256-bit salt, a BIP-322 proof of control, and an OpenTimestamps anchor, kept
private until needed. The difference is purpose and scope: PACTs are a Bitcoin
consensus-layer rescue path that requires a soft fork and a STARK verifier, while
an Ownership Record is an off-chain evidentiary artefact that requires neither,
and that generalises across chains. The ordering rule underneath both is older
still, appearing in commit-then-reveal proposals and in Tadge Dryja's Fawkescoin
variant, as noted on the
[Bitcoin development list](https://www.learnbitcoin.com/archive/t/2026/pacts-as-landmines-plantable-today-and-an-alternative-to-a-freeze).
The key-control primitive itself is standardised in
[BIP-322](https://bitcoin.org/bip/322/), whose full variant already includes a
proof-of-funds form.

## Licence

Code: Apache-2.0. Prose: CC BY 4.0.
