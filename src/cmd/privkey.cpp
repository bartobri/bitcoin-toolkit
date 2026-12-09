#include "cmd/privkey.hpp"

#include "cli/io.hpp"
#include "core/hash.hpp"
#include "core/json_io.hpp"
#include "core/privkey.hpp"
#include "util/error.hpp"

#include <cctype>
#include <cstdint>
#include <iostream>
#include <optional>
#include <vector>

namespace {

const char kHelp[] = R"help(btk privkey — create or convert private keys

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
)help";

std::string output_encoding(const Options& opts) {
    if (opts.encoding.empty()) {
        return "wif";
    }
    return opts.encoding;
}

JsonObject origin_new() {
    JsonObject o;
    set_string(o, "from", "new");
    return o;
}

JsonObject origin_file() {
    JsonObject o;
    set_string(o, "from", "file");
    return o;
}

bool is_hex64(const std::string& s) {
    if (s.size() != 64) {
        return false;
    }
    for (unsigned char c : s) {
        if (!std::isxdigit(c)) {
            return false;
        }
    }
    return true;
}

std::string classify_bare(const std::string& text, const Options& opts) {
    if (!opts.from.empty()) {
        return opts.from;
    }
    if (looks_like_wif(text)) {
        return "wif";
    }
    if (is_hex64(text)) {
        return "hex";
    }
    if (looks_like_decimal(text)) {
        return "dec";
    }
    if (looks_like_binary(text)) {
        return "file";
    }
    return "text";
}

JsonObject origin_from_bare(const std::string& text, const Options& opts) {
    JsonObject o;
    const std::string from = classify_bare(text, opts);
    set_string(o, "from", from);
    if (from != "file") {
        set_string(o, "data", text);
    }
    return o;
}

JsonObject privkey_object(const Privkey& key, const std::string& encoding,
                          const std::optional<JsonObject>& source) {
    JsonObject o;
    set_string(o, "type", "privkey");
    set_string(o, "encoding", encoding);
    set_string(o, "network", network_name(key.network));
    set_bool(o, "compressed", key.compressed);
    if (encoding == "hex") {
        set_string(o, "data", encode_secret_hex(key.secret));
    } else if (encoding == "dec") {
        set_string(o, "data", encode_secret_dec(key.secret));
    } else {
        set_string(o, "data", encode_wif(key));
    }
    if (source) {
        o["source"] = JsonValue(*source);
    }
    return o;
}

std::vector<bool> compression_modes(const Options& opts, bool fallback) {
    if (opts.flag_compressed && opts.flag_uncompressed) {
        return {true, false};
    }
    if (opts.flag_uncompressed) {
        return {false};
    }
    if (opts.flag_compressed) {
        return {true};
    }
    return {fallback};
}

std::vector<JsonObject> emit_key(const Options& opts, Privkey key,
                                 const std::optional<JsonObject>& source) {
    if (opts.network_set) {
        key.network = opts.network;
    }
    const std::string enc = output_encoding(opts);
    std::vector<JsonObject> out;
    for (bool compressed : compression_modes(opts, key.compressed)) {
        Privkey copy = key;
        copy.compressed = compressed;
        out.push_back(privkey_object(copy, enc, source));
    }
    return out;
}

Secret hash_raw_secret(const Secret& secret) {
    return sha256(secret.data(), secret.size());
}

// Count 1 keeps the origin object unchanged. A higher count records itself
// on a copy so each output in a range has its own hash_count.
std::optional<JsonObject> source_for_count(const std::optional<JsonObject>& source,
                                           std::uint64_t count) {
    if (!source || count <= 1) {
        return source;
    }
    JsonObject copy = *source;
    set_uint64(copy, "hash_count", count);
    return copy;
}

// Count 1 is the derived secret. Each later count is one SHA-256 of the
// previous 32 raw bytes, so count n is n-1 extra hashes. A range emits
// one key per count, low to high. Compression is applied inside each count.
std::vector<JsonObject> emit_stretched(const Options& opts, Privkey key,
                                       const std::optional<JsonObject>& source) {
    Secret secret = key.secret;
    for (std::uint64_t n = 1; n < opts.hash_count_lo; ++n) {
        secret = hash_raw_secret(secret);
    }
    std::vector<JsonObject> out;
    for (std::uint64_t n = opts.hash_count_lo;;) {
        Privkey stretched = key;
        stretched.secret = secret;
        require_valid_secret(stretched.secret);
        const std::vector<JsonObject> part =
            emit_key(opts, stretched, source_for_count(source, n));
        out.insert(out.end(), part.begin(), part.end());
        if (n == opts.hash_count_hi) {
            break;
        }
        secret = hash_raw_secret(secret);
        ++n;
    }
    return out;
}

std::vector<std::uint8_t> read_all_stdin() {
    std::vector<std::uint8_t> buf;
    char tmp[4096];
    while (std::cin.read(tmp, sizeof tmp) || std::cin.gcount() > 0) {
        buf.insert(buf.end(), tmp, tmp + static_cast<std::size_t>(std::cin.gcount()));
    }
    return buf;
}

bool valid_from(const std::string& from) {
    return from.empty() || from == "wif" || from == "hex" || from == "dec" || from == "text" ||
           from == "file";
}

Privkey key_from_bare_string(const std::string& text, const Options& opts) {
    if (opts.from == "wif") {
        return decode_wif(text);
    }
    if (opts.from == "hex") {
        Privkey key;
        key.secret = decode_secret_hex(text);
        key.network = Network::Main;
        key.compressed = true;
        return key;
    }
    if (opts.from == "dec") {
        Privkey key;
        key.secret = decode_secret_dec(text);
        key.network = Network::Main;
        key.compressed = true;
        return key;
    }
    if (opts.from == "text") {
        return privkey_from_digest(sha256(text), Network::Main, true);
    }
    if (looks_like_privkey_text(text)) {
        return parse_privkey_string(text);
    }
    return privkey_from_digest(sha256(text), Network::Main, true);
}

Privkey parse_object(const JsonObject& item) {
    auto type_it = item.find("type");
    if (type_it == item.end() || !type_it->second.is<std::string>() ||
        type_it->second.get<std::string>() != "privkey") {
        throw BtkError("privkey", "expected a privkey");
    }
    auto data_it = item.find("data");
    if (data_it == item.end() || !data_it->second.is<std::string>()) {
        throw BtkError("privkey", "expected a privkey");
    }
    const std::string data = data_it->second.get<std::string>();

    std::string encoding;
    auto enc_it = item.find("encoding");
    if (enc_it != item.end() && enc_it->second.is<std::string>()) {
        encoding = enc_it->second.get<std::string>();
    }

    Privkey key;
    bool from_scalar = false;
    if (encoding == "hex") {
        key.secret = decode_secret_hex(data);
        key.network = Network::Main;
        key.compressed = true;
        from_scalar = true;
    } else if (encoding == "dec") {
        key.secret = decode_secret_dec(data);
        key.network = Network::Main;
        key.compressed = true;
        from_scalar = true;
    } else if (encoding == "wif") {
        key = decode_wif(data);
    } else if (!encoding.empty()) {
        throw BtkError("privkey", "invalid encoding");
    } else {
        key = key_from_bare_string(data, Options{});
        from_scalar = !looks_like_privkey_text(data) || data.size() == 64 ||
                      looks_like_decimal(data);
    }

    if (from_scalar) {
        auto net_it = item.find("network");
        if (net_it != item.end() && net_it->second.is<std::string>() &&
            is_network_name(net_it->second.get<std::string>())) {
            key.network = parse_network(net_it->second.get<std::string>());
        }
        auto c_it = item.find("compressed");
        if (c_it != item.end() && c_it->second.is<bool>()) {
            key.compressed = c_it->second.get<bool>();
        }
    }
    return key;
}

class PrivkeyCommand : public Command {
public:
    const char* name() const override { return "privkey"; }
    const char* summary() const override { return "Create or convert private keys"; }
    const char* help() const override { return kHelp; }

    void register_options(OptionSpec& spec) const override {
        spec.add(0, "new", false);
        spec.add(0, "encoding", true);
        spec.add(0, "compressed", false);
        spec.add(0, "uncompressed", false);
        spec.add(0, "hash-count", true);
        spec.add(0, "from", true);
        spec.add(0, "source", false);
    }

    bool is_generator(const Options& opts) const override {
        return opts.flag_new || opts.from == "file";
    }

    void init(Options& opts) override {
        if (!valid_from(opts.from)) {
            throw BtkError("privkey", "invalid --from");
        }
        if (opts.flag_new && !opts.from.empty()) {
            throw BtkError("privkey", "cannot combine --new and --from");
        }
        if (opts.count_set && !opts.flag_new) {
            throw BtkError("privkey", "--count requires --new");
        }
        if (opts.stream && !opts.flag_new) {
            throw BtkError("privkey", "--stream requires --new");
        }
        if (!opts.positionals.empty()) {
            throw BtkError("privkey", "provide input on stdin");
        }
        if (!opts.encoding.empty() && opts.encoding != "wif" && opts.encoding != "hex" &&
            opts.encoding != "dec") {
            throw BtkError("privkey", "invalid --encoding");
        }
        if (!opts.from.empty() && opts.from != "file" && opts.in == InFormat::Auto) {
            opts.in = InFormat::Plain;
        }
    }

    std::vector<JsonObject> run(const Options& opts,
                                const std::optional<JsonObject>& item) override {
        if (opts.flag_new) {
            const std::optional<JsonObject> source =
                opts.source ? std::optional<JsonObject>(origin_new()) : std::nullopt;
            return emit_stretched(opts, generate_privkey(opts.network, true), source);
        }
        if (opts.from == "file") {
            const std::vector<std::uint8_t> bytes = read_all_stdin();
            const Network net = opts.network_set ? opts.network : Network::Main;
            const std::optional<JsonObject> source =
                opts.source ? std::optional<JsonObject>(origin_file()) : std::nullopt;
            return emit_stretched(opts, privkey_from_digest(sha256(bytes), net, true), source);
        }
        if (!item) {
            throw BtkError("privkey", "expected a privkey");
        }
        if (is_bare(*item)) {
            const std::string text = bare_text(*item);
            const std::optional<JsonObject> source =
                opts.source ? std::optional<JsonObject>(origin_from_bare(text, opts)) : std::nullopt;
            return emit_stretched(opts, key_from_bare_string(text, opts), source);
        }
        const std::optional<JsonObject> source =
            opts.source ? std::optional<JsonObject>(*item) : std::nullopt;
        return emit_stretched(opts, parse_object(*item), source);
    }
};

}  // namespace

std::unique_ptr<Command> make_privkey_command() {
    return std::make_unique<PrivkeyCommand>();
}
