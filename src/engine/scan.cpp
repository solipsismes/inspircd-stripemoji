// SPDX-License-Identifier: GPL-2.0-only
#include "scan.h"
#include "../../generated/emoji_tables.h"

#include <algorithm>
#include <iterator>

namespace stripemoji::detail
{
namespace
{
bool digit(char c, bool hex) noexcept
{
    return (c >= '0' && c <= '9') ||
           (hex && ((c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F')));
}

size_t color_field(Bytes bytes, bool hex) noexcept
{
    size_t n = 0;
    while (n < bytes.size() && n < (hex ? 6u : 2u) && digit(bytes[n], hex))
        ++n;
    return hex && n != 6 ? 0 : n;
}
}

size_t formatting(Bytes bytes, View view) noexcept
{
    if (view == View::Raw || bytes.empty())
        return 0;
    switch (bytes.front())
    {
        case 0x02: case 0x0F: case 0x11: case 0x16: case 0x1D: case 0x1E: case 0x1F:
            return 1;
        case 0x03: case 0x04:
            break;
        default:
            return 0;
    }
    const bool hex = bytes.front() == 0x04;
    if (view == View::Core)
    {
        size_t n = 1;
        while (n < bytes.size() && n < (hex ? 14u : 6u) &&
               (bytes[n] == ',' || digit(bytes[n], hex)))
            ++n;
        return n;
    }
    size_t n = 1 + color_field(bytes.substr(1), hex);
    if (n > 1 && n < bytes.size() && bytes[n] == ',')
    {
        const size_t background = color_field(bytes.substr(n + 1), hex);
        if (background)
            n += 1 + background;
    }
    return n;
}

Cursor::Cursor(Bytes source, View mode) noexcept : bytes(source), view(mode)
{
    skip();
}

void Cursor::skip() noexcept
{
    if (view != View::Raw)
        while (const size_t n = formatting(bytes.substr(pos), view))
            pos += n;
}

void Cursor::advance() noexcept
{
    last_end = ++pos;
    skip();
}

Scalar Cursor::take() noexcept
{
    const unsigned lead = byte();
    if (lead == 256)
        return End;
    advance();
    if (lead < 0x80)
        return lead;
    if (lead < 0xC2 || lead > 0xF4)
        return Invalid;

    // Commit continuation bytes only on success. A failure consumes just the lead.
    Cursor tail = *this;
    const unsigned length = lead < 0xE0 ? 2 : lead < 0xF0 ? 3 : 4;
    Scalar cp = lead & (0x7Fu >> length);
    for (unsigned i = 1; i < length; ++i)
    {
        const unsigned c = tail.byte();
        if (c < 0x80 || c > 0xBF)
            return Invalid;
        cp = (cp << 6) | (c & 0x3F);
        tail.advance();
    }
    if ((length == 3 && cp < 0x800) || (length == 4 && cp < 0x10000) ||
        (cp >= 0xD800 && cp <= 0xDFFF) || cp > 0x10FFFF)
        return Invalid;
    *this = tail;
    return cp;
}

namespace
{
unsigned properties(Scalar cp) noexcept
{
    const auto* item = std::lower_bound(std::begin(tables::Intervals), std::end(tables::Intervals),
        cp, [](const auto& range, Scalar value) { return range.last < value; });
    return item != std::end(tables::Intervals) && item->first <= cp ? item->properties : 0;
}

bool boundary(Scalar cp) noexcept
{
    return cp == End || cp == ' ' || (cp >= 9 && cp <= 13);
}

// Keep only the deepest complete terminal. A registered text pair blocks the
// base even at the end of a longer chain.
bool match(Cursor& start) noexcept
{
    Cursor probe = start;
    size_t node = 0;
    bool found = false;
    for (unsigned depth = 0; depth < tables::MaxScalars; ++depth)
    {
        const auto& current = tables::Nodes[node];
        if (!current.count)
            break;
        const Scalar cp = probe.take();
        if (cp >= Invalid)
            break;
        const auto* first = tables::Edges + current.first;
        const auto* last = first + current.count;
        const auto* edge = std::lower_bound(first, last, cp);
        if (edge == last || *edge != cp)
            break;
        if ((properties(cp) & tables::Text_Variation_Base) && probe.peek() == 0xFE0E)
            break;
        node = static_cast<size_t>(edge - tables::Edges) + 1;
        if (tables::Nodes[node].terminal)
        {
            start = probe;
            found = true;
        }
    }
    return found;
}

void attached(Cursor& cursor, bool keycap) noexcept
{
    for (;;)
    {
        const Scalar cp = cursor.peek();
        if (cp == 0xFE0E || cp == 0xFE0F || (keycap && cp == 0x20E3))
            cursor.take();
        else if (cp >= 0xE0020 && cp <= 0xE007E)
        {
            Scalar next;
            do
            {
                cursor.take();
                next = cursor.peek();
            } while (next >= 0xE0020 && next <= 0xE007E);
            if (next == 0xE007F)
                cursor.take();
        }
        else
            return;
    }
}
}

bool whitespace(Scalar cp) noexcept
{
    return cp <= 0x3000 && (properties(cp) & tables::White_Space);
}

bool Cuts::find() noexcept
{
    while (scan.pos < scan.bytes.size())
    {
        const Scalar cp = scan.peek();
        emit = scan;
        if (cp == 0x200D)
        {
            do { scan.take(); } while (scan.peek() == 0x200D);
            Cursor right = scan;
            const bool remove = (left != Left::Other && match(right)) ||
                                (left == Left::Removed && boundary(scan.peek()));
            left = remove ? Left::Removed : Left::Other;
            if (remove)
                return true;
            continue;
        }
        const bool keycap = cp == '#' || cp == '*' || (cp >= '0' && cp <= '9');
        if ((cp >= 128 || keycap) && match(scan))
        {
            attached(scan, keycap);
            left = Left::Removed;
            return true;
        }
        scan.take();
        left = boundary(cp) ? Left::Boundary : Left::Other;
    }
    emit = scan;
    return false;
}

size_t Cuts::next() noexcept
{
    if (emit.pos == scan.pos && !find())
        return Done;
    const size_t offset = emit.pos;
    emit.advance();
    return offset;
}
}
