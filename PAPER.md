# Ownership Record: A Pre-Threat Custody Record for Bearer Assets

**Author:** Gerald Enrique Nelson Mc Kenzie
**Affiliation:** Tico Internet LLC
**DOI:** 10.5281/zenodo.24890982
**Licence:** CC BY 4.0
**Artefacts:** reference implementation and conformance vectors, Apache-2.0
**Repository:** https://github.com/lordxmen2k/ownership-record

## Abstract

A crypto asset is a bearer instrument: whoever holds the key holds the asset, and
the chain records no owner. A cryptographically relevant quantum computer does
not attack that property in the abstract. It derives a private key from a public
key and then signs, which converts an unknown holder into a plausible one. Every
proposed remedy so far moves something. Key migration moves coins and reveals
holdings. A sunset on legacy signatures freezes the property of people who lost
their keys. A claims pool cannot distinguish an owner from an attacker who
derived the key. This paper describes a record that moves nothing: a private,
salted statement that a named party controlled specific key material for
specific assets, reduced to a 32-byte commitment that is anchored in a public
ordering while the holder is still the only person who can produce it. The
record is evidence rather than a lock. It proves control at a time and an
ordering before a threat. It does not prove title, it does not create priority,
and it does not survive on its own signature, which is precisely the part a
quantum computer breaks. We give the format, a reference implementation, and
conformance test vectors, and we state plainly that the underlying mechanism is
not novel: the closest prior art is a 2026 proposal for a Bitcoin consensus-layer
rescue path. What is new here is the scope, the evidentiary purpose, and the
refusal to require a protocol change.

## 1. Introduction

### 1.1 The problem

Bitcoin, Ethereum and Solana all authenticate spending with elliptic curve
signatures. A public key that has been revealed on chain is a standing target:
Shor's algorithm recovers the private key, after which the attacker signs
whatever they like. This is not the "harvest now, decrypt later" pattern that
affects confidentiality. Nothing is decrypted. The attack produces a valid
signature for a key the attacker never held, and the chain cannot tell the
difference.

The exposure is large and unevenly distributed. One survey puts Bitcoin's
quantum-exposed supply at roughly 6.0 million BTC, about 30 percent, of which
about 2.3 million are irreducibly at risk because the coins are dormant, lost or
Satoshi-era [1]. A commercial unspent-transaction-output (UTXO) walk registry
puts it at 7,185,508 BTC, about
35.7 percent of circulating supply, at block 978,978 on 6 December 2026, with
1,702,676 BTC in always-exposed pay-to-public-key (P2PK) outputs [2]. The
disagreement is methodological, and the registry's own revision history shows
why: a correction moved P2PK from about 0.85 million to about 1.72 million BTC
[2]. On Ethereum,
50 to 65 percent of supply sits at key-revealed accounts [1]. On Solana the
exposure is total rather than partial, because every address is an Ed25519
public key and nothing is hidden behind a hash, so accounts that have never
transacted are vulnerable the moment a sufficiently capable machine exists [3].

Figure 1 sets the two published estimates of Bitcoin's exposed supply side by
side, because they disagree and the reason for the disagreement matters.

<!-- figure:exposure -->

The hardware is not there yet. The best demonstrated machines in 2026 sit at
roughly 1,000 to 1,200 physical qubits and at most about 100 logical qubits [1].
But the resource estimates have collapsed. Google's Quantum AI group gives two
circuits for the 256-bit elliptic curve discrete logarithm problem over
secp256k1, one at 1,200 logical qubits and 90 million Toffoli gates and another
at 1,450 logical qubits and 70 million Toffoli gates, and estimates that on
superconducting hardware at a 10^-3 physical error rate with planar connectivity
those circuits run in minutes on fewer than half a million physical qubits,
which the authors call the first clear indication that superconducting qubits
could attack inside Bitcoin's average block time [4]. Separately, the estimate
for factoring RSA-2048 fell from 20 million noisy qubits to under a million,
with a runtime under a week [5]. NIST's schedule now deprecates quantum-vulnerable
public-key cryptography after 2030 and disallows it after 2035 [6].

### 1.2 Why the obvious answers were rejected

Four designs were considered and discarded, and the reasons matter because they
constrain what a defensible record can claim.

**A mandatory post-quantum rule at a flag day.** This freezes coins whose keys
are lost. It confiscates the property of the dead and the careless, and it does
so retroactively, which is the one thing a bearer system should not do.

**An automatic registry that wraps vulnerable coins.** A registry needs a key to
act, which means a custodian, which means the exact concentration of risk the
design was meant to avoid. It also cannot move coins without the owner's key.

**An audited-coin network.** This audits the token rather than the backing, and
bridges concentrate the risk it claims to distribute.

**A claims payout pool.** This fails on the hardest question in the problem: a
pool cannot distinguish a genuine owner from an attacker who derived the key,
because both can sign.

The design that survived is the one that asks for the least. It does not move
coins, does not require a protocol change, and does not require anyone else to
adopt it.

### 1.3 The insight

The forgery objection assumes the attacker can produce a convincing record. A
timestamp defeats that. If a commitment to a record sits in a block mined in
2026, then no one in 2034 can produce a record that hashes to it, because the
block is already mined and the commitment is already fixed. Historical proof
converts an unfalsifiable claim into a falsifiable one.

Haber and Stornetta's original timestamping work is the ancestor, and the
Bitcoin blockchain is a public timestamping service with an adversarial
consensus. The record does not need a trusted third party to say when it
existed.

### 1.4 Contributions

1. A chain-agnostic record format, with per-chain key-control proofs, a
   mandatory high-entropy nonce, a two-phase signature binding, and a
   supersession chain.
2. A reference implementation with no dependencies beyond the Python standard
   library, and conformance test vectors that a second implementation must
   reproduce.
3. A security analysis that states the central asymmetry: the signature inside
   the record is the part that breaks, and the anchor is the part that does not.
4. An evidentiary analysis across the United States, the European Union, France
   and China, and a property-law analysis that states what the record cannot do.
5. An explicit novelty boundary against the closest prior art.

### 1.5 Terms and notation

The paper uses the following terms in fixed senses. Each is defined here once and
used consistently thereafter.

**The threat, and T<sub>q</sub>.** The *threat* is the arrival of a cryptographically
relevant quantum computer: a machine able to derive a private key from a public
key in the elliptic curve groups used by the chains in scope. T<sub>q</sub> denotes the
time at which that capability first exists. It is a parameter of the threat
model, not a forecast, and this paper asserts no date for it; §1.1 gives current
resource estimates rather than a schedule. *Pre-threat* means before T<sub>q</sub>.

**Holder.** The party asserting control of key material, who builds the record
and holds it privately until it is needed.

**Relying party.** Any person or forum that later evaluates a revealed record: a
court, an arbitrator, an exchange, an insolvency practitioner, an heir, or a
counterparty.

**Corroborator.** The third party whose attestation supports the holder's claim,
such as a custodian, an exchange, a notary or an auditor. The *corroboration leg*
is the part of the record's credibility that depends on such an attestation
rather than on the record's own cryptography.

**Ownership Record.** The artefact this paper specifies: a canonical JSON
document asserting that a named holder controlled named key material for named
assets, carrying a mandatory 32-byte nonce, per-entry key-control proofs, and a
record commitment. It is evidence rather than a lock. It does not move assets,
does not create priority, and confers no consensus-level advantage.

**Commitment.** A 32-byte tagged hash. Two are distinguished and must not be
confused. The *body commitment* is taken over the record with every signature
blank, and is the value each key signs. The *record commitment* is taken over the
complete record including its signatures, and is the value that is published.

**Key-control proof.** A signature by a named key over a deterministic message
binding that key, its chain and the body commitment to this record, so that the
signature cannot be transplanted onto a different record, a different key or a
different chain.

**Anchor.** The act of publishing the record commitment in a public ordering
that the adversary cannot rewrite, together with the resulting evidence of
inclusion. The *anchor receipt* is that evidence, and comprises at minimum the
chain, the transaction identifier, the block height and the block hash. The
receipt is held separately from the record, because the anchor commits to the
record and a locator inside the record would therefore be circular.

**Exposure.** A key is *exposed* when its public key is visible to the adversary.
Exposure is *at rest* when the public key is visible while the asset is unspent
and no transaction is pending, and *on spend* when the public key becomes
visible only as a transaction spends the asset. A chain whose addresses are
public keys therefore has total at-rest exposure. A chain that hides keys behind
hashes until spend has on-spend exposure only, plus at-rest exposure for any
output whose key was revealed by an earlier spend.

**Migratable and irreducible.** Exposed supply is *migratable* when a key able to
sign still exists, so the holder can move the asset to a quantum-resistant
output. It is *irreducible* when no such key is available in practice, because
the coins are dormant, lost or Satoshi-era, so no migration can rescue them. The
two published estimates disagree about the irreducible share.

**Chain-agnostic.** The format names a chain explicitly in every `subject.refs`
entry and every `key_control` entry, and carries a signature algorithm per
entry, rather than assuming one chain or one algorithm at document level.

**Evidentiary value.** The weight a relying party can place on a record's
assertion. Figure 4 plots it for the two components separately: the signature's
evidentiary value falls to zero at T<sub>q</sub>, and the anchor's does not.

**Sunset and flag day.** A *sunset* is a protocol rule that, from a fixed point,
stops accepting legacy quantum-vulnerable signatures. A *flag day* is that fixed
point: the moment at which a rule takes effect for all users at once.

**Conformance.** An implementation is conformant if it reproduces every value in
`test_vectors.json` from the record alone.

## 2. Related work

### 2.1 PACTs

The closest prior art is recent, explicit, and must be stated first. Dan
Robinson's Provable Address-Control Timestamps have the holder generate a
256-bit secret salt, use BIP-322 full message signing to prove control of the
scriptPubKey of a vulnerable unspent output, the scriptPubKey being the locking
script that defines how an output may be spent, and commit the PACT purpose, the
network, the vulnerable scriptPubKey and the salt inside the signed message [7].
The salted commitment is timestamped through OpenTimestamps, and the salt, the
proof and the timestamp all remain private [7][8]. A future upgrade could accept
a post-quantum-secure STARK proof of that timestamp as an alternative path for
spending from a sunsetted address, with redemption revealing nothing about the
address, the amount, or the time of the timestamp [8]. The proposal describes
itself as an illustrative example rather than a formal proposal [7].

Two properties of PACTs define the seam. PACTs fill a gap in the legacy-signature
sunset for wallets derived through BIP-32, and pre-2012 wallets, including most
of Satoshi's known addresses, cannot use the mechanism [8]. And PACTs require
Bitcoin to adopt STARK verification [8].

The difference is therefore purpose and scope, not mechanism. PACTs are a
consensus-layer rescue path: they give a holder a way to spend after a sunset.
An Ownership Record is an off-chain evidentiary artefact: it gives a holder a way
to prove a fact in a forum that is not the chain, without a soft fork, without a
STARK verifier, and on any chain.

### 2.2 Commit, delay, reveal

The ordering rule underneath both is older. A 2018 commit-delay-reveal protocol
lets users move funds from non-quantum-resistant outputs to quantum-resistant
ones, functions even if ECDSA is already compromised, and can be implemented as
a soft fork [9]. It was revived on the Bitcoin development list in December 2026
as a lightweight post-quantum scheme [10]. On the same list, the observation is
that earliest-commitment-wins is not new, appearing in a commit-then-reveal
thread and in Tadge Dryja's Fawkescoin variant, and that what differs is that
the commitment can be made today off-chain before any soft fork, and that spends
without a commitment are not forbidden but must post collateral that a commitment
holder can claim [11]. Cory Fields' Quantum Landmines and Vulnerable Coin
Auctions framing combines proofs of knowledge, collateral and incentives to
dissuade a hypothetical quantum attacker [12].

### 2.3 Key-control and timestamping primitives

BIP-322 is a Complete specification for a generic signed message format, and its
full variant already includes a proof-of-funds form demonstrating control over a
set of unspent outputs [13]. For EVM chains the analogous primitive is EIP-712,
a Final standard for typed structured data hashing and signing [14]. SLIP-0019 is
an Accepted standard titled Proof of Ownership, created in April 2019, but it
addresses hierarchical-deterministic wallet ownership identification rather than
evidentiary records [15]. OpenTimestamps aggregates many fingerprints into a
Merkle tree attested by a single transaction, sends the fingerprint rather than
the document, and leaves the user responsible for storing both [16][17]. An IETF
draft profiles Bitcoin-anchored temporal proofs for transparency services through
OpenTimestamps, independently verifiable without contacting the anchoring
service [18].

### 2.4 Adjacent practice

Proof-of-reserves and proof-of-liabilities attestations have a documented
credibility problem: two auditors reviewed FTX shortly before its bankruptcy, a
firm that audited another exchange's reserves later disclaimed any representation
about them, and a major exchange co-founder criticised the practice [19]. Proof
of Keys Day, first held on 3 January 2019, is a social ritual rather than a
record [20]. W3C's Verifiable Credentials Data Model 2.0, a Recommendation since
May 2025, is the closest mature framework for the corroboration leg, since it
separates issuer, holder and verifier and treats credentials as tamper-evident
claims [21].

### 2.5 Protocol-level work

BIP-360 proposes Pay-to-Merkle-Root outputs, a soft fork removing the key-path
spend so that outputs resist long-exposure attacks, while explicitly not
protecting against short-exposure attacks in the mempool [22]. BIP-361 follows
with a pre-announced sunset of legacy ECDSA and Schnorr signatures, disallowing
sends to quantum-vulnerable addresses roughly three years after activation and
restricting legacy spends at a flag day two years after that [23]. Nine Bitcoin
developers, signing as individuals, made post-quantum signatures their top
priority on 3 December 2026 and committed to proposals by the end of January 2027
[24]. For compact post-quantum signing, SHRINCS combines a stateless hash-based
scheme with an unbalanced eXtended Merkle Signature Scheme (XMSS) tree to reach
324-byte stateful signatures with static backups [25].

## 3. Threat model

### 3.1 Adversary capabilities

The adversary can read everything published, including every anchored
commitment. The adversary can, at some future time T<sub>q</sub> (§1.5), derive any
private key from any public key. The adversary can create records, sign them, and anchor
them at any time after T<sub>q</sub>. The adversary cannot rewrite history: no commitment
can be inserted into a block that has already been mined, and no block can be
reorganised without paying the corresponding proof-of-work.

The adversary may also be a party to a dispute, in which case they can argue
about the legal effect of a revealed record, and may be a state actor, in which
case they can compel disclosure.

### 3.2 What the record defends

The record defends the claim "this party controlled this key at this time, and
that is publicly ordered before T<sub>q</sub>". It defends it against an adversary who can
forge signatures, because forging a signature does not help with a commitment
that was already anchored.

### 3.3 What the record does not defend

It does not defend against an adversary who obtained the key before the record
was made. It does not defend against compulsion: a record that must be revealed
to be useful can be compelled, which is why no registry is proposed. It does not
defend against a forum that refuses to admit it. And it does not defend the
holder against the ordinary legal consequences of having held the asset.

### 3.4 Chain-specific exposure

Figure 2 plots the trade-off between settlement speed and exposure at rest.

<!-- figure:chains -->

The exposure profile differs enough between chains that a format which encodes
one chain's assumptions will misstate risk on another. Bitcoin hides most public
keys behind hashes until spend, so its residual risk is long exposure of keys
revealed early, and its ten-minute settlement makes on-spend attacks plausible
under the Google estimate [4]. Ethereum exposes public keys at used accounts,
which is 50 to 65 percent of supply, and settles in about twelve seconds [1][4].
Solana exposes every key at rest, because the address is the public key, and
settles in about 400 milliseconds, which makes on-spend attacks largely
impractical and leaves at-rest exposure dominant [3][4].

A second consequence is that the anchoring deadline is chain-dependent, and the
format must not assume one. On Bitcoin, a holder whose public keys are still
behind hashes has a window: the key is not exposed until the first spend, so a
record anchored before that spend is anchored before the key is at risk. On
Solana there is no such window, because the address is the key; the record must
be anchored before the machine exists, and no later moment would have been
sufficient. Ethereum sits between the two, because exposure begins at an
account's first transaction rather than at its creation.

A relying party therefore has to evaluate each entry in a record against the
chain it names, not against the chain the reader happens to know best. An entry
naming Solana is a claim about a key that has been public since the address was
funded, and the only thing that can make it credible is an anchor predating the
threat. An entry naming Bitcoin is a claim about a key that may still be
hash-hidden, and its credibility turns on whether the anchor predates the spend
that revealed it. These are different arguments, and a single document-level
chain field would force the weaker one to be judged by the stronger one's
assumptions.

The two published estimates of Bitcoin's exposed supply differ by about 1.2
million BTC, and the record does not resolve that disagreement. It does not need
to. A record's claim is about control of a key at a time, not about the aggregate
quantity at risk, and it holds whether the exposed supply is 30 percent or 35.7
percent. What the disagreement changes is how much a relying party should care
and how urgently a holder should anchor, not whether an anchor that already
exists is evidence.

This is why `subject.refs` and every `key_control` entry carry an explicit
`chain` field, and why one record may cover several chains with different
signature algorithms.

## 4. The construction

The construction runs in five stages, shown in Figure 3. Nothing is moved, and
nothing is published except a 32-byte commitment.

<!-- figure:lifecycle -->

### 4.1 Canonical serialisation

The record is serialised as JSON with object keys sorted, no insignificant
whitespace, UTF-8 output, integers only, and ASCII keys only. Floats and
non-ASCII keys are rejected, because both create disagreement between
implementations. With ASCII keys, code-point order and UTF-16 code-unit order
coincide, so the result matches RFC 8785 for the permitted value types.

### 4.2 Tagged hashing and the two-phase binding

Commitments use a BIP-340 style tagged hash: SHA-256 over the concatenation of a
domain tag, the SHA-256 of that tag, and the message. Separate tags are used for
the record commitment and the body commitment. The doubled tag digest provides
domain separation, so a commitment can never be confused with a hash from
another protocol, another version, or the body hash.

A signature cannot commit to a record that contains it, so binding happens in two
phases. The record is built with every signature blank. `body_commitment()`
hashes that signature-free body. Each key signs a deterministic
`signing_message()` containing the body commitment, its chain, and its own key.
A verifier blanks the signatures, recomputes the body commitment, and rebuilds
the same message. This is what prevents a valid signature from being transplanted
onto a different record, a different key, or a different chain.

### 4.3 The nonce

The record carries a mandatory 32-byte nonce. This is a correctness requirement
rather than a refinement. Without it, the commitment is a deterministic function
of a structured, low-entropy record, and an adversary can enumerate candidate
records and test each against the published commitment. The TLS-N construction
uses a pseudo-random salt per chunk for exactly this reason, because a chunk may
have low entropy and salts protect hiding against brute-force attacks [26]. A
record naming a person, an asset and a date has low entropy.

The implementation rejects nonces with too few distinct byte values, and provides
`new_nonce()`. That check is a cheap sanity test rather than an entropy
estimator: it catches all-zero and low-variety values and cannot distinguish a
good nonce from a bad one that happens to look varied.

### 4.4 The anchor

`commitment()` is 32 bytes, and those 32 bytes are what gets published. A data
carrier is an output whose scriptPubKey carries arbitrary data rather than a
spending condition. On Bitcoin the old 80-byte standard data-carrier limit is no
longer the relevant policy: Bitcoin Core 30.0 raises the default `-datacarriersize` to 100,000,
permits multiple data-carrier outputs per transaction for relay and mining, and
applies the limit to the aggregate size of the scriptPubKeys across all such
outputs, excluding the scriptPubKey size itself, with `-datacarriersize=83`
restoring the older limit [27]. The design conclusion is unaffected, since 32
bytes is small under either policy, but the factual claim must be current.

The anchor medium is deliberately excluded from the record. The anchor commits to
the record, so a locator inside the record would be circular. The anchor receipt,
including block height, is held separately.

### 4.5 Retrieval and supersession

A retrieval payload is `ownrec://v1?c=<commitment-hex>&l=<percent-encoded locator>`.
It carries the commitment and, optionally, a locator, and never the record. A QR
code is public and passively scannable, so assets, custody arrangements and
successors must never appear in it, and the locator must be treated as untrusted
because a QR code can be replaced. The conformance suite includes a leak canary
that fails if any sensitive field value appears in a payload.

A record may supersede a previous one by carrying that record's commitment in
`supersedes`. A chain of records is valid if each supersedes the commitment of
the one before it. This is how a claim transfers, and how a renewal is expressed.

## 5. Security analysis

### 5.1 Hiding

Hiding is the property that a commitment reveals nothing about the message it
commits to. Hiding reduces entirely to the nonce. With a 256-bit nonce drawn
independently of
the record's contents, the commitment reveals nothing about the record to an
adversary who cannot guess the nonce. With no nonce, or a nonce derived from the
record, hiding fails against an adversary who can enumerate plausible records.

### 5.2 Binding

Binding is the property that a committer cannot open one commitment to two
different messages. Binding must not rest on an assumption the threat breaks. A
Pedersen commitment's
binding is exactly the discrete logarithm problem [28], which is what Shor's
algorithm solves, so Pedersen is the wrong primitive for an artefact meant to
outlive a quantum computer. A hash commitment's binding is collision resistance.

Quantum collision search does improve on the classical bound. An efficient
quantum collision search algorithm reaches 2^(2n/5) time with polynomial quantum
memory of order n and classical memory of order 2^(n/5) [29], and dedicated
quantum attacks on reduced SHA-256 reach 38 steps [30]. The generic bounds leave
SHA-256 comfortably collision-resistant, but the margin is smaller than the
classical 2^(n/2) figure suggests. The accurate statement is that no attack on
the full function is known and the generic bound has moved.

### 5.3 The central asymmetry

The key-control proof is an elliptic curve signature. Once a cryptographically
relevant quantum computer exists, anyone can produce such a signature for any
public key. The signature's evidentiary value therefore decays to zero exactly
when the record is most needed.

What survives is the anchored commitment. No adversary can insert a commitment
into a block that has already been mined. The record's post-threat worth is
therefore a function of the anchor's integrity and not of the signature's. This
asymmetry is the entire value of the design, and it has a practical consequence:
a relying party should judge a record by whether its commitment is anchored at a
height they trust, not by whether its signature verifies today.

Figure 4 shows the two curves.

<!-- figure:asymmetry -->

### 5.4 The ordering argument

The natural attack is for an adversary who has derived a key to construct a
record, sign it, and anchor it. This fails because the anchor is later. Earliest
commitment wins, and the original record's anchor is earlier. This is the reason
the design works at all, and it is also why the record must be anchored before
the threat rather than after it.

### 5.5 Anchor finality

Six confirmations is a cost barrier rather than finality. The standard analysis
gives double-spend success probability as a function of attacker hashrate and
confirmations, with six confirmations needed at an attacker share of 0.1 to push
success below 0.1 percent, and the required depth tending to infinity as the
attacker's share approaches one half [31]. Empirically, Bitcoin has seen
reorganisations of 53 blocks in August 2010 and 24 blocks in March 2013 [32],
while one-block reorganisations occur roughly weekly and reorganisations deeper
than three are rare [33]. A relying party should therefore apply its own depth
policy to the anchor height recorded in the receipt.

### 5.6 Time semantics

A block timestamp is not a clock reading. A node accepts a block timestamp
greater than the median of the previous eleven blocks and less than two hours
ahead of network time [34], and each node maintains its own local time and
applies minimal constraints rather than strict synchronisation, permitting
timestamps up to two hours ahead of local system time [35]. The defensible claim
is that the record existed no later than the block's confirmation time, never
that it existed at the block's stated time.

### 5.7 Renewal

An evidence record anchored once has a finite life tied to the collision
resistance of the hash. RFC 4998 distinguishes timestamp renewal from hash-tree
renewal: if the hash algorithm used to build the trees loses its security
properties, hash-tree renewal is required, and all evidence data must then be
accessed and re-timestamped, including the complete archive timestamps and the
archived object [36]. `renew_by` is the hook for this: a field carrying the date after which the
record should be re-anchored rather than relied on as it stands. A relying party
should treat a record past its `renew_by` as needing re-anchoring rather than as
invalid.

### 5.8 Why not post-quantum signatures

A record could be signed with a post-quantum algorithm, but the sizes make the
anchor expensive. Measured sizes are a 33-byte key and about a 70-byte signature
for secp256k1 ECDSA, 1,312 and 2,420 bytes for ML-DSA-44, 1,952 and 3,309 for
ML-DSA-65, 2,592 and 4,627 for ML-DSA-87, 897 and about 655 bytes for
Falcon-512, 1,793 and about 1,271 for Falcon-1024, and 32 and 7,856 for
SLH-DSA-SHA2-128s [37]. Anchoring only a 32-byte commitment is what keeps the
format compatible with any chain's data budget. A post-quantum signature can
still be placed inside a record, and `key_control[].alg` exists to allow it, but
it does not change the argument: a signature made today is verifiable today, and
the anchor is what survives.

Figure 5 sets those sizes against the 32-byte commitment the anchor carries.

<!-- figure:sizes -->

## 6. Evidentiary analysis

### 6.1 United States

Rule 902(13) admits a record generated by an electronic process or system that
produces an accurate result, on certification by a qualified person meeting the
requirements of Rule 902(11) or (12), with the notice requirements of Rule
902(11) [38]. Rule 902(14) does the same for certified data copied from an
electronic device. Both are certification routes rather than self-executing ones:
someone must certify the process, and the opposing party gets notice and an
opportunity to inspect.

The ancient-documents hearsay exception is limited to documents prepared before
1 January 1998 [39], so a record created in 2026 cannot reach hearsay
admissibility through age for a very long time. Meanwhile the United States has
not federally recognised the utility of blockchain evidence, while Vermont has
enacted a statute making blockchain records self-authenticating when accompanied
by a declaration from a qualified person [40]. Admissibility is state- and
judge-dependent, and no claim of general admissibility is supportable.

### 6.2 European Union

Article 41(1) of the eIDAS regulation bars denying legal effect and admissibility
to an electronic time stamp solely because it is in electronic form or does not
meet the qualified requirements, while Article 41(2) gives a qualified electronic
time stamp a presumption of the accuracy of the date and time it indicates and of
the integrity of the data to which they are bound [41]. A Bitcoin-anchored
timestamp is not a qualified time stamp, so it receives no presumption. That is a
concrete, checkable disadvantage and it should be stated rather than glossed.

Against it, the Court of Marseille, First Civil Chamber, in case RG 23/00046 on
20 March 2025, recognised blockchain timestamping as legitimate evidence of
copyright anteriority and proprietary rights [42]. One trial court in one subject
matter is encouraging but not a rule.

### 6.3 China

The Online Litigation Rules of the People's Courts, adopted on 18 May 2021 and
effective 1 August 2021, require courts to determine the truthfulness, legality
and relevance of submitted electronic data after the parties present and examine
it, and provide that evidence the court has not verified shall not be the basis
for a finding [43]. That is a verification regime rather than a presumption.

### 6.4 Validation model

Which validation model applies decides whether a decades-old record still
validates. ETSI's procedures standard defines the shell model, in which all
certificates have to be valid at a given time, and the chain model, in which all
CA certificates have to be valid at the time they were used for issuing a
certificate and the end-entity certificate was valid when the signature was
created [44]. A record validated long after creation is a chain-model artefact.
An implementation that defaults to the shell model will invalidate historical
records when a certificate expires, which is the wrong outcome for an artefact
whose whole purpose is to be checked later.

### 6.5 Property law

The 2022 amendments to the Uniform Commercial Code address controllable electronic
records, a class including certain virtual currencies and non-fungible tokens,
and define control as the power to enjoy substantially all the benefit of the
record plus the power to prevent others from doing so; a security interest may be
perfected by control, and a control-perfected interest takes priority over one
perfected only by filing [45]. The UNIDROIT Principles on Digital Assets and
Private Law, adopted in 2023, comprise nineteen principles across seven chapters
with a dedicated section on control and transfer, and establish that digital
assets can be subject to proprietary rights [46]. In England, Tulip Trading v van
der Laan turned on whether developers who look after Bitcoin may arguably owe
fiduciary or tortious duties to an owner whose private keys were lost in a hack,
and the Court of Appeal held that Tulip had not established a serious issue to be
tried [47].

The operative concept in all three is control, not documentation. Two
consequences follow. The record cannot by itself defeat a purchaser who takes
control, and it cannot create priority. Its value is in dispute resolution: it
shifts the burden of explanation onto a later claimant, who must explain why an
earlier, publicly ordered demonstration of key control was fabricated. That is a
real evidentiary asset and not a property interest.

### 6.6 Terminology

In digital forensics, chain of custody means a documented and unbroken
evidentiary trail, with NIST SP 800-86 and ISO/IEC 27037 as the two reference
frameworks, the latter focused on handling and preservation [48]. A record's
supersession chain is a chain-of-custody artefact in that sense, but the two are
not the same thing, and borrowing the forensic term invites a comparison the
record does not have to satisfy. Arbitration practice is candid about the gap:
the current framework is vague enough to admit blockchain evidence, but
practitioners argue for express rules to reduce transaction costs and legal
uncertainty, and the opposing view is that such evidence is virtually useless if
it proves unreliable in court [49].

## 7. Limitations and objections

**The mechanism is not novel.** The salted commitment, the key-control proof, the
Bitcoin timestamp and the private reveal are all present in PACTs [7][8], and the
ordering rule is older [9][10][11]. A paper claiming the mechanism as novel will
be rejected on sight. The defensible claim is the composition and the purpose.

**The landmine objection.** A hidden pre-cutoff proof of knowledge is a claim on
future protocol rules, and letting commitments be planted today changes the
political economy of any future sunset. The proposed resolution is to make
uncommitted spends expensive rather than forbidden, by requiring collateral that
a commitment holder can claim [11]. An evidentiary record that confers no
consensus-level advantage sidesteps this, because it gives its holder no
protocol-level edge. It also forfeits the protocol-level rescue that PACTs aim
at. That trade is the design's defining choice and should be argued rather than
glossed.

**The incentive problem.** The cost is paid now and the benefit accrues only in a
scenario that may never occur. Nothing in the design solves this. What it can do
is make the cost trivial, since a 32-byte commitment can be batched into a shared
transaction, and make the artefact useful for the disputes that actually happen:
inheritance, divorce, bankruptcy and custodian insolvency. Migration inertia is
measurable and method-dependent: in block 963,670, Taproot accounted for 12.54,
15.46, 3.85 and 13.27 percent of the block depending on whether outputs,
address-bearing outputs, BTC-weighted outputs or spends are counted [50]. Four
defensible methods disagree by a factor of four on a single block, which is
itself the finding.

**Custodian incentives.** A custodian asked to corroborate a customer's ownership
record is being asked to create evidence that could later be used against it, and
the proof-of-reserves record shows how reluctant the industry has been to create
verifiable evidence at all [19]. The corroboration leg is therefore likely to be
the weakest part of the record in practice.

**Disclosure.** A record that must be revealed to be useful can be compelled.
This is the argument for no registry, and for a retrieval payload that carries
only the commitment and a locator. It is not a complete answer.

**Legal ceiling.** No eIDAS presumption [41], no federal recognition in the
United States [40], and certification and hearsay requirements that a
self-asserted record cannot satisfy alone [38][39].

**Chain-specific misstatement.** A Bitcoin-shaped format understates Solana's
total at-rest exposure [3]. Per-chain exposure semantics belong in the format,
and the current version carries only the chain identifier.

## 8. Conclusion

A bearer asset becomes a provable claim when a person binds themselves to it
before a threat exists and fixes that binding in a public ordering. That is the
whole idea, and it is deliberately small. It does not move coins, it does not
require a soft fork, it does not require a registry, and it does not ask anyone
else to adopt it.

Its limits are equally clear. It proves control at a time, not title. It cannot
create priority. Its signature is the part that breaks and its anchor is the part
that does not, so a relying party must judge the anchor. Its legal effect depends
on a forum that has not yet decided how to treat it. And the mechanism is not
new; what is new is the refusal to require a protocol change, and the
generalisation beyond one chain.

The honest position is that this record does not remove trusted parties. It
relocates them, from custody to adjudication. That is a real improvement, because
custody is where the risk concentrates and adjudication is where disputes are
already resolved. It is not a solution to the quantum threat, and it should not
be presented as one. It is a way of making sure that when the threat arrives,
there is something to argue with.

## Data availability

The reference implementation, the format description and the conformance test
vectors are in the accompanying repository under Apache-2.0:
https://github.com/lordxmen2k/ownership-record An implementation is
conformant if it reproduces every value in `test_vectors.json` from the record
alone. The vectors carry, for each record, the canonical bytes, the record
commitment, the body commitment, the signing message, the anchor payload, the
fingerprint, which is a short human-comparable rendering of the record
commitment, and the retrieval payload, plus a two-record supersession chain.

## References

[1] "Quantum Horizon," arXiv:2606.14484. https://arxiv.org/html/2606.14484

[2] ChainQuery, "Bitcoin Quantum Exposure." https://chainquery.com/reports/quantum-exposure

[3] "Cryptocurrencies in the Quantum Age: Migration Paths," arXiv:2608.22924. https://arxiv.org/html/2608.22924

[4] Google Quantum AI, "Securing Elliptic Curve Cryptocurrencies against Quantum Vulnerabilities: Resource Estimates and Mitigations." https://quantumai.google/static/site-assets/downloads/cryptocurrency-whitepaper.pdf

[5] C. Gidney, "How to factor 2048 bit RSA integers with less than a million noisy qubits," arXiv:2505.15917, May 2025. https://arxiv.org/html/2505.15917

[6] NIST, "Transition to Post-Quantum Cryptography Standards," NIST IR 8547, October 2026. https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf

[7] D. Robinson, "PACTs: Protecting Your Bitcoin From a Quantum Sunset," Paradigm. https://www.paradigm.xyz/writing/pacts-protecting-your-bitcoin-from-a-quantum-sunset

[8] CoinDesk, "New Bitcoin quantum proposal offers Satoshi Nakamoto a way to prove control without moving BTC," 2 May 2026. https://www.fidelity.com/news/article/default/202605020224COINDESKCRYPTONW_3f5bdeb5-6e94-4bc6-9533-138d29bc52d8

[9] "Committing to quantum resistance: a slow defence for Bitcoin against a fast quantum computing attack," Royal Society Open Science 5(6):180410, 2018. https://royalsocietypublishing.org/doi/10.1098/rsos.180410

[10] Y. da Silva Villas Boas, "Commit-Delay-Reveal --- Lightweight PQ," Bitcoin Development Mailing List, 4 December 2026. https://www.learnbitcoin.com/archive/t/2026/commit-delay-reveal-lightweight-pq

[11] R. Ye, "PACTs as landmines: plantable today, and an alternative to a freeze?", Bitcoin Development Mailing List, 5 December 2026. https://www.learnbitcoin.com/archive/t/2026/pacts-as-landmines-plantable-today-and-an-alternative-to-a-freeze

[12] MIT Digital Currency Initiative, "Cory Fields shares initial thoughts on Quantum Landmines and Vulnerable Coin Auctions," 10 November 2026. https://www.dci.mit.edu/news

[13] "BIP 322: Generic Signed Message Format." https://bitcoin.org/bip/322/

[14] "EIP-712: Typed structured data hashing and signing." https://eips.ethereum.org/EIPS/eip-712

[15] SatoshiLabs, "SLIP-0019: Proof of Ownership." https://github.com/satoshilabs/slips/blob/master/slip-0019.md

[16] "OpenTimestamps," Wikipedia. https://en.wikipedia.org/wiki/OpenTimestamps

[17] DGI, "OpenTimestamps: How it works." https://www.dgi.io/ots/

[18] J. Fassbender Umarise, "Bitcoin-Anchored Temporal Proof for Transparency Services," draft-fassbender-scitt-time-anchor-04. https://datatracker.ietf.org/doc/html/draft-fassbender-scitt-time-anchor-04

[19] GNcrypto, "What is Proof of Reserves? Criticism and drawbacks." https://www.gncrypto.news/news/proof-of-reserves-crypto-exchanges-are-trying-to-rebuild-trust/

[20] Trace, "Proof of Work." https://www.trace.com/proof-of-work/

[21] W3C, "Verifiable Credentials Data Model v2.0," W3C Recommendation, 15 May 2025. https://www.w3.org/TR/vc-data-model-2.0/

[22] "BIP 360: Pay-to-Merkle-Root (P2MR)." https://bitcoin.org/bip/360/

[23] "BIP 361: Post Quantum Migration and Legacy Signature Sunset." https://bitcoin.org/bip/361/

[24] MIT Digital Currency Initiative, "Cory Fields signs joint statement on post-quantum signature prioritization," 3 December 2026. https://www.dci.mit.edu/posts/cory-fields-signs-joint-statement-on-post-quantum-signature-prioritization

[25] Blockstream, "SHRINCS: 324-byte stateful post-quantum signatures with static backups." https://blog.blockstream.com/shrincs-324-byte-stateful-post-quantum-signatures-with-static-backups

[26] "TLS-N: Non-repudiation over TLS Enabling Ubiquitous Content Signing," NDSS 2018. https://www.ndss-symposium.org/wp-content/uploads/2018/02/ndss2018_09-4_Ritzdorf_paper.pdf

[27] Bitcoin Core, "Bitcoin Core 30.0 release notes." https://bitcoincore.org/en/releases/30.0/

[28] "Pedersen commitments." https://www.pedersen.foundation/pedersen-commitments/

[29] A. Chailloux, M. Naya-Plasencia and A. Schrottenloher, "An Efficient Quantum Collision Search Algorithm and Implications on Symmetric Cryptography," IACR ePrint 2017/847. https://eprint.iacr.org/2017/847

[30] A. Hosoyamada and Y. Sasaki, "Quantum Collision Attacks on Reduced SHA-256 and SHA-512," CRYPTO 2021. https://link.springer.com/chapter/10.1007/978-3-030-84242-0_22

[31] "Analysis of hashrate-based double-spending," arXiv:1402.2009. https://arxiv.org/pdf/1402.2009

[32] Bitcoin Stack Exchange, "What is the length of largest known reorganization in bitcoin?" https://bitcoin.stackexchange.com/questions/92974/what-is-the-length-of-largest-known-reorganization-in-bitcoin

[33] TimechainWiki, "Chain reorganizations." https://timechain.wiki/wiki/chain-reorganizations/

[34] "Towards More Reliable Bitcoin Timestamps," arXiv:1803.09028v2. https://arxiv.org/html/1803.09028v2

[35] "Bitcoin: A Non-Continuous Time System," arXiv:2501.11091. https://arxiv.org/pdf/2501.11091

[36] IETF, "RFC 4998: Evidence Record Syntax (ERS)." https://www.rfc-editor.org/rfc/rfc4998.html

[37] "Evaluating Post-Quantum and Hybrid Signatures for Blockchains: Performance, Storage and Ledger Growth," arXiv:2611.34229. https://arxiv.org/html/2611.34229v1

[38] "Federal Rules of Evidence, Rule 902: Evidence That Is Self-Authenticating," 28 U.S.C. App. https://www.govinfo.gov/content/pkg/USCODE-2024-title28/html/USCODE-2024-title28-app-federalru-dup2-rule902.htm

[39] North Dakota Court System, "Rule 803: Exceptions to the Rule Against Hearsay." https://www.ndcourts.gov/legal-resources/rules/ndrev/803

[40] A. Sahara, "Blockchain Evidence: How Smart Litigators Can Keep It Out at Trial," Fordham Law Review. https://fordhamlawreview.org/wp-content/uploads/2024/05/Sahara-042-059.pdf

[41] "Regulation (EU) No 910/2014, Article 41: Legal effect of electronic time stamps." https://www.legislation.gov.uk/eur/2014/910/article/41/2014-07-23?view=plain+extent

[42] EUIPO, "The Court of Marseille recognised blockchain timestamping as legitimate evidence of copyright ownership," case RG 23/00046, 20 March 2025. https://www.euipo.europa.eu/en/law/recent-case-law/he-court-of-marseille-recognised-blockchain-timestamping-as-legitimate-evidence-of-copyright-ownership

[43] Supreme People's Court, "Online Litigation Rules of the People's Courts," adopted 18 May 2021. https://english.court.gov.cn/pdf/OnlineLitigationRulesofthePeople'sCourts.docx

[44] ETSI, "Electronic Signatures and Trust Infrastructures (ESI); Procedures for Creation and Validation of AdES Digital Signatures; Part 1: Creation and Validation," Draft ETSI EN 319 102-1 V1.4.0, March 2024. https://www.etsi.org/deliver/etsi_en/319100_319199/31910201/01.04.00_20/en_31910201v010400a.pdf

[45] Uniform Law Commission, "Summary of the 2022 Amendments to the Uniform Commercial Code." https://www.akleg.gov/basis/get_documents.asp?docid=11648

[46] UNIDROIT, "C.D. 102 6: Principles on Digital Assets and Private Law," 2023. https://www.unidroit.org/wp-content/uploads/2023/04/C.D.-102-6-Principles-on-Digital-Assets-and-Private-Law.pdf

[47] "Tulip Trading Limited v Wladimir Jasper van der Laan & Ors" [2023] EWCA Civ 83. https://caselaw.nationalarchives.gov.uk/ewca/civ/2023/83

[48] "Comparison Study of NIST SP 800-86 and ISO/IEC 27037 Standards as a Framework for Digital Forensic Evidence Analysis." https://journal-isi.org/index.php/isi/article/download/717/354/3592

[49] Cuatrecasas, "Unlocking Blockchain Evidence in International Arbitration." https://www.cuatrecasas.com/resources/unlocking-blockchain-evidence-in-international-arbitration-636a8db7a3d02887902120.pdf

[50] Bitcoin Database, "Bitcoin address types with SegWit, Taproot and script type data." https://bitcoindatabase.com/lp/bitcoin-address-types
