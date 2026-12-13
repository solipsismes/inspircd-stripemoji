// SPDX-License-Identifier: GPL-2.0-only
// Test-only, line-oriented driver for arbitrary byte strings (including NUL).
#include "filter.h"
#include "scan.h"

#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <new>
#include <stdexcept>
#include <string>

// Keep the sanitizer runtime's own allocation hooks in instrumented builds.
#ifndef STRIPEMOJI_NO_INTERPOSE
namespace
{
size_t allocations = 0;
size_t fail_at = 0;
}

void* operator new(std::size_t n)
{
    ++allocations;
    if (allocations != fail_at)
        if (void* p = std::malloc(n ? n : 1))
            return p;
    throw std::bad_alloc();
}

void* operator new[](std::size_t n) { return ::operator new(n); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }

#endif

namespace
{
using namespace stripemoji;
using Bytes = std::string_view;

void require(bool ok, const char* message)
{
    if (!ok)
        throw std::runtime_error(message);
}

std::string unhex(Bytes hex)
{
    constexpr Bytes digits = "0123456789abcdef";
    require(hex.size() % 2 == 0, "odd hex field");
    std::string result;
    for (size_t i = 0; i < hex.size(); i += 2)
    {
        const auto a = digits.find(hex[i]), b = digits.find(hex[i+1]);
        require(a < 16 && b < 16, "bad hex");
        result.push_back(static_cast<char>(16 * a + b));
    }
    return result;
}

const char* description(const Result& result)
{
    if (result.outcome == Outcome::Empty)
    {
        require(result.reason == Reason::Whitespace, "missing empty reason");
        return "empty";
    }
    if (result.outcome != Outcome::Ambiguous)
    {
        require(result.reason == Reason::None, "unexpected reason");
        return result.outcome == Outcome::Unchanged ? "unchanged" : "changed";
    }
    switch (result.reason)
    {
        case Reason::Url: return "url";
        case Reason::Formatting: return "format";
        case Reason::Fantasy: return "alias";
        case Reason::RecombinedUtf8: return "utf8";
        case Reason::NewSequence: return "sequence";
        default: throw std::runtime_error("unexpected denial");
    }
}

void verify_helpers()
{
    require(potential_fantasy("  !help", "!"), "default fantasy");
    require(potential_fantasy("\x02!!go", "!!"), "formatted fantasy");
    require(!potential_fantasy("! help", "!"), "missing name");
    require(!potential_fantasy("!go", ""), "disabled prefix");
    require(!potential_fantasy("x !go", "!"), "later token");
    require(!potential_fantasy("!go", "?"), "different prefix");
    require(detail::url_conflict("https://a/😀", "https://a/", detail::View::Raw), "URL edit");
    require(!detail::url_conflict("😀 https://a", " https://a", detail::View::Raw), "URL shift");
    require(detail::formatting("\x02", detail::View::Raw) == 0, "raw control");
    require(!potential_fantasy("! help", "! "), "space in alias prefix");
    require(potential_fantasy("\x03" "123!help", "3!"), "conventional color alias");
    // Defensive checks with deliberately invalid replacements. Real emoji edits
    // must never drop a formatting token or splice an equal-width URL.
    require(detail::formatting_changed("\x02x", "x", detail::View::Core), "lost token");
    require(detail::url_conflict("a.😀b more", "a.bxxxx", detail::View::Raw), "spliced URL");
#ifndef STRIPEMOJI_NO_INTERPOSE
    size_t failures = 0;
    for (size_t length : {16u, 32u, 256u, 4096u, 65536u})
    {
        const std::string body(length, 'x');
        const std::string action = "\x01" "ACTION " + std::string(128, ' ') + body + "😀\x01";
        for (const auto& text : {body + "😀", action, "https://example.test/" + body + "😀",
                                 body + "\x03" "03😀4"})
        {
            const auto original = text;
            allocations = 0;
            const auto baseline = message(text, Command::Privmsg, true);
            const auto count = allocations;
            const auto reason = text.front() == 'h' ? Reason::Url :
                text.find('\x03') != Bytes::npos ? Reason::Formatting : Reason::None;
            require(baseline.reason == reason && baseline.outcome ==
                    (reason == Reason::None ? Outcome::Changed : Outcome::Ambiguous),
                    "invalid allocation fixture");
            if (length == 4096)
                require(count > 0, "allocation hook missed large edit");
            const auto same = [&](const Result& r) {
                return r.outcome == baseline.outcome && r.reason == baseline.reason &&
                       r.replacement == baseline.replacement && original == text;
            };
            for (size_t i = 1; i <= count + 1; ++i)
            {
                allocations = 0;
                fail_at = i;
                const auto attempt = message(text, Command::Privmsg, true);
                fail_at = 0;
                if (i > count)
                    require(allocations == count && same(attempt), "final allocation attempt");
                else
                {
                    require(allocations == i && attempt.outcome == Outcome::Ambiguous &&
                            attempt.reason == Reason::Resource && attempt.replacement.empty() &&
                            text == original, "partial allocation failure");
                    ++failures;
                }
                for (int repeat = 0; repeat < 2; ++repeat)
                    require(same(message(text, Command::Privmsg, true)), "corrupt state after failure");
            }
        }
    }
    if (std::getenv("STRIPEMOJI_ALLOCATION_REPORT"))
        std::cerr << "Allocation fixtures 20, failures injected " << failures << '\n';
#endif
}

void run(Bytes line)
{
    const auto separator = line.find(':');
    require(separator != Bytes::npos && separator > 0, "invalid test row");
    const char mode = line[0];
    const auto prefix = unhex(line.substr(1, separator-1));
    const auto input = unhex(line.substr(separator+1));
    const Command cmd = (mode == 'P' || mode == 'X') ? Command::Privmsg :
                        mode == 'N' ? Command::Notice : Command::Other;
    auto evaluate = [&](Bytes bytes)
    {
        return mode == 'R' ? filter(bytes) : message(bytes, cmd, mode != 'X', prefix);
    };
#ifndef STRIPEMOJI_NO_INTERPOSE
    allocations = 0;
#endif
    const auto result = evaluate(input);
#ifndef STRIPEMOJI_NO_INTERPOSE
    if (result.outcome == Outcome::Unchanged)
        require(allocations == 0, "allocation on unchanged input");
#endif
    if (result.outcome != Outcome::Changed)
        require(result.replacement.empty(), "unexpected replacement");
    else
    {
        require(result.replacement.size() < input.size(), "edit did not shrink");
        auto it = input.begin();
        for (char c : result.replacement)
        {
            it = std::find(it, input.end(), c);
            require(it != input.end(), "output is not a byte subsequence");
            ++it;
        }
    }
    if (result.outcome == Outcome::Changed || result.outcome == Outcome::Unchanged)
    {
#ifndef STRIPEMOJI_NO_INTERPOSE
        allocations = 0;
#endif
        const auto second = evaluate(result.outcome == Outcome::Changed ? result.replacement : input);
        require(second.outcome == Outcome::Unchanged, "non-idempotent");
#ifndef STRIPEMOJI_NO_INTERPOSE
        require(allocations == 0, "allocation on second pass");
#endif
    }
    std::cout << description(result) << ' ';
    for (const auto view : {detail::View::Raw, detail::View::Core, detail::View::Conventional})
    {
        detail::Cursor decoder(input, view);
        while (decoder.pos < input.size())
        {
            auto visible = decoder;
            const auto cp = decoder.take();
            require(decoder.pos > visible.pos && decoder.last_end <= decoder.pos, "decoder progress");
            std::cout << cp;
            // Each consumed byte contributes its original offset, including gaps
            // within a projected scalar. The number of offsets is its width.
            do
            {
                std::cout << ',' << visible.pos;
                visible.advance();
            } while (visible.pos < decoder.pos);
            require(visible.pos == decoder.pos && visible.last_end == decoder.last_end, "width");
            std::cout << ';';
        }
        require(decoder.take() == detail::End && decoder.take() == detail::End &&
                decoder.pos == input.size(), "unstable end of input");
        std::cout << decoder.pos << ' ';
    }
    constexpr auto digits = "0123456789abcdef";
    for (char c : result.replacement)
    {
        const auto byte = static_cast<unsigned char>(c);
        std::cout << digits[byte >> 4] << digits[byte & 15];
    }
    std::cout << '\n';
}
}

int main()
{
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    size_t index = 0;
    try
    {
        if (!std::getenv("STRIPEMOJI_BATCH_ONLY"))
            verify_helpers();
        std::string line;
        while (std::getline(std::cin, line))
        {
            ++index;
            run(line);
        }
        return std::cin.bad() ? 1 : 0;
    }
    catch (const std::exception& e)
    {
        std::cerr << "Test row " << index << ": " << e.what() << '\n';
        return 1;
    }
}
