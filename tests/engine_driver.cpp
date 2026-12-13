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

namespace
{
size_t allocations = 0;
bool fail = false;
}

void* operator new(std::size_t n)
{
    ++allocations;
    if (!fail)
        if (void* p = std::malloc(n ? n : 1))
            return p;
    throw std::bad_alloc();
}

void* operator new[](std::size_t n) { return ::operator new(n); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }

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
    const std::string large(4096, 'x');
    const std::string changed = large + "😀";
    const std::string action = "\x01" "ACTION " + large + "😀\x01";
    fail = true;
    const auto a = filter(large);
    const auto b = filter(changed);
    const auto c = message(action, Command::Privmsg, true);
    fail = false;
    require(a.outcome == Outcome::Unchanged, "unchanged allocation");
    for (const Result* r : {&b, &c})
        require(r->outcome == Outcome::Ambiguous && r->reason == Reason::Resource &&
                r->replacement.empty(), "partial allocation failure");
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
    allocations = 0;
    const auto result = evaluate(input);
    if (result.outcome == Outcome::Unchanged)
        require(allocations == 0, "allocation on unchanged input");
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
        allocations = 0;
        const auto second = evaluate(result.outcome == Outcome::Changed ? result.replacement : input);
        require(second.outcome == Outcome::Unchanged && !allocations, "non-idempotent or allocated");
    }
    // Also expose the first scalar and consumed width for independent decoder checks.
    detail::Cursor decoder(input, detail::View::Raw);
    const auto cp = decoder.take();
    std::cout << description(result) << ' ' << cp << ' ' << decoder.pos << ' ';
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
