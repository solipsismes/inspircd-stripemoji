// SPDX-License-Identifier: GPL-2.0-only
#include "filter.h"
#include "scan.h"

namespace stripemoji::detail
{
namespace
{
// Monotone correspondence from candidate bytes back to original positions.
// Replay the raw decision stream instead of allocating an input-sized map.
class Origins
{
    Cuts removed;
    size_t next_cut;
    size_t candidate = 0;
    size_t original = 0;

public:
    explicit Origins(Bytes source) noexcept : removed(source, View::Raw), next_cut(removed.next()) {}

    size_t at(size_t offset) noexcept
    {
        while (candidate < offset || original == next_cut)
        {
            if (original == next_cut)
                next_cut = removed.next();
            else
                ++candidate;
            ++original;
        }
        return original;
    }
};

struct Span
{
    size_t first, last; // Inclusive. All spans compared here are nonempty.
};

bool corresponds(Span before, Span after, Origins& origins) noexcept
{
    // Equal mapped endpoints and width prove there was no intervening deletion.
    return before.last - before.first == after.last - after.first &&
           origins.at(after.first) == before.first && origins.at(after.last) == before.last;
}

bool dot(Scalar cp) noexcept
{
    return cp == '.' || cp == 0x3002 || cp == 0xFF0E || cp == 0xFF61;
}

bool label(Scalar cp) noexcept
{
    return (cp >= 128 && cp < Invalid && !dot(cp)) || (cp >= 'A' && cp <= 'Z') ||
           (cp >= 'a' && cp <= 'z') || (cp >= '0' && cp <= '9') || cp == '-' || cp == '_';
}

bool marker(Cursor cursor) noexcept
{
    // Every hierarchical scheme contains //. The remaining markers are ASCII.
    constexpr Bytes markers[] = {"//", "mailto:", "tel:", "xmpp:", "magnet:", "news:",
        "data:", "urn:", "http:", "https:", "ftp:", "ftps:", "irc:", "ircs:", "www."};
    for (Bytes text : markers)
    {
        Cursor probe = cursor;
        bool equal = true;
        for (char expected : text)
        {
            unsigned c = probe.byte();
            if (c >= 'A' && c <= 'Z')
                c += 'a' - 'A';
            if (c != static_cast<unsigned>(expected))
            {
                equal = false;
                break;
            }
            probe.advance();
        }
        if (equal)
            return true;
    }
    return false;
}

bool next_url(Cursor& cursor, Span& result) noexcept
{
    while (cursor.pos < cursor.bytes.size())
    {
        const size_t start = cursor.pos;
        size_t end = start;
        bool link = false, previous_label = false, after_dot = false;
        bool bracket = false, colon = false;
        while (cursor.pos < cursor.bytes.size())
        {
            const Cursor at = cursor;
            const Scalar cp = cursor.take();
            if (cp == '"' || cp == '<' || cp == '>' || whitespace(cp))
                break;
            end = cursor.last_end;
            if (link)
                continue;
            bracket |= cp == '[';
            colon |= bracket && cp == ':';
            link = (cp == ']' && colon) || (after_dot && label(cp)) ||
                   (cp < 128 && marker(at));
            after_dot = previous_label && dot(cp);
            previous_label = label(cp);
        }
        if (link)
        {
            result = {start, end - 1};
            return true;
        }
    }
    return false;
}

bool next_token(Bytes text, View view, size_t& pos, Span& token) noexcept
{
    while (pos < text.size())
    {
        const size_t n = formatting(text.substr(pos), view);
        if (n)
        {
            token = {pos, pos + n - 1};
            pos += n;
            return true;
        }
        ++pos;
    }
    return false;
}

bool fantasy(Cursor cursor, Bytes prefix) noexcept
{
    while (cursor.byte() == ' ')
        cursor.advance();
    for (char ch : prefix)
    {
        if (ch == ' ' || cursor.byte() != static_cast<unsigned char>(ch))
            return false;
        cursor.advance();
    }
    return cursor.byte() != 256 && cursor.byte() != ' ';
}
}

bool url_conflict(Bytes before, Bytes after, View view) noexcept
{
    Cursor input(before, view), output(after, view);
    Origins origins(before);
    Span a{}, b{};
    while (next_url(input, a))
        if (!next_url(output, b) || !corresponds(a, b, origins))
            return true;
    return next_url(output, b);
}

bool formatting_changed(Bytes before, Bytes after, View view) noexcept
{
    Origins origins(before);
    size_t i = 0, j = 0;
    Span a{}, b{};
    while (next_token(before, view, i, a))
        if (!next_token(after, view, j, b) || !corresponds(a, b, origins))
            return true;
    return next_token(after, view, j, b);
}
}

bool stripemoji::potential_fantasy(std::string_view body, std::string_view prefix) noexcept
{
    using namespace detail;
    return !prefix.empty() && (fantasy(Cursor(body, View::Raw), prefix) ||
        fantasy(Cursor(body, View::Core), prefix) || fantasy(Cursor(body, View::Conventional), prefix));
}
