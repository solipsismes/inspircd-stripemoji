// SPDX-License-Identifier: GPL-2.0-only
// Build one independent libFuzzer binary for each STRIPEMOJI_TARGET.
#include "filter.h"
#include "scan.h"

#include <algorithm>
#include <cstdlib>
#include <string>
#include <string_view>

namespace
{
using namespace stripemoji;
using Bytes = std::string_view;

void check(bool condition)
{
    if (!condition)
        std::abort();
}

size_t bad(Bytes text)
{
    detail::Cursor cursor(text, detail::View::Raw);
    size_t errors = 0;
    while (cursor.pos < text.size())
        errors += cursor.take() == detail::Invalid;
    return errors;
}

void exercise(Bytes input, bool framed = false, Bytes prefix = {}, Command cmd = Command::Privmsg)
{
    auto apply = [&](Bytes data) { return framed ? message(data, cmd, true, prefix) : filter(data); };
    const auto a = apply(input);
    const auto b = apply(input);
    check(a.outcome == b.outcome && a.reason == b.reason && a.replacement == b.replacement);
    check(a.reason != Reason::Resource);
    if (a.outcome != Outcome::Changed)
    {
        check(a.replacement.empty());
        return;
    }
    const auto& output = a.replacement;
    check(output.size() < input.size() && !output.empty());
    auto pos = input.begin();
    for (char c : output)
    {
        pos = std::find(pos, input.end(), c);
        check(pos != input.end());
        ++pos;
    }
    check(bad(input) == bad(output));
    check(apply(output).outcome == Outcome::Unchanged);
    if (!framed)
    {
        for (auto v : {detail::View::Raw, detail::View::Core, detail::View::Conventional})
        {
            check(detail::Cuts(output, v).next() == detail::Done);
            check(!detail::url_conflict(input, output, v));
        }
    }
}

template<size_t N>
std::string expand(Bytes bytes, const Bytes (&tokens)[N])
{
    std::string text;
    for (char c : bytes.substr(0, 256))
        text += tokens[static_cast<unsigned char>(c) % N];
    return text;
}
}

extern "C" int LLVMFuzzerTestOneInput(const uint8_t* data, size_t size)
{
    const Bytes raw(reinterpret_cast<const char*>(data), size);
    exercise(raw);
#if STRIPEMOJI_TARGET == 1
    constexpr Bytes symbols[] = {"❤️", "❤", "👩", "🏽", "‍", "︎", "️", "💻", "1", "⃣", "☝",
        "🇫", "🇷", "🏴", "\U000E0067", "\U000E007F", " ", "©", "ع", "中", "a", "😀"};
    exercise(expand(raw, symbols));
#elif STRIPEMOJI_TARGET == 2
    constexpr Bytes pieces[] = {"\xC0", "\xC2", "\xED", "\xF4", "\xF0", "\x80", "\x90", "\xA0",
        "\xBF", "\xFF", "😀", "a", "\x02", Bytes("\0", 1)};
    exercise(expand(raw, pieces));
#elif STRIPEMOJI_TARGET == 3
    constexpr Bytes formats[] = {"\x02", "\x1F", "\x0F", "\x16", "\x1D", "\x03", "\x04", "12,",
        "ABCDEF", "2", "😀", "❤", "️", "︎", "👩", "🏽", "‍", "💻", "⃣", "a", "\x80", "\xC2"};
    exercise(expand(raw, formats));
#elif STRIPEMOJI_TARGET == 4
    constexpr Bytes links[] = {"https:", "//", "www", ".", "。", "😀", "\x02", " ", ">", "[", "]",
        ":", "q", "#", "1", "️", "/", "http", "s:", "a", "\x04", "123", "。"};
    exercise(expand(raw, links));
    // Known protected run, irrespective of how the surrounding bytes are classified.
    const std::string probe = std::string(raw) + " https://a/😀b";
    check(filter(probe).reason == Reason::Url);
    const std::string shift = "😀 https://a/ " + std::string(raw);
    exercise(shift);
#elif STRIPEMOJI_TARGET == 5
    exercise(raw, true, "!");
    exercise(raw, true, {}, Command::Notice);
    exercise("\x01" "ACTION " + std::string(raw) + "\x01", true, raw.substr(0, 3));
    exercise("😀!" + std::string(raw), true, "!");
#elif STRIPEMOJI_TARGET != 0
#error Unknown fuzz target
#endif
    return 0;
}
