#!/usr/bin/env python3
"""
Ownership Record - reference implementation, v1.

A per-asset, pre-threat custody record: "proof of ownership of X, anchored at
time T, corroborated by Y". The record is evidence, not a lock.

The format is chain-agnostic. subject.refs and every key_control entry carry an
explicit chain field, and the anchor medium is deliberately NOT in the record:
the anchor commits to the record, so a locator inside it would be circular.

Signature binding works in two phases, because a signature stored inside the
record cannot commit to itself:
  1. build the record with every key_control[].sig empty
  2. body_commitment(record) hashes that sig-free body
  3. signing_message(record, i) is the exact string key i must sign
  4. fill in the signatures, then commitment(record) is what gets anchored
A verifier blanks the signatures, recomputes the body commitment, and rebuilds
the same signing message. That is what stops a signature being transplanted
from one record into another.

It does NOT implement signing or signature verification. The sig field is opaque
here; in a real record it holds a BIP-322, EIP-191, or equivalent signature.
That is deliberate: the signature is the part a quantum computer breaks, and
the record exists because of that.

Two consequences follow, and both are load-bearing:

  * The signature is not what survives the threat. Once a cryptographically
    relevant quantum computer exists, anyone can forge an elliptic-curve
    signature over any public key, so the sig field's evidentiary value decays
    to zero exactly when the record is most needed. What survives is the
    anchored commitment, because nobody can insert a commitment into a block
    that has already been mined. Judge the record by its anchor, not by its
    signature.
  * The nonce is what makes the commitment mean anything. Without it the
    commitment is a deterministic function of a structured, low-entropy record
    - a person, an asset, a date - and an adversary can brute-force candidate
    records against the published commitment. The nonce is therefore mandatory
    and must carry at least 256 bits of entropy.

renew_by is the renewal hook, in the spirit of RFC 4998: evidence anchored once
has a finite life tied to the collision resistance of the hash, so a relying
party should treat a record past its renew_by as needing re-anchoring rather
than as invalid.

Licence: Apache-2.0.
"""

from __future__ import annotations

import copy
import hashlib
import json
import secrets
import sys
import urllib.parse
from typing import Any

COMMIT_TAG = b"ownership-record/v1"
BODY_TAG = b"ownership-record/v1/body"
RECORD_VERSION = 1
QR_SCHEME = "ownrec"
QR_VERSION = 1
FINGERPRINT_BYTES = 8
HEX32_LEN = 64
NONCE_BYTES = 32
NONCE_MIN_DISTINCT_BYTES = 8


# --------------------------------------------------------------------------
# Canonical serialisation
# --------------------------------------------------------------------------

def _check(obj: Any, path: str = "$") -> None:
    """Reject anything two implementations might serialise differently."""
    if isinstance(obj, float):
        raise ValueError(path + ": floats are not permitted; use integers or strings")
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str) or not k.isascii():
                raise ValueError(path + ": object keys must be ASCII strings")
            _check(v, path + "." + k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _check(v, path + "[" + str(i) + "]")


def canonical_bytes(record: dict) -> bytes:
    """
    Deterministic bytes for a record.

    Rules: object keys sorted, no insignificant whitespace, UTF-8 output,
    integers only, ASCII keys only. With ASCII keys, code-point order and
    UTF-16 code-unit order coincide, so this matches RFC 8785 (JCS) for the
    value types we allow.
    """
    _check(record)
    text = json.dumps(
        record,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return text.encode("utf-8")


# --------------------------------------------------------------------------
# Commitment and signature binding
# --------------------------------------------------------------------------

def tagged_hash(tag: bytes, msg: bytes) -> bytes:
    """
    BIP-340 style tagged hash. The doubled tag digest provides domain
    separation, so a commitment can never be confused with a hash from
    another protocol, another record version, or the body hash.
    """
    th = hashlib.sha256(tag).digest()
    return hashlib.sha256(th + th + msg).digest()


def commitment_bytes(record: dict) -> bytes:
    return tagged_hash(COMMIT_TAG, canonical_bytes(record))


def commitment(record: dict) -> str:
    return commitment_bytes(record).hex()


def anchor_payload(record: dict) -> bytes:
    """
    The 32 raw bytes to publish.

    32 bytes fits any data-carrier budget in current use. On Bitcoin the old
    80-byte standard limit is no longer the relevant policy: Bitcoin Core 30.0
    raises the default -datacarriersize to 100,000, permits multiple
    data-carrier outputs per transaction for relay and mining, and applies the
    limit to the aggregate size of the scriptPubKeys across all such outputs,
    excluding the scriptPubKey size itself. -datacarriersize=83 restores the
    older limit.
    """
    return commitment_bytes(record)


def body_bytes(record: dict) -> bytes:
    """Canonical bytes of the record with every signature blanked out."""
    stripped = copy.deepcopy(record)
    for entry in stripped.get("key_control", []):
        if isinstance(entry, dict):
            entry["sig"] = ""
    return canonical_bytes(stripped)


def body_commitment(record: dict) -> str:
    """Hash of the signature-free body. Signatures commit to this."""
    return tagged_hash(BODY_TAG, body_bytes(record)).hex()


def signing_message(record: dict, index: int) -> str:
    """
    The exact string that key_control[index] must sign. Deterministic, and
    bound to the whole record body, so a signature cannot be moved between
    records, keys, or chains.
    """
    entry = record["key_control"][index]
    return (
        "ownership-record/v1\n"
        "body=" + body_commitment(record) + "\n"
        "chain=" + entry["chain"] + "\n"
        "key=" + entry["key"]
    )


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------

def _is_hex32(value: Any) -> bool:
    if not isinstance(value, str) or len(value) != HEX32_LEN:
        return False
    try:
        bytes.fromhex(value)
    except ValueError:
        return False
    return True


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value)


def new_nonce() -> str:
    """
    A fresh 256-bit nonce, hex encoded.

    Never reuse a nonce across records, and never derive one from the record's
    own contents: a nonce that is a function of the record adds no entropy and
    restores the brute-force attack it exists to prevent.
    """
    return secrets.token_hex(NONCE_BYTES)


def _nonce_is_weak(value: str) -> bool:
    """
    Reject obviously degenerate nonces. This is a cheap sanity check, not an
    entropy estimator: it catches all-zero and low-variety values, and it cannot
    tell a good nonce from a bad one that happens to look varied.
    """
    raw = bytes.fromhex(value)
    return len(set(raw)) < NONCE_MIN_DISTINCT_BYTES


def validate(record: dict) -> list:
    """Structural checks. Returns a list of problems; empty means valid."""
    errs = []

    if record.get("v") != RECORD_VERSION:
        errs.append("v must be " + str(RECORD_VERSION))

    if not _nonempty_str(record.get("claim")):
        errs.append("claim must be a non-empty string")

    nonce = record.get("nonce")
    if not _is_hex32(nonce):
        errs.append("nonce must be a 32-byte hex string")
    elif _nonce_is_weak(nonce):
        errs.append("nonce has too little entropy; generate one with new_nonce()")

    subject = record.get("subject")
    subject_chains = set()
    if not isinstance(subject, dict) or not subject:
        errs.append("subject must be a non-empty object")
    elif subject.get("kind") != "assets":
        errs.append("subject.kind must be 'assets'")
    else:
        refs = subject.get("refs")
        if not isinstance(refs, list) or not refs:
            errs.append("subject.refs must be a non-empty list")
        else:
            for i, ref in enumerate(refs):
                if not isinstance(ref, dict):
                    errs.append("subject.refs[" + str(i) + "] must be an object")
                    continue
                for field in ("chain", "id"):
                    if not _nonempty_str(ref.get(field)):
                        errs.append(
                            "subject.refs[" + str(i) + "]." + field
                            + " must be a non-empty string"
                        )
                if _nonempty_str(ref.get("chain")):
                    subject_chains.add(ref["chain"])

    kc = record.get("key_control")
    if not isinstance(kc, list) or not kc:
        errs.append("key_control must be a non-empty list")
    else:
        for i, entry in enumerate(kc):
            if not isinstance(entry, dict):
                errs.append("key_control[" + str(i) + "] must be an object")
                continue
            for field in ("chain", "key", "alg", "scheme", "msg", "sig"):
                if not _nonempty_str(entry.get(field)):
                    errs.append(
                        "key_control[" + str(i) + "]." + field
                        + " must be a non-empty string"
                    )
            if _nonempty_str(entry.get("chain")):
                if subject_chains and entry["chain"] not in subject_chains:
                    errs.append(
                        "key_control[" + str(i) + "].chain '" + entry["chain"]
                        + "' does not appear in subject.refs"
                    )

    if "corroboration" in record and not isinstance(record["corroboration"], list):
        errs.append("corroboration must be a list when present")

    created = record.get("created")
    renew_by = record.get("renew_by")
    if not _nonempty_str(created):
        errs.append("created must be an RFC 3339 timestamp string")
    if not _nonempty_str(renew_by):
        errs.append("renew_by must be an RFC 3339 timestamp string")
    if _nonempty_str(created) and _nonempty_str(renew_by) and renew_by <= created:
        errs.append("renew_by must be later than created")

    sup = record.get("supersedes")
    if sup is not None and not _is_hex32(sup):
        errs.append("supersedes must be a 32-byte hex string or null")

    return errs


# --------------------------------------------------------------------------
# Verification
# --------------------------------------------------------------------------

def verify_reveal(record: dict, anchored_hex: str):
    """
    Given a record and the commitment that was published, confirm the record
    is unaltered since it was anchored.
    """
    errs = validate(record)
    if errs:
        return False, "invalid record: " + "; ".join(errs)
    if not _is_hex32(anchored_hex):
        return False, "anchored commitment is not 32-byte hex"
    if commitment(record) != anchored_hex:
        return False, "commitment mismatch: record was altered after anchoring"
    return True, "ok"


def verify_chain(records: list):
    """
    Walk a supersession chain. Each record must supersede the commitment of
    the one before it, and every record must be structurally valid.
    """
    if not records:
        return False, "empty chain"
    for i, record in enumerate(records):
        errs = validate(record)
        if errs:
            return False, "record " + str(i) + ": " + "; ".join(errs)
        if i == 0:
            if record.get("supersedes") is not None:
                return False, "record 0 must not supersede anything"
        else:
            expected = commitment(records[i - 1])
            if record.get("supersedes") != expected:
                return False, "record " + str(i) + " does not supersede record " + str(i - 1)
    return True, "ok"


# --------------------------------------------------------------------------
# Retrieval payload (QR)
# --------------------------------------------------------------------------

def fingerprint(commitment_hex: str) -> str:
    """
    Short human-checkable form of a commitment: the first 8 bytes, uppercase
    hex in groups of four. Printed beside a QR code so a person can compare it
    without a scanner.
    """
    if not _is_hex32(commitment_hex):
        raise ValueError("commitment must be 32-byte hex")
    head = commitment_hex[: FINGERPRINT_BYTES * 2].upper()
    return " ".join(head[i : i + 4] for i in range(0, len(head), 4))


def qr_payload(commitment_hex: str, locator: str = None) -> str:
    """
    Payload for a QR code.

    It carries the commitment and, optionally, a locator. It never carries the
    record. A QR code is a public, passively scannable medium, so the contents
    of the record - which assets you hold, where your backups are, who your
    successor is - must never appear in it. The commitment is the trust anchor;
    treat the locator as untrusted, because a QR can be replaced or spoofed.
    """
    if not _is_hex32(commitment_hex):
        raise ValueError("commitment must be 32-byte hex")
    out = QR_SCHEME + "://v" + str(QR_VERSION) + "?c=" + commitment_hex
    if locator is not None:
        if not _nonempty_str(locator):
            raise ValueError("locator must be a non-empty string when given")
        out += "&l=" + urllib.parse.quote(locator, safe="")
    return out


def parse_qr_payload(payload: str) -> dict:
    """Parse and validate a retrieval payload. Raises ValueError on problems."""
    if not isinstance(payload, str) or not payload.startswith(QR_SCHEME + "://v"):
        raise ValueError("payload does not start with the expected scheme")
    parsed = urllib.parse.urlparse(payload)
    if parsed.netloc != "v" + str(QR_VERSION):
        raise ValueError("unsupported payload version: " + str(parsed.netloc))
    qs = urllib.parse.parse_qs(parsed.query, strict_parsing=True)
    if "c" not in qs or len(qs["c"]) != 1:
        raise ValueError("payload must carry exactly one commitment")
    c = qs["c"][0]
    if not _is_hex32(c):
        raise ValueError("commitment is not 32-byte hex")
    locator = None
    if "l" in qs:
        if len(qs["l"]) != 1:
            raise ValueError("payload must carry at most one locator")
        locator = qs["l"][0]
        if not locator:
            raise ValueError("locator must not be empty")
    extra = set(qs) - {"c", "l"}
    if extra:
        raise ValueError("unexpected parameters: " + ", ".join(sorted(extra)))
    return {"version": QR_VERSION, "commitment": c, "locator": locator}


# --------------------------------------------------------------------------
# Test vectors
# --------------------------------------------------------------------------

VECTOR_RECORDS = [
    {
        "v": 1,
        "claim": "proof of ownership of the assets described in subject",
        "nonce": "3f9a1c7e52b8d4061fa97c3e2b5d8407a6c1f39e57b2d8401c6a9f3e7b25d814",
        "subject": {
            "kind": "assets",
            "refs": [{"chain": "bitcoin", "id": "bc1qexample0000000000000000000000000000"}],
        },
        "key_control": [
            {
                "chain": "bitcoin",
                "key": "bc1qexample0000000000000000000000000000",
                "alg": "ecdsa-secp256k1",
                "scheme": "bip322-simple",
                "msg": "ownership-record/v1 test vector A",
                "sig": "00" * 32,
            }
        ],
        "corroboration": [
            {"kind": "exchange-withdrawal", "ref": "example-ref-0001", "attester": "example-exchange"}
        ],
        "custody": {"form": "multisig", "threshold": "2-of-3", "locations": 3},
        "reachability": {"holder": "example-holder", "successor": "example-heir"},
        "created": "2026-12-06T00:00:00Z",
        "renew_by": "2030-01-01T00:00:00Z",
        "supersedes": None,
    },
    {
        "v": 1,
        "claim": "proof of ownership of the assets described in subject",
        "nonce": "c41e8b7a05d93f6271be48ca3d9075f2e6b1a48c7d0395fe62ab7c1d84e09f36",
        "subject": {
            "kind": "assets",
            "refs": [{"chain": "bitcoin", "id": "bc1qexample0000000000000000000000000001"}],
        },
        "key_control": [
            {
                "chain": "bitcoin",
                "key": "bc1qexample0000000000000000000000000001",
                "alg": "ecdsa-secp256k1",
                "scheme": "bip322-simple",
                "msg": "ownership-record/v1 test vector B",
                "sig": "11" * 32,
            }
        ],
        "created": "2026-12-06T00:00:00Z",
        "renew_by": "2030-01-01T00:00:00Z",
        "supersedes": None,
    },
    {
        "v": 1,
        "claim": "proof of ownership of the assets described in subject",
        "nonce": "9d2f7b14c6a08e35f1d47b92a6c03e857f1b4d29a7c6e038f5b1d2749a6c8e30",
        "subject": {
            "kind": "assets",
            "refs": [
                {"chain": "ethereum", "id": "0x0000000000000000000000000000000000000001"},
                {"chain": "solana", "id": "ExampleSoLanaPubKey0000000000000000000000"},
            ],
        },
        "key_control": [
            {
                "chain": "ethereum",
                "key": "0x0000000000000000000000000000000000000001",
                "alg": "ecdsa-secp256k1",
                "scheme": "eip191-personal_sign",
                "msg": "ownership-record/v1 test vector C",
                "sig": "22" * 32,
            },
            {
                "chain": "solana",
                "key": "ExampleSoLanaPubKey0000000000000000000000",
                "alg": "ed25519",
                "scheme": "ed25519-offchain-message",
                "msg": "ownership-record/v1 test vector C",
                "sig": "33" * 32,
            },
        ],
        "corroboration": [
            {"kind": "custodian-statement", "ref": "example-ref-0002", "attester": "example-custodian"}
        ],
        "custody": {"form": "mpc", "threshold": "2-of-3", "locations": 2},
        "reachability": {"holder": "example-holder", "successor": "example-heir"},
        "created": "2026-12-06T00:00:00Z",
        "renew_by": "2030-01-01T00:00:00Z",
        "supersedes": None,
    },
]


def build_vectors() -> list:
    """
    Vector set. Each entry carries everything a second implementation needs to
    check itself: canonical bytes, record commitment, body commitment, the
    signing message, the anchor payload, and the retrieval payload.
    """
    out = []
    for i, record in enumerate(VECTOR_RECORDS):
        c = commitment(record)
        out.append(
            {
                "name": "vector-" + chr(ord("a") + i),
                "record": record,
                "canonical": canonical_bytes(record).decode("utf-8"),
                "commitment": c,
                "body_commitment": body_commitment(record),
                "signing_message": signing_message(record, 0),
                "anchor_payload_hex": anchor_payload(record).hex(),
                "fingerprint": fingerprint(c),
                "qr_payload": qr_payload(c),
            }
        )
    return out


def chain_vector() -> dict:
    """Two records where the second supersedes the first."""
    first = VECTOR_RECORDS[0]
    second = json.loads(json.dumps(first))
    second["created"] = "2027-01-01T00:00:00Z"
    second["nonce"] = "5a7c3e19b4d8206f1e93c7a5b2d84f061c9e3b7a5d2f84016c7b9e3a5f2d8147"
    second["key_control"][0]["alg"] = "ml-dsa-44"
    second["supersedes"] = commitment(first)
    return {"records": [first, second]}


def self_test() -> list:
    """Internal consistency checks. Returns a list of failures."""
    fails = []

    vectors = build_vectors()
    for vec in vectors:
        ok, why = verify_reveal(vec["record"], vec["commitment"])
        if not ok:
            fails.append(vec["name"] + ": reveal failed: " + why)
        if anchor_payload(vec["record"]).hex() != vec["anchor_payload_hex"]:
            fails.append(vec["name"] + ": anchor payload unstable")
        if parse_qr_payload(vec["qr_payload"])["commitment"] != vec["commitment"]:
            fails.append(vec["name"] + ": qr payload commitment mismatch")

    r = VECTOR_RECORDS[0]

    # Determinism and key-order independence.
    if canonical_bytes(r) != canonical_bytes(r):
        fails.append("canonical_bytes is not deterministic")
    shuffled = dict(reversed(list(r.items())))
    if canonical_bytes(shuffled) != canonical_bytes(r):
        fails.append("canonical_bytes depends on key order")

    # Tampering is detected.
    tampered = json.loads(json.dumps(r))
    tampered["custody"]["locations"] = 4
    ok, _ = verify_reveal(tampered, commitment(r))
    if ok:
        fails.append("tampered record was accepted")

    # Body binding: signatures do not affect the body, everything else does.
    body_before = body_commitment(r)
    resigned = json.loads(json.dumps(r))
    resigned["key_control"][0]["sig"] = "ff" * 32
    if body_commitment(resigned) != body_before:
        fails.append("body commitment changed when only the signature changed")
    if commitment(resigned) == commitment(r):
        fails.append("record commitment ignored a signature change")
    edited = json.loads(json.dumps(r))
    edited["reachability"]["successor"] = "someone-else"
    if body_commitment(edited) == body_before:
        fails.append("body commitment ignored a field change")

    # A signature cannot be transplanted: the signing message differs.
    if signing_message(r, 0) == signing_message(VECTOR_RECORDS[1], 0):
        fails.append("signing message is not bound to the record body")
    if signing_message(VECTOR_RECORDS[2], 0) == signing_message(VECTOR_RECORDS[2], 1):
        fails.append("signing message is not bound to the key")

    # Floats and non-ASCII keys are rejected.
    try:
        canonical_bytes({"v": 1, "x": 1.5})
        fails.append("float was accepted")
    except ValueError:
        pass
    try:
        canonical_bytes({"v": 1, "k\u00e9y": "x"})
        fails.append("non-ASCII key was accepted")
    except ValueError:
        pass

    # Structural rules.
    bad_chain = json.loads(json.dumps(r))
    bad_chain["key_control"][0]["chain"] = "dogecoin"
    if not validate(bad_chain):
        fails.append("key_control chain absent from subject was accepted")
    no_alg = json.loads(json.dumps(r))
    del no_alg["key_control"][0]["alg"]
    if not validate(no_alg):
        fails.append("missing per-entry alg was accepted")
    bad_dates = json.loads(json.dumps(r))
    bad_dates["renew_by"] = "2020-01-01T00:00:00Z"
    if not validate(bad_dates):
        fails.append("renew_by earlier than created was accepted")

    # Chain verification.
    ok, why = verify_chain(chain_vector()["records"])
    if not ok:
        fails.append("chain failed: " + why)
    broken = chain_vector()["records"]
    broken[1]["supersedes"] = "00" * 32
    ok, _ = verify_chain(broken)
    if ok:
        fails.append("broken chain was accepted")

    # Nonce: mandatory, high entropy, and part of the committed body.
    no_nonce = json.loads(json.dumps(r))
    del no_nonce["nonce"]
    if not validate(no_nonce):
        fails.append("record without a nonce was accepted")
    weak = json.loads(json.dumps(r))
    weak["nonce"] = "00" * 32
    if not validate(weak):
        fails.append("zero-entropy nonce was accepted")
    renonced = json.loads(json.dumps(r))
    renonced["nonce"] = new_nonce()
    if body_commitment(renonced) == body_commitment(r):
        fails.append("body commitment ignored a nonce change")
    n1, n2 = new_nonce(), new_nonce()
    if n1 == n2 or not _is_hex32(n1):
        fails.append("new_nonce is not a fresh 32-byte hex value")

    # Retrieval payload: round trip, leak canary, malformed rejection.
    c = vectors[0]["commitment"]
    for loc in (None, "https://example.invalid/r/abc?x=1"):
        p = qr_payload(c, loc)
        parsed = parse_qr_payload(p)
        if parsed["commitment"] != c:
            fails.append("payload commitment mismatch")
        if parsed["locator"] != loc:
            fails.append("payload locator mismatch")
    p = qr_payload(c)
    for s in (
        r["subject"]["refs"][0]["id"],
        r["key_control"][0]["msg"],
        r["corroboration"][0]["attester"],
        r["reachability"]["holder"],
        r["reachability"]["successor"],
        r["custody"]["form"],
    ):
        if s and s in p:
            fails.append("payload leaks record field: " + s)
    for bad in (
        "ownrec://v2?c=" + c,
        "ownrec://v1?c=zz",
        "ownrec://v1",
        "other://v1?c=" + c,
        "ownrec://v1?c=" + c + "&x=1",
    ):
        try:
            parse_qr_payload(bad)
            fails.append("malformed payload accepted: " + bad)
        except ValueError:
            pass

    expect_fp = " ".join(c[i : i + 4].upper() for i in range(0, 16, 4))
    if fingerprint(c) != expect_fp:
        fails.append("fingerprint mismatch: " + fingerprint(c))

    return fails


def main(argv: list) -> int:
    if len(argv) > 1 and argv[1] == "--new-nonce":
        print(new_nonce())
        return 0

    if len(argv) > 1 and argv[1] == "--qr":
        c = argv[2] if len(argv) > 2 else build_vectors()[0]["commitment"]
        loc = argv[3] if len(argv) > 3 else None
        print(qr_payload(c, loc))
        print("fingerprint: " + fingerprint(c))
        return 0

    if len(argv) > 1 and argv[1] == "--emit-vectors":
        json.dump(
            {
                "commit_tag": COMMIT_TAG.decode(),
                "body_tag": BODY_TAG.decode(),
                "version": RECORD_VERSION,
                "qr_scheme": QR_SCHEME,
                "vectors": build_vectors(),
                "chain": chain_vector(),
            },
            sys.stdout,
            indent=2,
            sort_keys=True,
        )
        sys.stdout.write("\n")
        return 0

    if len(argv) > 1 and argv[1] == "--verify":
        if len(argv) < 4:
            print("usage: --verify <record.json> <anchored-commitment-hex>")
            return 2
        with open(argv[2], "r", encoding="utf-8") as fh:
            record = json.load(fh)
        ok, why = verify_reveal(record, argv[3])
        print(("OK: " if ok else "FAIL: ") + why)
        return 0 if ok else 1

    fails = self_test()
    if fails:
        print("FAIL")
        for f in fails:
            print("  - " + f)
        return 1
    print("PASS: all self-tests (" + str(len(self_test())) + " failures)")
    for vec in build_vectors():
        print("  " + vec["name"] + ": " + vec["commitment"])
        print("    fingerprint: " + vec["fingerprint"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
