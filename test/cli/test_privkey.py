#!/usr/bin/env python3
"""Phase 1 btk privkey CLI tests."""

import hashlib
import json
import pathlib
import select
import signal
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
BTK = ROOT / "bin" / "btk"

SECRET1 = "0000000000000000000000000000000000000000000000000000000000000001"
WIF_G_COMP_MAIN = "KwDiBf89QgGbjEhKnhXJuH7LrciVrZi3qYjgd9M7rFU73sVHnoWn"
WIF_G_UNC_MAIN = "5HpHagT65TZzG1PH3CSu63k8DbpvD8s5ip4nEB3kEsreAnchuDf"
WIF_G_COMP_TEST = "cMahea7zqjxrtgAbB7LSGbcQUr1uX1ojuat9jZodMN87JcbXMTcA"
WIF_G_UNC_TEST = "91avARGdfge8E4tZfYLoxeJ5sGBdNJQH4kvjJoQFacbgwmaKkrx"

WIKI_HEX = "18e14a7b6a307f426a94f8114701e7c8e774e7f9a47e2c2035db29a206321725"
WIKI_WIF_COMP_MAIN = "Kx45GeUBSMPReYQwgXiKhG9FzNXrnCeutJp4yjTd5kKxCitadm3C"
WIKI_WIF_UNC_MAIN = "5J1F7GHadZG3sCCKHCwg8Jvys9xUbFsjLnGec4H125Ny1V9nR6V"

WIF_WIKI_HEX = "0c28fca386c7a227600b2fe50b7cae11ec86d3bf1fbe471be89827e19d72aa1d"
WIF_WIKI_UNC = "5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTJ"
WIF_WIKI_COMP = "KwdMAjGmerYanjeui5SHS7JkmpZvVipYvB2LJGU1ZxJwYvP98617"

TEST01_WIF = "Kzh1d5pXSZLtwsgENakrfCjuGy9txPEb3aEb2y8yyZo65qDs8bTu"
TEST01_UNC = "5JbtoEnCt6yAWCUvKwKYeCitigTV5qzTHtwHKa7Lhuk4sYDnTpP"
TEST01_COMP_TEST = "cR415zpNsd3A7K9VkzZz2XExuCTJcqLH7cP49PbVUgT6LaJiWb1Q"
TEST01_UNC_TEST = "92NXNybkUL3JUFzCxHDTWoGrNLpCF1XedqoEQCTr3eV7ebgGHp5"
SECRET_PASSPHRASE_WIF = "L1Cf21MBhiZX9QFTAhN3PGJkyvQzN4CuHwhasHsdV9tkEfiiB8Ug"

ZERO = "00" * 32
N = "fffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364141"
N_PLUS_1 = "fffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364142"
N_DEC = "115792089237316195423570985008687907852837564279074904382605163141518161494337"
WIF_WIKI_DEC = "5500171714335001507730457227127633683517613019341760098818554179534751705629"

PRIVKEY_HELP = """btk privkey — create or convert private keys

Usage:
  btk privkey --new [--count N] [--stream]
              [--encoding wif|hex|dec] [--network mainnet|testnet]
              [--compressed | --uncompressed] [--hash-count SPEC]
              [--source]
  btk privkey [--encoding wif|hex|dec] [--network mainnet|testnet]
              [--compressed | --uncompressed] [--hash-count SPEC]
              [--from wif|hex|dec|text|file] [--source]

Create a private key from the CSPRNG, convert encodings, or derive a
key from explicit bytes. Input is stdin only (no positional keys).

Without --new, each stdin item is determined in this order: WIF
(base58check, version 0x80/0xEF), 64-character hex (case-insensitive;
64-digit all-numeric is hex, not decimal), a decimal digit string,
then SHA-256 of the line. Piped binary (NUL, other C0 controls, or
invalid UTF-8) is SHA-256 of the entire stdin — same as --from file.
A WIF-shaped string with a bad checksum is an error, not a hash.
Scalar 0 or >= n is "private key out of range".

--from overrides that determination on bare lines. Typed JSON objects
(type=privkey) always win. --from text SHA-256s each line even when
the text looks like a key (printf 1 | btk privkey --from text).
--from file hashes the whole stream as one key. SHA-256 of a
passphrase is not a KDF; do not use it as a wallet.

--source records how the key was made. --new is {from: new}. --from
file and binary stdin are {from: file} (no path or bytes). A bare
line is {from, data} with the guessed or forced type and the input
string. A typed privkey object is copied as received. Without
--source the field is omitted. --no-source is unknown.

--hash-count counts from the derived 32-byte key. Count 1 is
that secret and adds no further hash. Count N>=2 applies
SHA-256 to those raw bytes, then to each digest, N-1 times.
A range LO-HI is inclusive and emits one object per count,
low to high. Both compression flags still emit compressed,
then uncompressed, inside each count. With --source, a count
above 1 adds hash_count to that object. Count 1 does not.
A result of 0 or >= n is "private key out of range".

Options:
  -h, --help             Show this help and exit
      --new              CSPRNG key in [1, n-1]. Does not read stdin.
                         Cannot combine with --from.
      --encoding FMT     Output encoding: wif (default), hex, or dec.
                         Decimal data is a digit string with no
                         leading zeros.
  -n, --network NET      mainnet (default) or testnet. Sets the WIF
                         version byte. Re-encodes WIF to this
                         network.
      --compressed       Set the WIF/pubkey compression flag
                         (default)
      --uncompressed     Clear the flag. Both flags emit two objects
                         (compressed first).
      --hash-count SPEC  N, or inclusive LO-HI. SHA-256 the
                         raw 32-byte key N-1 times. Default
                         1 adds no extra hash. A range emits
                         one object per count, low to high.
      --from TYPE        Force stdin type: wif, hex, dec, text, or
                         file. Default: determined from the input.
      --source           Include how the key was made as a source object
  -c, --count N          With --new, emit N keys. N must be >= 1.
  -s, --stream           With --new, emit until SIGINT. Combined with
                         --count N, emit exactly N.
  -o, --out FORMAT       ndjson (default), json, or plain. plain
                         prints the key data.
      --in FORMAT        auto (default), ndjson, json, or plain.
                         --from text|wif|hex|dec with auto is coerced
                         to plain. --from file does not read objects.

Examples:
  btk privkey --new
  btk privkey --new --source
  btk privkey --new --count 5 --encoding hex
  printf 1 | btk privkey --encoding dec --out plain
  printf 1 | btk privkey --from text --out plain
  cat photo.jpg | btk privkey --from file --out plain
  printf 1 | btk privkey --from text --hash-count 1-3 --out plain
"""


def run(args, input_bytes=None, timeout=5):
    if isinstance(input_bytes, str):
        input_bytes = input_bytes.encode()
    return subprocess.run(
        [str(BTK), *args],
        input=input_bytes,
        capture_output=True,
        timeout=timeout,
        cwd=str(ROOT),
    )


def ndjson(stdout):
    lines = [ln for ln in stdout.decode().splitlines() if ln]
    return [json.loads(ln) for ln in lines]


def expect_ok(args, input_bytes=None):
    r = run(args, input_bytes=input_bytes)
    assert r.returncode == 0, (r.returncode, r.stderr.decode(), r.stdout.decode())
    return r


def expect_err(args, needle, input_bytes=None):
    r = run(args, input_bytes=input_bytes)
    assert r.returncode == 1, r.returncode
    err = r.stderr.decode()
    assert needle in err, err
    assert "btk privkey:" in err, err
    return r


def plain(args, data):
    r = expect_ok(args, input_bytes=data)
    return r.stdout.decode().strip()


def first_obj(args, data=None):
    return ndjson(expect_ok(args, input_bytes=data).stdout)[0]


def main():
    r = expect_ok(["privkey", "--new", "--out", "plain"])
    wif = r.stdout.decode().strip()
    assert wif[0] in ("K", "L"), wif
    assert "\n" not in wif

    hx = plain(["privkey", "--encoding", "hex", "--out", "plain"], wif)
    assert len(hx) == 64 and hx == hx.lower()
    assert plain(["privkey", "--out", "plain"], hx) == wif

    assert plain(["privkey", "--out", "plain"], SECRET1) == WIF_G_COMP_MAIN
    assert plain(["privkey", "--uncompressed", "--out", "plain"], SECRET1) == WIF_G_UNC_MAIN
    assert plain(["privkey", "--network", "testnet", "--out", "plain"], SECRET1) == WIF_G_COMP_TEST
    assert (
        plain(["privkey", "--network", "testnet", "--uncompressed", "--out", "plain"], SECRET1)
        == WIF_G_UNC_TEST
    )

    assert plain(["privkey", "--encoding", "hex", "--out", "plain"], WIF_G_COMP_MAIN) == SECRET1

    assert plain(["privkey", "--out", "plain"], WIKI_HEX) == WIKI_WIF_COMP_MAIN
    assert plain(["privkey", "--uncompressed", "--out", "plain"], WIKI_HEX) == WIKI_WIF_UNC_MAIN
    assert plain(["privkey", "--encoding", "hex", "--out", "plain"], WIKI_WIF_COMP_MAIN) == WIKI_HEX

    assert plain(["privkey", "--uncompressed", "--out", "plain"], WIF_WIKI_HEX) == WIF_WIKI_UNC
    assert plain(["privkey", "--out", "plain"], WIF_WIKI_HEX) == WIF_WIKI_COMP

    assert plain(["privkey", "--from", "text", "--out", "plain"], "test01") == TEST01_WIF
    assert plain(["privkey", "--from", "text", "--uncompressed", "--out", "plain"], "test01") == TEST01_UNC
    assert (
        plain(["privkey", "--from", "text", "--network", "testnet", "--out", "plain"], "test01")
        == TEST01_COMP_TEST
    )
    assert (
        plain(
            ["privkey", "--from", "text", "--network", "testnet", "--uncompressed", "--out", "plain"],
            "test01",
        )
        == TEST01_UNC_TEST
    )
    assert (
        plain(["privkey", "--from", "text", "--out", "plain"], "Secret Passphrase")
        == SECRET_PASSPHRASE_WIF
    )

    expect_err(["privkey", "--out", "plain"], "out of range", ZERO)
    expect_err(["privkey", "--out", "plain"], "out of range", N)
    expect_err(["privkey", "--out", "plain"], "out of range", N_PLUS_1)

    r = expect_ok(["privkey", "--new", "--count", "3"])
    objs = ndjson(r.stdout)
    assert len(objs) == 3
    datas = [o["data"] for o in objs]
    assert len(set(datas)) == 3
    for o in objs:
        assert o["type"] == "privkey"
        assert o["encoding"] == "wif"
        assert o["network"] == "mainnet"
        assert o["compressed"] is True

    pipe = (WIF_G_COMP_MAIN + "\n" + WIKI_WIF_COMP_MAIN + "\n").encode()
    r = expect_ok(["privkey", "--encoding", "hex"], input_bytes=pipe)
    objs = ndjson(r.stdout)
    assert [o["data"] for o in objs] == [SECRET1, WIKI_HEX]

    r = expect_ok(["privkey"], input_bytes=b"")
    assert r.stdout == b""

    expect_err(["privkey", "--new", "--from", "text"], "cannot combine --new and --from")
    expect_err(["privkey", "--count", "3"], "--count requires --new")
    expect_err(["privkey", "--stream"], "--stream requires --new")
    expect_err(["privkey", "--count", "0"], "invalid --count")
    expect_err(["privkey", "--from", "foo"], "invalid --from")
    expect_err(["privkey", SECRET1], "provide input on stdin")

    hashed = plain(["privkey", "--out", "plain"], "not-a-key")
    assert plain(["privkey", "--from", "text", "--out", "plain"], "not-a-key") == hashed

    expect_err(
        ["privkey"],
        "invalid WIF checksum",
        "KwDiBf89QgGbjEhKnhXJuH7LrciVrZi3qYjgd9M7rFU73sVHnoWo",
    )
    expect_err(["privkey"], "out of range", "00")

    assert plain(["privkey", "--encoding", "dec", "--out", "plain"], SECRET1) == "1"
    assert plain(["privkey", "--out", "plain"], "1") == WIF_G_COMP_MAIN
    assert plain(["privkey", "--from", "text", "--out", "plain"], "1") != WIF_G_COMP_MAIN
    assert plain(["privkey", "--encoding", "hex", "--out", "plain"], "001") == SECRET1
    assert plain(["privkey", "--encoding", "dec", "--out", "plain"], WIF_WIKI_UNC) == WIF_WIKI_DEC
    expect_err(["privkey"], "out of range", N_DEC)

    plus = plain(["privkey", "--out", "plain"], "+1")
    assert plus == plain(["privkey", "--from", "text", "--out", "plain"], "+1")

    sixty_four_ones = "1" * 64
    hex_from_bare = plain(["privkey", "--encoding", "hex", "--out", "plain"], sixty_four_ones)
    r = expect_ok(
        ["privkey", "--encoding", "hex", "--out", "plain"],
        input_bytes=json.dumps(
            {"type": "privkey", "encoding": "dec", "data": sixty_four_ones}
        ).encode()
        + b"\n",
    )
    assert r.stdout.decode().strip() != hex_from_bare
    assert (
        plain(["privkey", "--from", "dec", "--encoding", "hex", "--out", "plain"], sixty_four_ones)
        != hex_from_bare
    )

    assert (
        plain(["privkey", "--out", "plain"], '{"type":"privkey","encoding":"dec","data":"1"}\n')
        == WIF_G_COMP_MAIN
    )
    expect_err(["privkey"], "expected a privkey", '{"type":"pubkey","data":"02aa"}\n')

    r = expect_ok(
        ["privkey", "--encoding", "hex"],
        input_bytes=json.dumps(
            {
                "type": "privkey",
                "encoding": "wif",
                "network": "mainnet",
                "compressed": True,
                "data": WIF_G_COMP_MAIN,
            }
        ).encode()
        + b"\n",
    )
    assert ndjson(r.stdout)[0]["data"] == SECRET1

    r = expect_ok(
        ["privkey", "--out", "plain"],
        input_bytes=json.dumps(
            {
                "type": "privkey",
                "encoding": "hex",
                "network": "testnet",
                "compressed": False,
                "data": SECRET1,
            }
        ).encode()
        + b"\n",
    )
    assert r.stdout.decode().strip() == WIF_G_UNC_TEST

    r = expect_ok(["privkey", "--compressed", "--uncompressed", "--out", "plain"], SECRET1)
    lines = [ln for ln in r.stdout.decode().splitlines() if ln]
    assert lines == [WIF_G_COMP_MAIN, WIF_G_UNC_MAIN]

    r = expect_ok(["privkey", "--out", "json"], SECRET1)
    obj = json.loads(r.stdout.decode())
    assert obj["type"] == "privkey"
    assert obj["data"] == WIF_G_COMP_MAIN

    assert ndjson(expect_ok(["privkey", "--encoding", "hex"], SECRET1.upper()).stdout)[0]["data"] == SECRET1

    assert plain(["privkey", "--from", "file", "--out", "plain"], b"test01") == TEST01_WIF
    blob = b"\xff\xd8\xff\x00not-a-key"
    guessed = plain(["privkey", "--out", "plain"], blob)
    forced = plain(["privkey", "--from", "file", "--out", "plain"], blob)
    assert guessed == forced
    zip_magic = b"PK\x03\x04" + b"\x00\x01\x02\x03"
    assert plain(["privkey", "--out", "plain"], zip_magic) == plain(
        ["privkey", "--from", "file", "--out", "plain"], zip_magic
    )

    o = first_obj(["privkey", "--new"])
    assert "source" not in o
    o = first_obj(["privkey", "--new", "--source"])
    assert o["type"] == "privkey"
    assert o["source"] == {"from": "new"}

    o = first_obj(["privkey", "--source"], WIF_G_COMP_MAIN)
    assert o["source"] == {"from": "wif", "data": WIF_G_COMP_MAIN}
    o = first_obj(["privkey", "--source"], SECRET1)
    assert o["source"] == {"from": "hex", "data": SECRET1}
    o = first_obj(["privkey", "--source"], "1")
    assert o["source"] == {"from": "dec", "data": "1"}
    o = first_obj(["privkey", "--source"], "not-a-key")
    assert o["source"] == {"from": "text", "data": "not-a-key"}
    o = first_obj(["privkey", "--from", "text", "--source"], "1")
    assert o["source"] == {"from": "text", "data": "1"}

    o = first_obj(["privkey", "--from", "file", "--source"], b"test01")
    assert o["source"] == {"from": "file"}
    blob = b"\xff\xd8\xff\x00not-a-key"
    o = first_obj(["privkey", "--source"], blob)
    assert o["source"] == {"from": "file"}
    zip_magic = b"PK\x03\x04" + b"\x00\x01\x02\x03"
    o = first_obj(["privkey", "--source"], zip_magic)
    assert o["source"] == {"from": "file"}

    typed = {
        "type": "privkey",
        "encoding": "hex",
        "network": "testnet",
        "compressed": False,
        "data": SECRET1,
    }
    o = first_obj(["privkey", "--source"], json.dumps(typed) + "\n")
    assert o["source"] == typed
    nested = dict(typed)
    nested["source"] = {"from": "new"}
    o = first_obj(["privkey", "--source"], json.dumps(nested) + "\n")
    assert o["source"] == nested

    r = expect_ok(["privkey", "--compressed", "--uncompressed", "--source"], SECRET1)
    pair = ndjson(r.stdout)
    assert len(pair) == 2
    assert pair[0]["source"] == pair[1]["source"] == {"from": "hex", "data": SECRET1}

    assert plain(["privkey", "--source", "--out", "plain"], SECRET1) == WIF_G_COMP_MAIN
    expect_err(["privkey", "--no-source"], "unknown option '--no-source'")

    def stretch(raw, extra):
        secret = raw
        for _ in range(extra):
            secret = hashlib.sha256(secret).digest()
        return secret

    secret1 = bytes.fromhex(SECRET1)
    # Count n is n-1 SHA-256 rounds of the raw 32-byte secret.
    count2 = stretch(secret1, 1).hex()
    count3 = stretch(secret1, 2).hex()
    count5 = stretch(secret1, 4).hex()
    text_digest = hashlib.sha256(b"test01").digest()
    text_twice = hashlib.sha256(text_digest).digest().hex()

    assert plain(["privkey", "--hash-count", "1", "--out", "plain"], WIF_G_COMP_MAIN) == WIF_G_COMP_MAIN
    assert plain(["privkey", "--hash-count", "01", "--out", "plain"], SECRET1) == WIF_G_COMP_MAIN
    assert plain(["privkey", "--hash-count", "1-1", "--out", "plain"], SECRET1) == WIF_G_COMP_MAIN
    assert (
        plain(["privkey", "--hash-count", "1", "--from", "text", "--out", "plain"], "test01")
        == TEST01_WIF
    )
    assert (
        plain(["privkey", "--hash-count", "1", "--from", "file", "--out", "plain"], b"test01")
        == TEST01_WIF
    )

    hex_args = ["privkey", "--hash-count", "2", "--encoding", "hex", "--out", "plain"]
    assert plain(hex_args, WIF_G_COMP_MAIN) == count2
    assert plain(hex_args, SECRET1) == count2
    assert plain(hex_args, "1") == count2
    assert (
        plain(["privkey", "--from", "dec", "--hash-count", "2", "--encoding", "hex", "--out", "plain"], "1")
        == count2
    )
    assert (
        plain(["privkey", "--hash-count", "5", "--encoding", "hex", "--out", "plain"], SECRET1) == count5
    )
    assert (
        plain(
            ["privkey", "--from", "text", "--hash-count", "2", "--encoding", "hex", "--out", "plain"],
            "test01",
        )
        == text_twice
    )
    assert text_twice != hashlib.sha256(text_digest.hex().encode()).hexdigest()
    assert (
        plain(
            ["privkey", "--from", "file", "--hash-count", "2", "--encoding", "hex", "--out", "plain"],
            b"test01",
        )
        == text_twice
    )

    r = expect_ok(
        ["privkey", "--hash-count", "1-3", "--encoding", "hex", "--source"],
        input_bytes=SECRET1,
    )
    ranged = ndjson(r.stdout)
    assert [o["data"] for o in ranged] == [SECRET1, count2, count3]
    assert ranged[0]["source"] == {"from": "hex", "data": SECRET1}
    assert "hash_count" not in ranged[0]["source"]
    assert ranged[1]["source"] == {"from": "hex", "data": SECRET1, "hash_count": 2}
    assert ranged[2]["source"] == {"from": "hex", "data": SECRET1, "hash_count": 3}

    bare = first_obj(["privkey", "--hash-count", "2", "--encoding", "hex"], SECRET1)
    assert bare["data"] == count2
    assert "source" not in bare

    r = expect_ok(
        ["privkey", "--hash-count", "1-2", "--compressed", "--uncompressed", "--encoding", "hex"],
        input_bytes=SECRET1,
    )
    pair = ndjson(r.stdout)
    assert len(pair) == 4
    assert pair[0]["data"] == pair[1]["data"] == SECRET1
    assert pair[0]["compressed"] is True and pair[1]["compressed"] is False
    assert pair[2]["data"] == pair[3]["data"] == count2
    assert pair[2]["compressed"] is True and pair[3]["compressed"] is False

    typed = {
        "type": "privkey",
        "encoding": "hex",
        "network": "testnet",
        "compressed": False,
        "data": SECRET1,
    }
    o = first_obj(["privkey", "--hash-count", "3", "--encoding", "hex"], json.dumps(typed) + "\n")
    assert o["data"] == count3
    assert o["network"] == "testnet"
    assert o["compressed"] is False
    assert "source" not in o
    sourced = dict(typed)
    sourced["hash_count"] = 3
    o = first_obj(
        ["privkey", "--hash-count", "3", "--encoding", "hex", "--source"],
        json.dumps(typed) + "\n",
    )
    assert o["source"] == sourced
    o = first_obj(
        ["privkey", "--hash-count", "1", "--source"],
        json.dumps(typed) + "\n",
    )
    assert o["source"] == typed

    r = expect_ok(
        ["privkey", "--hash-count", "1-2", "--compressed", "--uncompressed", "--source"],
        input_bytes=SECRET1,
    )
    stretched = ndjson(r.stdout)
    assert stretched[0]["source"] == stretched[1]["source"] == {"from": "hex", "data": SECRET1}
    assert stretched[2]["source"] == stretched[3]["source"] == {
        "from": "hex",
        "data": SECRET1,
        "hash_count": 2,
    }

    o = first_obj(["privkey", "--new", "--hash-count", "1", "--source"])
    assert o["source"] == {"from": "new"}
    o = first_obj(["privkey", "--new", "--hash-count", "2", "--source"])
    assert o["source"] == {"from": "new", "hash_count": 2}

    r = expect_ok(
        ["privkey", "--new", "--count", "2", "--hash-count", "1-2", "--encoding", "hex"]
    )
    generated = ndjson(r.stdout)
    assert len(generated) == 4
    g0 = bytes.fromhex(generated[0]["data"])
    g2 = bytes.fromhex(generated[2]["data"])
    assert generated[1]["data"] == hashlib.sha256(g0).hexdigest()
    assert generated[3]["data"] == hashlib.sha256(g2).hexdigest()
    assert g0 != g2

    expect_err(["privkey", "--hash-count", "0"], "invalid --hash-count", SECRET1)
    expect_err(["privkey", "--hash-count", "00"], "invalid --hash-count", SECRET1)
    expect_err(["privkey", "--hash-count", "5-2"], "invalid --hash-count", SECRET1)
    expect_err(["privkey", "--hash-count", "abc"], "invalid --hash-count", SECRET1)
    expect_err(["privkey", "--hash-count", "+1"], "invalid --hash-count", SECRET1)
    expect_err(["privkey", "--hash-count", "1-"], "invalid --hash-count", SECRET1)
    expect_err(["privkey", "--hash-count"], "missing option argument")
    expect_err(
        ["privkey", "--hash-count", "2"],
        "invalid WIF checksum",
        "KwDiBf89QgGbjEhKnhXJuH7LrciVrZi3qYjgd9M7rFU73sVHnoWo",
    )
    r = run(["pubkey", "--hash-count", "1"], input_bytes=WIF_G_COMP_MAIN)
    assert r.returncode == 1, r.returncode
    err = r.stderr.decode()
    assert "unknown option '--hash-count'" in err, err
    assert err.startswith("btk pubkey:"), err

    r = expect_ok(["privkey", "--help"])
    assert r.stdout.decode() == PRIVKEY_HELP

    proc = subprocess.Popen(
        [str(BTK), "privkey", "--new", "--stream"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd=str(ROOT),
    )
    try:
        ready, _, _ = select.select([proc.stdout], [], [], 2.0)
        assert ready, "stream did not emit within 2s"
        line = proc.stdout.readline()
        obj = json.loads(line)
        assert obj["type"] == "privkey"
        assert obj["encoding"] == "wif"
    finally:
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as e:
        print("assertion failed:", e, file=sys.stderr)
        sys.exit(1)
